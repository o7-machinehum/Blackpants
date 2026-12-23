"""Exercise the SD0 branch, card end and clock checks on D3-02 X2 artwork."""

import csv
import io
import os
from pathlib import Path
import unittest

from shapely import Point
import verify_sdcard as sd


class Geometry(unittest.TestCase):
    def test_body(self):
        segment = (
            "%TO.P,L902,1*%\n%TO.N,Net-(U7-SW)*%\nX89450000Y-83830000D03*\n"
            "%TO.P,L902,2*%\n%TO.N,+3V3*%\nX89450000Y-85130000D03*"
        )
        part = sd.inductor(segment)
        self.assertTrue(part.contains(Point(89.45, 84.48)))
        self.assertAlmostEqual(part.centroid.y, 84.48)
        self.assertAlmostEqual(part.area, 2.3 * 2.7)
        with self.assertRaisesRegex(ValueError, "orientation"):
            sd.inductor(segment.replace("83830000", "83930000"))
        with self.assertRaisesRegex(ValueError, "orientation"):
            sd.inductor(segment.replace("85130000", "85230000"))
        with self.assertRaisesRegex(ValueError, "L902"):
            sd.inductor(segment.replace("U7-SW", "U7-FB"))


@unittest.skipUnless(os.getenv("GERBER_JOB_DIR"), "Requires the D3-02 X2 and drill job")
class Artwork(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.root = Path(os.environ["GERBER_JOB_DIR"])
        layers, _ = sd.copper.read_job(cls.root)
        cls.front, cls.rear = [layers[i].read_text() for i in (0, 7)]
        cls.graph, cls.pins, cls.edges = sd.copper.plot_graph(
            cls.root, select=lambda n: n if n in sd.NETS else ""
        )
        cls.gnd = sd.ground_vias(layers[1].read_text()) & sd.ground_vias(
            layers[6].read_text()
        )

    def test_measurement(self):
        rows = sd.inspect(self.root)
        self.assertEqual(len(rows), 6)
        # Trace and barrel lengths exclude R203. The clock now turns at
        # x = 96.996 mm. Catch movement of either the clock or CMD.
        lengths = {r["signal"]: r["length_mm"] for r in rows}
        self.assertAlmostEqual(lengths["CLK"], 81.266897, places=5)
        self.assertAlmostEqual(lengths["CMD"], 84.037717, places=5)
        self.assertAlmostEqual(max(abs(r["vs_clock_mm"]) for r in rows), 2.77082)
        self.assertLess(max(lengths.values()) - min(lengths.values()), 12.7)
        for row in rows:
            self.assertEqual(row["vias"], 2)
            self.assertAlmostEqual(row["vertical_mm"], 3.067920)
            self.assertLessEqual(row["max_turn_deg"], 45.01)
            self.assertGreaterEqual(
                row["front_gap_mm"], 0.3048 if row["signal"] == "CLK" else 0.2286
            )
        lines = io.StringIO()
        writer = csv.DictWriter(lines, list(rows[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)
        self.assertEqual(
            lines.getvalue(), Path(__file__).with_name("sdcard.csv").read_text()
        )

    def check_change(self, name, key, move, why):
        pins = dict(self.pins)
        pins[key] = move(*pins[key])
        with self.assertRaisesRegex(ValueError, why):
            sd.verify_channel(self.graph, pins, self.edges, self.gnd, name)

    def test_clock_series(self):
        self.check_change(
            "CLK", ("R203", "2"), lambda x, y, z, n: (x + 500000, y, z, n), "R203"
        )

    def test_diode_spur(self):
        self.check_change(
            "D1",
            ("D108", "1"),
            lambda x, y, z, n: (x, y - 100000, z, n),
            "off the final",
        )

    def test_wrong_pin(self):
        self.check_change(
            "D1",
            ("J105", "8"),
            lambda x, y, z, n: (x, y, z, sd.PREFIX + "D0"),
            "J105.8",
        )

    def test_switched_launch(self):
        self.check_change(
            "D3", ("U201", "C11"), lambda x, y, z, n: (x + 1200, y, z, n), "launch"
        )

    def test_coil_shift(self):
        # Relocate just the projected inductor, across the route.
        moved = self.rear.replace("89450000Y-83830000", "89450000Y-86330000").replace(
            "89450000Y-85130000", "89450000Y-87630000"
        )
        with self.assertRaisesRegex(ValueError, "under or too close"):
            sd.separation(self.front, moved)


if __name__ == "__main__":
    unittest.main()
