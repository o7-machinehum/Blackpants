"""Independent current, voltage and threshold checks for D3-01."""

import unittest
from itertools import product
import cell_drop as c


class DC(unittest.TestCase):
    def test_path_resistance(self):
        bay = c.Bay(4.0, 0.0, 0.0, 0.0)
        for i, j, mohms in (
            (0, 0, 16.8033715),
            (0, 1, 4.5057889),
            (1, 0, 4.5157162),
            (1, 1, 14.2156468),
        ):
            self.assertAlmostEqual(
                c.milliohms(bay, i, j) - (27 if i == j else 0), mohms, 5
            )

    def test_no_sharing(self):
        for paths, v in [((c.Bay(4), None), 3.4260899), ((None, c.Bay(4)), 3.4338531)]:
            result = c.estimate(*paths)
            self.assertAlmostEqual(result.vsys, v, 5)
            self.assertIn("check LDO dropout", result.warnings)
            self.assertTrue(any("limit" in s for s in result.warnings))

    def test_kirchhoff(self):
        for a, b, amps in product((3.65, 3.9, 4.0), (3.6, 3.85, 4.0), (0.5, 2.0, 3.0)):
            paths = (c.Bay(a), c.Bay(b, contacts=20, switch=28.2))
            z = c.estimate(*paths, amps)
            self.assertAlmostEqual(sum(z.current), amps)
            self.assertGreaterEqual(min(z.current), 0)
            for i, current in enumerate(z.current):
                # Compare switch input less switch drop against output potential
                # and local ground, independent of the two-source algebra.
                ground = c.LOAD[i + 2] * amps - sum(
                    x * y for x, y in zip(c.GROUND[i], z.current)
                )
                out = c.FEED[i][0] * z.current[0] + c.FEED[i][1] * z.current[1]
                drop = (z.sense[i] - z.vbat) * 1000 + ground - out
                if current:
                    self.assertAlmostEqual(drop, paths[i].switch * current)
                else:
                    self.assertLessEqual(drop, 1e-9)

    def test_falling_headroom(self):
        for volts, alert in [(4.0, False), (3.80, True)]:
            s = c.estimate(c.Bay(volts), c.Bay(volts))
            self.assertEqual("check LDO dropout" in s.warnings, alert)
            # Independent two-source solve including 30 mΩ BATFET at 3 A.
            self.assertAlmostEqual(s.vsys, volts - 0.3367642, 6)
        self.assertTrue(
            any("turn off" in q for q in c.estimate(c.Bay(3.75), None).warnings)
        )

    def test_divider_tolerance(self):
        for b, r, low, high in [
            (499e3, True, 3.4388, 3.7903),
            (499e3, False, 3.1187, 3.4674),
            (374e3, True, 4.2213, 4.6197),
            (374e3, False, 3.8305, 4.2243),
        ]:
            lo, nom, hi = c.limits(b, r, 60)
            self.assertAlmostEqual(lo, low, 4)
            self.assertAlmostEqual(hi, high, 4)
            self.assertLess(lo, c.limits(b, r)[0])
            self.assertGreater(hi, c.limits(b, r)[2])
            self.assertAlmostEqual(nom * b / (1e6 + b), 1.20 if r else 1.09)

    def test_inputs(self):
        for bad in (-1.0, float("nan"), float("inf")):
            with self.assertRaises(ValueError):
                c.Bay(bad)
            with self.assertRaises(ValueError):
                c.Bay(3.9, switch=bad)
            with self.assertRaises(ValueError):
                c.estimate(c.Bay(4), None, bad)
        with self.assertRaises(ValueError):
            c.estimate(None, None)
        with self.assertRaises(ValueError):
            c.limits(10e3, True)


if __name__ == "__main__":
    unittest.main()
