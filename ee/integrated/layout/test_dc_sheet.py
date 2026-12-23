"""Independent DC checks on known trace and plated-hole geometries."""

import math
import unittest

import numpy as np
import shapely as sh

from dc_sheet import Artwork, Network, conductance, resistivity, triangulate


class Sheet(unittest.TestCase):
    def test_square(self):
        # Two linear triangles. The four boundary edges have conductance
        # G/2 each. The diagonal vanishes for two right angles.
        xy = np.array([[0.0, 0.0], [1.0, 0.0], [1.0, 1.0], [0.0, 1.0]])
        tri = np.array([[0, 1, 2], [2, 3, 0]])
        edges = conductance(xy, tri, np.ones(2), 2.0)
        np.testing.assert_allclose(edges, [[1, 1, 0], [1, 1, 0]])
        # With full-width electrodes at each end the two horizontal edges
        # are in parallel. One square carries 1 A with 0.5 mV of loss.
        self.assertAlmostEqual(1 / sum(edges[:, 0]), 0.5)

    def test_strip(self):
        # Contacts just short of the full width. Their facing edges are
        # 10 mm apart across a 1 mm trace with 0.5 mOhm/square.
        n = Network()
        n.area(
            sh.box(0, 0, 12, 1),
            [
                ("in", sh.box(0.2, 0.001, 1, 0.999)),
                ("out", sh.box(11, 0.001, 11.8, 0.999)),
            ],
            0.1,
            2,
        )
        load = {"in": 1, "out": -1}
        result = n.solve("in", [load, {"in": -0.4, "out": 0.4}, {}])
        np.testing.assert_allclose(result["in"], 0)
        np.testing.assert_allclose(result["out"], [-5, 2, 0], atol=0.001)

    def test_gap(self):
        outline = sh.box(0, 0, 5, 4).difference(sh.box(2, 1, 4, 3))
        electrode = sh.box(0.25, 0.5, 1.5, 1.5)
        xy, tri, _, twice = triangulate(outline, [electrode], 0.35)
        faces = sh.polygons(xy[tri])
        self.assertAlmostEqual(sum(twice) / 2, 20 - 4 - 1.25)
        self.assertAlmostEqual(
            sh.union_all(faces)
            .symmetric_difference(outline.difference(electrode))
            .area,
            0.0,
        )

    def test_plating_and_temperature(self):
        # Opposing through-hole lands. The barrel joins the two electrodes
        # directly, so resistance is rho times length divided by wall area.
        pad = sh.Point(1, 1).buffer(0.5)
        hole = sh.Point(1, 1).buffer(0.1, quad_segs=128)
        net = "feed"
        job = Artwork(
            {0: 0.02, 7: 1.56},
            {(net, 0): [pad], (net, 7): [pad]},
            [hole],
            {net: {"f": (0, pad), "b": (7, pad)}},
        )
        for um, temp in [(18, 85), (25, 20)]:
            graph = job.build(net, ["f", "b"], 0.05, temperature=temp, plating=um)
            voltage = graph.solve("b", [{"f": 2.0, "b": -2.0}])
            expected = (
                2 * 17.24 * (1 + 0.00393 * (temp - 20)) * 1.54 / (math.pi * 0.2 * um)
            )
            self.assertAlmostEqual(voltage["f"][0], expected, delta=0.0001)
        self.assertAlmostEqual(resistivity(20), 17.24)
        with self.assertRaises(ValueError):
            job.build(net, ["f", "missing"], 0.05)
        with self.assertRaises(ValueError):
            job.build(net, ["f", "b"], 0.05, plating=0)

    def test_parallel_sources(self):
        net = "two phases"
        pads = {
            pin: (7, sh.Point(x, y).buffer(0.2))
            for pin, x, y in [("a", 1, 1), ("b", 3, 1), ("sink", 2, 3)]
        }
        art = Artwork({7: 1.56}, {(net, 7): [sh.box(0, 0, 4, 4)]}, [], {net: pads})
        graph = art.build(net, pads, 0.1, common=("a", "b"), disks=True)
        cases = [{"a": 1, "sink": -1}, {"a": 0.25, "b": 0.75, "sink": -1}]
        drop = graph.solve("a", cases)
        self.assertTrue(all(drop["sink"] < 0))
        self.assertAlmostEqual(*drop["sink"])
        np.testing.assert_array_equal(drop["a"], drop["b"])
        individual = art.build(net, pads, 0.1, disks=True).solve("a", cases[:1])
        self.assertLess(individual["sink"][0], drop["sink"][0])
        with self.assertRaisesRegex(ValueError, "Invalid common terminals"):
            art.build(net, pads, 0.1, common=("a", "unknown"))

    def test_reciprocity(self):
        n = Network()
        n.area(
            sh.box(0, 0, 3, 3),
            [
                (name, sh.Point(x, y).buffer(0.18))
                for name, x, y in [("a", 0.3, 0.6), ("b", 2.2, 1.5), ("g", 0.5, 2.5)]
            ],
            0.15,
            1.0,
        )
        a, b = {"a": 1, "g": -1}, {"b": 1, "g": -1}
        results = n.solve("g", [a, b, a, b, {"a": 1, "b": 1, "g": -2}])
        self.assertAlmostEqual(results["b"][0], results["a"][1])
        self.assertAlmostEqual(results["b"][4], sum(results["b"][:2]))
        with self.assertRaisesRegex(ValueError, "Unbalanced"):
            n.solve("g", [{"a": 1}])
        with self.assertRaisesRegex(ValueError, "Unknown"):
            n.solve("g", [{"p": 1, "g": -1}])

    def test_open_circuit(self):
        n = Network()
        n.barrels([("a", "b", 3), ("c", "d", 4)])
        with self.assertRaisesRegex(ValueError, "Disconnected"):
            n.solve("a", [{"a": 1.0, "d": -1.0}])


if __name__ == "__main__":
    unittest.main()
