"""Check surface path extraction against known corners and plotted copper."""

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
        self.assertEqual(len(out.getvalue().splitlines()), 132)


if __name__ == "__main__":
    unittest.main()
