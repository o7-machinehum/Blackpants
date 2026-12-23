"""Check surface path extraction against known corners and plotted copper."""

import csv
import io
import math
import os
from pathlib import Path
import unittest

import shapely as sh

from bypass_paths import path, pins, walk, write


class Surfaces(unittest.TestCase):
    def test_direct(self):
        copper = sh.box(-1, -0.5, 3, 0.5)
        goals = {(2.0, 0.1): "via", (1.0, -0.1): "U1.2"}
        self.assertEqual(path(copper, (0.0, 0.0), goals), ("U1.2", 1.0, 0.1, 1.005))

    def test_slot(self):
        copper = sh.box(-0.25, -1.1, 2.25, 1.1) - sh.box(0.5, -2, 1.5, 0.25)
        # The lower end of the slot runs out of the metal.
        lower = 1 + 2 * math.hypot(0.5, 0.25)
        length, tip = walk(copper, (0.0, 0.0), [(2.0, 0.0)])
        self.assertEqual(tip, (2.0, 0.0))
        self.assertGreater(length, lower)
        self.assertLess(length, lower + 0.15)

    def test_separate_islands(self):
        left = sh.box(-0.3, -0.3, 0.3, 2)
        right = sh.box(0.4, -0.3, 0.8, 0.3)
        self.assertEqual(
            walk(left | right, (0.0, 0.0), [(0.55, 0.0), (0.0, 1.8)]), (1.8, (0.0, 1.8))
        )
        with self.assertRaises(ValueError):
            walk(left | right, (0.0, 0.0), [(0.55, 0.0)])

    def test_thin_link(self):
        pads = sh.box(-0.25, -0.25, 0.25, 0.25) | sh.box(0.75, -0.25, 1.25, 0.25)
        for width in [0.062, 0.12]:
            patch = pads | sh.box(0, -width / 2, 1, width / 2)
            if width < 0.07:
                with self.assertRaises(ValueError):
                    walk(patch, (0.0, 0.0), [(1.0, 0.0)])
            else:
                self.assertEqual(walk(patch, (0.0, 0.0), [(1.0, 0.0)])[0], 1.0)

    def test_flash_attributes(self):
        text = """G04 APERTURE END LIST*
%TO.P,C3,1*%
%TO.N,VDD*%
X1000000Y-2000000D03*
%TD*%
X1000000Y-4000000D03*
"""
        self.assertEqual(list(pins(text, 0)), [(("C3", "1"), ("VDD", 0, (1.0, -2.0)))])


@unittest.skipUnless(
    os.getenv("GERBER_JOB_DIR"), "Requires both copper faces and the plated drills"
)
class Carrier(unittest.TestCase):
    def test_copper(self):
        out = io.StringIO()
        write(Path(os.environ["GERBER_JOB_DIR"]), out)
        self.assertEqual(
            out.getvalue(), Path(__file__).with_name("bypass-paths.csv").read_text()
        )
        self.assertEqual(len(out.getvalue().splitlines()), 150)
        paths = {p["capacitor"]: p for p in csv.DictReader(io.StringIO(out.getvalue()))}
        for ref, endpoint, supply, ground in (
            ("C7", "U1.36", 1.56, 0.82),
            ("C8", "via", 0.60, 0.67),
            ("C9", "via", 0.66, 0.96),
            ("C10", "via", 0.60, 0.82),
            ("C11", "via", 0.62, 0.62),
            ("C32", "via", 0.95, 0.80),
            ("C44", "D13.1", 3.15, 1.22),
            ("C123", "via", 0.81, 0.80),
            ("C240", "via", 1.70, 1.50),
            ("C244", "via", 0.90, 0.52),
            ("C284", "via", 3.60, 0.82),
            ("C331", "R346.1", 1.95, 0.90),
            ("C336", "R347.1", 1.95, 0.90),
            ("C401", "J801.23", 1.71, 0.65),
            ("C402", "J801.23", 2.70, 0.65),
            ("C501", "via", 0.85, 0.79),
            ("C511", "via", 0.66, 0.94),
            ("C515", "via", 0.92, 0.91),
            ("C517", "via", 2.25, 0.75),
            ("C532", "via", 0.95, 1.00),
            ("C543", "via", 1.25, 0.93),
            ("C544", "via", 1.25, 0.93),
            ("C553", "via", 0.61, 0.79),
            ("C801", "U801.6", 1.80, 0.90),
            ("C802", "D801.1", 2.30, 1.25),
            ("C803", "U802.5", 1.55, 0.70),
            ("C804", "J801.22", 1.61, 0.70),
            ("C921", "U922.1", 2.61, 0.68),
            ("C925", "U923.5", 1.71, 0.67),
        ):
            with self.subTest(ref=ref):
                self.assertEqual(paths[ref]["feed"], endpoint)
                self.assertLess(float(paths[ref]["feed_mm"]), supply)
                self.assertLess(float(paths[ref]["ground_mm"]), ground)


if __name__ == "__main__":
    unittest.main()
