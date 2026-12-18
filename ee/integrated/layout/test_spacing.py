"""Routing checks on the unedited X2 job. The BGA exceptions stay visible."""

import os
from pathlib import Path
import unittest
from shapely.geometry import Point, LineString
import pair_spacing as audit


class Check(unittest.TestCase):
    def test_one(self):
        a = audit.Feature("A+", LineString([(0, 0), (2, 0)]), 0.05)
        b = audit.Feature("A-", LineString([(0, 0.24), (2, 0.24)]), 0.05)
        d = audit.Feature("CLK", Point(1, 0.52), 0.17, True)
        paired = {"A+": "A-", "A-": "A+"}
        entries = list(audit.clashes([a, b, d], paired))
        self.assertEqual(len(entries), 2)
        for (line, near), gap in zip(entries, [0.30, 0.06]):
            self.assertEqual(len(near), 1)
            self.assertAlmostEqual(near[0][0], gap, 7)
            self.assertTrue(near[0][1].via)

    def test_exact_intervals(self):
        a = LineString([(0, 0), (4, 0)])

        def check(line, r, expected):
            parts = audit.merged(audit.intervals(a, line, r))
            self.assertEqual(len(parts), len(expected))
            for actual, want in zip(parts, expected):
                self.assertAlmostEqual(actual[0], want[0])
                self.assertAlmostEqual(actual[1], want[1])

        check(Point(1, 0.3), 0.5, [(0.6, 1.4)])
        check(Point(1, 0.51), 0.5, [])
        check(LineString([(1, 0.3), (2, 0.3)]), 0.5, [(0.6, 2.4)])
        check(LineString([(0, 0.3), (6, 0.3)]), 0.5, [(0, 4)])
        check(LineString([(2, 6), (2, -6)]), 0.1, [(1.9, 2.1)])
        check(LineString([(0, 2), (4, -2)]), 0.5, [(2 - 0.5**0.5, 2 + 0.5**0.5)])
        check(LineString([(0, 2), (0, -2)]), 0.1, [(0, 0.1)])
        check(LineString([(4, 2), (4, -2)]), 0.1, [(3.9, 4)])

    def test_overlap(self):
        self.assertEqual(
            audit.merged([(0.0, 1.0), (0.0, 0.2), (0.5, 1.2), (1.2, 1.9), (2.0, 3.0)]),
            [(0.0, 1.9), (2.0, 3.0)],
        )
        a = LineString([(11.123, 60.999), (13.123, 62.999)])
        b = Point(12.123, 61.999)
        c = Point(12.124, 62.0)
        ((lo, hi),) = audit.merged(
            [*audit.intervals(a, b, 0.25), *audit.intervals(a, c, 0.25)]
        )
        self.assertAlmostEqual(hi - lo, 0.50 + 0.001 * 2**0.5)

    def test_reject(self):
        for source in ("", "%MOIN*%", "%LPC*%"):
            with self.assertRaises(ValueError):
                list(audit.collect(source, 7))

    @unittest.skipUnless(os.getenv("GERBER_JOB_DIR"), "Needs D3-01 Gerbers")
    def test_reference_resistors(self):
        folder = Path(os.environ["GERBER_JOB_DIR"])
        names = {
            "/A523 USB PHY/USB0_REXT": ("E18", "R209", 1.407232),
            "/A523 USB PHY/USB1_REXT": ("D18", "R210", 1.757803),
        }
        graph, pins, edges = audit.copper.plot_graph(
            folder,
            select=lambda net: net if net in names else "",
            drill_size=lambda net: 0.15,
        )
        self.assertEqual(len(pins), 4)
        covered = set()
        for net, (ball, resistor, length) in names.items():
            first = pins["U201", ball]
            last = pins[resistor, "1"]
            self.assertEqual(first[2:], (7, net))
            self.assertEqual(last[2:], (0, net))
            path = audit.copper.walk(graph, first, last)
            covered.update(k for _, _, k in path)
            strokes = [edges[k] for _, _, k in path]
            vias = [mm for kind, mm in strokes if kind == "via_mm"]
            self.assertEqual(len(vias), 1)
            self.assertAlmostEqual(vias[0], 1.53396, 5)
            mm = sum(d for kind, d in strokes if kind != "via_mm")
            self.assertAlmostEqual(mm, length, 5)
        self.assertEqual(covered, set(edges))

    @unittest.skipUnless(os.getenv("GERBER_JOB_DIR"), "Needs D3-01 Gerbers")
    def test_routes(self):
        locations = []
        rows = list(audit.measure(Path(os.environ["GERBER_JOB_DIR"]), locations))
        # On D3-01 the only narrow intervals are at U201, on rear copper.
        # Cover every clipped interval, including clipped arcs at trace ends.
        for n, layer, first, last in locations:
            self.assertEqual(layer, 7)
            self.assertTrue(n.startswith("/A523 Display DSI/"), msg=n)
            xmin, ymin, xmax, ymax = (63.36, 62.39, 63.94, 63.25)
            for point in (first, last):
                self.assertTrue(
                    xmin <= point.x <= xmax and ymin <= point.y <= ymax, msg=(n, point)
                )
        byname = {r["net"].split("/")[-1]: r for r in rows}
        self.assertEqual(len(byname), 22)
        self.assertAlmostEqual(byname["USB_HOST.DP"]["via_min_mm"], 0.255, 5)
        self.assertAlmostEqual(byname["USB0.DP"]["trace_min_mm"], 0.335, 5)
        self.assertEqual(byname["USB0.DP"]["trace_below_target_mm"], 0.0)
        self.assertAlmostEqual(byname["USB0.DM"]["trace_min_mm"], 0.335, 5)
        self.assertAlmostEqual(byname["USB_HOST.DM"]["trace_min_mm"], 0.265, 5)
        self.assertAlmostEqual(byname["USB_HOST.DP"]["trace_min_mm"], 0.400, 5)
        for r in rows:
            via = r["via_min_mm"]
            self.assertTrue(via == ">2" or via >= r["target_mm"], msg=r)
            display = r["net"].startswith("/A523 Display DSI/")
            self.assertLessEqual(
                r["trace_below_target_mm"], 0.857 if display else 0.0, msg=r
            )
        self.assertEqual(
            {n for n, r in byname.items() if r["neighbours_below_target"]},
            {"DSI.D1N", "DSI.CKP"},
        )
        for n in ("DSI.D0N", "DSI.D0P", "DSI.D1P"):
            self.assertGreaterEqual(byname[n]["trace_min_mm"], 0.4)
        self.assertAlmostEqual(byname["DSI.D1N"]["trace_min_mm"], 0.1738, 5)
        self.assertAlmostEqual(byname["DSI.D1N"]["trace_below_target_mm"], 0.85665, 5)
        self.assertAlmostEqual(byname["DSI.CKP"]["trace_below_target_mm"], 0.45438, 5)
        self.assertGreaterEqual(byname["DSI.CKN"]["trace_min_mm"], 0.381)


if __name__ == "__main__":
    unittest.main()
