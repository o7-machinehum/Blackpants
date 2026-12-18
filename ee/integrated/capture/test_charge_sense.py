"""D3-01 charge permission boundaries and failure cases."""

import math
import unittest
import charge_sense as sense


class ChargePermission(unittest.TestCase):
    def test_nominal_and_corners(self):
        hi = sense.crossing(True)
        lo = sense.crossing(False)
        self.assertAlmostEqual(hi.nominal, 3.2)
        self.assertAlmostEqual(lo.nominal, 3.156)
        self.assertAlmostEqual(hi.high, 0.404 * (1 + 140700 / 19900) + 0.007035)
        self.assertAlmostEqual(lo.low, 0.387 * (1 + 139300 / 20100) - 0.006965)
        self.assertGreater(hi.low, 3.13)
        self.assertLess(hi.high, 3.27)
        self.assertGreater(lo.low, 3.06)
        self.assertLess(lo.high, 3.24)

    def test_bias_alone(self):
        # A missing sense path and a sourcing input error at max VDD.
        self.assertAlmostEqual(
            sense.bias_only(), (5.5 + 50e-9 * 278600) / (1 + 278600 / 20100)
        )
        self.assertLess(sense.bias_only(), 0.387)
        self.assertGreater(sense.bias_reserve(), 1e-6)

    def test_held_output(self):
        # Failure mode when both divider inputs are taken from a charger
        # driving 4.1 V. Moving to the pre-ballast tap removes this dependency.
        self.assertGreater(4.1 * 30 / 230, 0.404)
        self.assertGreater(4.1 / 8, 0.404)
        self.assertLess(2.95, sense.crossing(False).low)
        self.assertGreater(3.35, sense.crossing(True).high)

    def test_ce_limits(self):
        self.assertGreater(sense.inhibit_high(), 1.3)
        load, rated, voltage = sense.inhibit_low_pull()
        self.assertAlmostEqual(load, 5.5 / 9750)
        self.assertLess(load, rated)
        self.assertLess(voltage, 0.400)

    def test_filter(self):
        tau = 17_500 * 1e-9
        typical = tau * math.log(0.525 / 0.3945)
        self.assertTrue(typical < sense.settle() < 7e-6)


if __name__ == "__main__":
    unittest.main()
