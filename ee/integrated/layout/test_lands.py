"""Solder mask and ground continuity on the D3-02 A523 array."""

import csv
import io
import os
from pathlib import Path
import unittest

from shapely import Point, box, union_all
import processor_lands as lands

ORIGIN = Point(0, 0)
PAD = ORIGIN.buffer(0.135, quad_segs=64)
TRACK = box(-0.25, 0.212, 0.25, 0.30)


class Aperture(unittest.TestCase):
    def test_unrouted(self):
        gap, gain = lands.opening("A1", ORIGIN, [PAD], [TRACK])
        self.assertAlmostEqual(gap, 0.037)
        self.assertAlmostEqual(gain, 0)

    def test_wide_exit(self):
        with self.assertRaisesRegex(ValueError, "excess exposed"):
            lands.opening("A1", ORIGIN, [PAD, ORIGIN.buffer(0.17)], [TRACK])

    def test_missing_land(self):
        with self.assertRaisesRegex(ValueError, "land changed"):
            lands.opening("D12", ORIGIN, [PAD.intersection(box(0, -1, 1, 1))], [TRACK])

    def test_solder_clearance(self):
        narrow = box(-0.25, 0.21, 0.25, 0.30)
        with self.assertRaisesRegex(ValueError, "unrelated"):
            lands.opening("C12", ORIGIN, [PAD], [TRACK, narrow])

    def test_remote_barrel(self):
        b = Point(0.5, 0.2)

        def route(w):
            return union_all(
                [
                    PAD,
                    b.buffer(0.175),
                    box(0, -w / 2, 0.5, w / 2),
                    box(0.4, 0, 0.6, 0.2),
                ]
            )

        a = lands.check_ground(route(0.11), {"P13": ORIGIN}, [b])
        self.assertAlmostEqual(a["P13"], ORIGIN.distance(b))
        with self.assertRaisesRegex(ValueError, "local ground barrel"):
            lands.check_ground(route(0.06), {"P13": ORIGIN}, [b])
        with self.assertRaisesRegex(ValueError, "lost its ground"):
            lands.check_ground(b.buffer(0.175), {"P13": ORIGIN}, [b])

    @unittest.skipUnless(os.getenv("GERBER_JOB_DIR"), "Requires D3-02 X2 and drills")
    def test_retained_artwork(self):
        rows = lands.inspect(Path(os.environ["GERBER_JOB_DIR"]))
        self.assertEqual(len(rows), 522)
        lookup = {r["ball"]: r for r in rows}
        self.assertEqual(len(lookup), 522)
        self.assertEqual(
            {r["ball"] for r in rows if r["via_rings"]},
            set("AA12 AA29 C25 C26 E3 G6 L3 T18 Y21".split()),
        )
        self.assertEqual(sum(r["via_rings"] for r in rows), 9)
        self.assertGreaterEqual(min(r["unrelated_um"] for r in rows), 36.6)
        self.assertGreaterEqual(min(r["drill_um"] for r in rows), 72.1)
        self.assertLess(max(r["excess_pct"] for r in rows), 40)
        gnd = [r["ground_barrel_mm"] for r in rows if r["net"] == "GND"]
        self.assertEqual(len(gnd), 146)
        self.assertLess(max(gnd), 2.61)
        self.assertLess(lookup["D12"]["ground_barrel_mm"], 0.45)
        for pin in ("A14", "B13", "B14"):
            self.assertTrue(lookup[pin]["nearest_net"].endswith("/SD0.D1"))
        lines = io.StringIO()
        writer = csv.DictWriter(lines, list(rows[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)
        self.assertEqual(
            lines.getvalue(),
            Path(__file__).with_name("processor-lands.csv").read_text(),
        )


if __name__ == "__main__":
    unittest.main()
