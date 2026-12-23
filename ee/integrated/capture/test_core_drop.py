"""Numerical tests for the processor rail resistance tables."""

import unittest
from itertools import permutations
import numpy as np
from core_drop import read, worst_shares


class LoadTests(unittest.TestCase):
    def test_all_extrema(self):
        rng = np.random.default_rng(774)
        for n in (1, 2, 3, 4, 5, 6):
            matrix = rng.normal(size=(n, n))
            for spread in [0.0, 0.3, 1.0]:
                x = worst_shares(matrix, spread)
                self.assertTrue(np.allclose(x.sum(axis=1), n))
                self.assertTrue(np.all((x >= 1 - spread) & (x <= 1 + spread)))
                levels = ([1 - spread, 1 + spread] * (n // 2)) + [1.0] * (n % 2)
                exact = np.max(matrix @ np.array(list(permutations(levels))).T, axis=1)
                np.testing.assert_allclose(np.sum(matrix * x, axis=1), exact)

    def test_board(self):
        supplies = read()
        self.assertEqual(len(supplies), 8)
        reference = {
            "VDD_CPUL": (4, 4, 13.66902, 2.77190),
            "VDD_CPUB": (7, 3.4, 13.65274, 2.25353),
            "VDD_SYS": (12, 3, 14.21876, 2.07893),
            "VDD_DNR": (4, 2, 12.68117, 1.32560),
        }
        self.assertEqual(
            {(r.rail, r.barrel_um) for r in supplies},
            {(p, t) for p in reference for t in (18, 25)},
        )
        for r in supplies:
            count, load, voltage, ground = reference[r.rail]
            self.assertEqual(r.pitch_um, 55)
            self.assertEqual(len(r.lands), count)
            self.assertEqual(r.amps, load)
            pp, v, total, c = r.worst(0, 85)
            if r.barrel_um == 18:
                self.assertAlmostEqual(v, voltage, delta=0.04)
                self.assertAlmostEqual(total - v, ground, delta=0.02)
            for location in (False, True):
                p, peak, drop, currents = r.worst(0.5, 85, location)
                self.assertLess(drop, 18.0, (r.rail, r.barrel_um, location))
                self.assertIn(p, r.lands)
                self.assertGreater(peak, v)
                self.assertAlmostEqual(drop - peak, r.local if location else r.ground)
                self.assertAlmostEqual(currents.sum(), r.amps)
                self.assertAlmostEqual((r.resistance @ currents).max(), peak)
                cold = r.worst(0.5, 20, location)[2]
                self.assertAlmostEqual(drop, cold * (1 + 0.00393 * 65))
                self.assertGreater(r.worst(0.5, 105, location)[2], drop)

    def test_bad_envelope(self):
        r = read()[0]
        for spread, temperature in (
            (-0.1, 85),
            (1.1, 85),
            (float("nan"), 85),
            (0.5, float("inf")),
            (0.0, 106),
        ):
            with self.assertRaises(ValueError):
                r.worst(spread, temperature)


if __name__ == "__main__":
    unittest.main()
