"""Numerical regression and fault examples for the D3-01 Type-C sense circuit."""

import csv
from pathlib import Path
import unittest
from unittest.mock import patch

import cc_interlock as cc


class Interlock(unittest.TestCase):
    def test_window_and_timing(self):
        a = cc.calculate()
        self.assertEqual(a["static_extremes_checked"], 256)
        self.assertGreater(min(a["min_high_gap_mV"], a["min_low_gap_mV"]), 25.0)
        lo, hi = a["ref_shunt_current_uA"]
        self.assertGreater(lo, 1.5)
        self.assertLess(hi, 5000.0)
        for k in (
            "filter_only_3A_to_1A5_ms",
            "filter_only_inactive_to_default_ms",
            "filter_only_start_ms",
        ):
            self.assertTrue(0.0 < a[k] < 0.5, k)
        lo, hi = a["connector_Rd_if_PMIC_at_full_limits_ohm"]
        self.assertGreater(lo, cc.RD[0])
        self.assertLess(hi, cc.RD[1])

    def test_control_supply_drop(self):
        """Bound the 85 °C supply and return drop in the five-device load sweep."""
        with Path(__file__).with_name("cc_rail.csv").open(newline="") as report:
            rows = list(csv.DictReader(report))
        cases = {
            (vtt, load, sink, source)
            for vtt, sink in ((0, "-"), (0.6, "U201"), (0.6, "J301"), (-0.6, "U303"))
            for load in (0, 1)
            for source in ("BT1.2", "BT2.2", "U501.53")
        }
        self.assertEqual(len(rows), len(cases))
        for row in rows:
            scenario = (
                float(row["vtt_A"]),
                int(row["other_loads"]),
                row["termination_return"],
                row["source_return"],
            )
            self.assertIn(scenario, cases)
            cases.remove(scenario)
            for port in ("U917.14", "U918.6", "U919.3", "U920.5", "U102.5"):
                drop = float(row[port + "_mV"])
                self.assertTrue(0 < drop < 14.20, (scenario, port, drop))
        self.assertFalse(cases)

    def test_divider_kirchhoff(self):
        h, m, l = cc.DIVIDER
        ih, il = +cc.INPUT_LEAK, -cc.INPUT_LEAK
        vh, vl = cc.tap_voltages(cc.VREF, h, m, l, ih, il)
        self.assertAlmostEqual((cc.VREF - vh) / h * 1e9, ((vh - vl) / m + ih) * 1e9)
        self.assertAlmostEqual((vh - vl) / m * 1e9, (vl / l + il) * 1e9)

    def test_series_compensation(self):
        for target, rd in zip(cc.RD, cc.rd_window()):
            seen = cc.extent(
                cc.load(v, *args, i)
                for v in (0.25, 2.04)
                for args in cc.line_corners((rd,))
                for i in (0.0, cc.TVS_LEAK)
            )
            self.assertAlmostEqual(
                target, seen[0 if target == cc.RD[0] else 1], places=5
            )
        with patch.object(cc, "R_SERIES", 1.0):
            self.assertLess(
                cc.calculate()["connector_Rd_if_PMIC_at_full_limits_ohm"][0], cc.RD[0]
            )

    def test_debug_accessory_rejection(self):
        for v in (0.25, 0.70, 1.16, 1.31, 2.04):
            self.assertFalse(cc.permit(2.04, v, 1.23, 0.20))
            self.assertFalse(cc.permit(v, 2.04, 1.23, 0.20))
        for wrong in (200000.0, 10000.0):
            with self.subTest(upper=wrong), patch.object(cc, "R_TOP", wrong):
                with self.assertRaises(ValueError):
                    cc.calculate()


if __name__ == "__main__":
    unittest.main()
