"""Checks on actual U201 copper and the static coupling comparison."""

import csv
import os
from pathlib import Path
import unittest

import numpy as np
from shapely import Point
import dsi_launch as dsi
from surface_field import EPS, extract


class Field(unittest.TestCase):
    def test_full_plate(self):
        # A repeated solid electrode has no fringing. Its capacitance
        # depends only on the dielectric below it, not the upper medium.
        a = np.ones((12, 24), dtype=int)
        for step in (0.02, 0.01):
            for upper in (1.0, 3.6):
                ((c, _),) = extract(a, step, [1], upper=upper, rtol=1.0e-10)
                expected = EPS * 4 * a.size * step**2 / 0.07366
                self.assertAlmostEqual(c[1], expected, places=7)

    def test_reciprocity(self):
        a = np.full((32, 40), -1, dtype=int)
        a[5:18, 3:11] = 1
        a[11:24, 21:29] = 2
        (p, _), (q, _) = extract(a, 0.01, [1, 2], rtol=1.0e-9)
        self.assertAlmostEqual(p[1], q[2], places=6)
        self.assertAlmostEqual(p[2], q[1], places=6)
        self.assertLess(q[1], 0)
        self.assertGreater(q.sum(), 0)
        a[:, 11] = 2
        with self.assertRaisesRegex(ValueError, "Short"):
            list(extract(a, 0.01, [1]))

    def test_parameters(self):
        a = np.ones((8, 12), dtype=int)
        for options in (
            {"dielectric": 0},
            {"thickness": -1},
            {"upper": np.nan},
            {"metal_steps": 0},
        ):
            with self.assertRaises(ValueError):
                list(extract(a, 0.01, [1], **options))
        with self.assertRaises(ValueError):
            list(extract(a, 0.01, [2]))


@unittest.skipUnless(os.environ.get("GERBER_JOB_DIR"), "Needs X2 copper")
class Launch(unittest.TestCase):
    def setUp(self):
        self.job = Path(os.environ["GERBER_JOB_DIR"])

    def test_pads_and_lines(self):
        shapes = dict(zip(dsi.PORTS, dsi.geometry(self.job), strict=True))
        self.assertAlmostEqual(
            shapes["D1N"].distance(shapes["D1P"]), 0.076654, places=5
        )
        self.assertAlmostEqual(shapes["D1N"].distance(shapes["CKP"]), 0.0769, places=5)
        source = dsi.copper.read_job(self.job)[0][7].read_text()
        lines = [
            x
            for x in dsi.collect(source, 7)
            if x.net.startswith(dsi.PREFIX) and not x.via and x.shape.bounds[1] < 64.2
        ]

        def pick(signal, w):
            return [
                x.shape
                for x in lines
                if x.net == dsi.PREFIX + signal and abs(2 * x.radius - w) < 1.0e-6
            ]

        for pair, width, pitch in (
            ("D1", 0.0875, 0.25),
            ("CK", 0.0762, 0.2),
            ("CK", 0.095, 0.30),
        ):
            p, n = pick(pair + "P", width), pick(pair + "N", width)
            if width == 0.095:
                # The short widening section on N starts while P is
                # spreading to the full pitch on its outer turn.
                (taper,) = [line for line in n if line.length < 0.2]
                self.assertAlmostEqual(
                    min(a.distance(taper) for a in p), 0.254332, places=5
                )
                n.remove(taper)
            self.assertTrue(p and n)
            self.assertAlmostEqual(
                min(a.distance(b) for a in p for b in n), pitch, places=5
            )
        # Use true circles for the critical clearances, independent of
        # polygon sampling in the solver.
        for seq, land in (
            ("D1N", (63.585786, 62.485281)),
            ("D1N", (63.93934, 62.838835)),
            ("CKN", (63.93934, 62.838835)),
            ("CKN", (64.292893, 63.192388)),
        ):
            self.assertGreaterEqual(
                min(z.distance(Point(land)) for z in pick(seq, 0.0762))
                - 0.135
                - 0.0381,
                0.0762,
            )

    def test_local_field(self):
        rows = list(dsi.measure(self.job, quick=True))
        self.assertEqual(len(rows), 2)
        with Path(__file__).with_name("dsi-launch.csv").open() as f:
            reference = list(csv.DictReader(f))
        for row, ref in zip(rows, reference[:2], strict=True):
            for k, x in row.items():
                self.assertAlmostEqual(x, float(ref[k]), places=4, msg=k)
        self.assertLess(rows[0]["differential_cross_term_fF"], 2.8)
        self.assertLess(rows[1]["differential_cross_term_fF"], 4.8)
