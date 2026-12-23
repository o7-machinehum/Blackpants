"""Exercise the reset thresholds independently of the PCB export tests."""

import csv
import unittest
from pathlib import Path
import rail_limits as rails


class Rails(unittest.TestCase):
    def test_dram_switch_current(self):
        load = rails.dram_load_a()
        self.assertGreater(load, 3.58)
        self.assertLess(load, 4)
        for uh, mhz in [(0.47, 2), (0.329, 2), (0.329, 1.6)]:
            coil = rails.winding(4.5, 1.45, load, uh, mhz)
            self.assertLess(1.30 * coil.peak_a, 6.0)
            self.assertLess(coil.peak_a, 5.0)
            self.assertLess(coil.rms_a, 5.6)
            self.assertGreater(coil.rms_a, load)
        # Beyond the TI nominal L range allowance, at an assumed low frequency.
        for freq in (2, 1.6):
            worst = rails.winding(4.5, 1.45, load, 0.47 * 0.8 * 0.85 * 0.70, freq)
            self.assertLess(1.2 * worst.peak_a, 6.0)
            self.assertGreater(1.3 * worst.peak_a, 6.0)
            self.assertLess(worst.peak_a, 5.0)
            self.assertLess(worst.rms_a, 5.6)
        self.assertAlmostEqual(worst.winding_mw, 336.65, places=1)

    def test_aux_switch_current(self):
        coil = rails.winding(4.5, 3.247, 1.120025, 0.47, 2)
        self.assertAlmostEqual(coil.ripple_a, 3.247 * 1.253 / 4.5 / 0.94)
        self.assertLess(coil.peak_a, 1.61)
        with self.assertRaises(ValueError):
            rails.winding(4.5, 3.247, 1.120025, 0.22372, 1.6)
        for vin in (0, 3.1, float("nan"), float("inf")):
            with self.assertRaises(ValueError):
                rails.winding(vin, 3.247, 1.120025, 0.47, 2)

    def test_set_points(self):
        self.assertAlmostEqual(
            rails.DRAM.bounds(rails.PWM, 25).nominal, 0.5 * 61.2 / 22
        )
        self.assertAlmostEqual(rails.IO.bounds(rails.PFM, 25).nominal, 3.30)
        self.assertAlmostEqual(rails.PL.bounds(rails.FALL, 25).nominal, 1.188 * 53 / 20)
        self.assertAlmostEqual(
            rails.SENSE.bounds(rails.FALL, 25).nominal, 1.188 * 21.8 / 19.6
        )
        self.assertAlmostEqual(
            rails.SENSE.bounds(rails.RISE, 25).nominal, 1.194 * 21.8 / 19.6
        )

    def test_leakage(self):
        # Worst sign and resistor polarities calculated directly in ohms.
        x = rails.DRAM.bounds(rails.PWM, 60)
        self.assertAlmostEqual(x.low, 0.495 * (1 + 39102 / 22055) - 70e-9 * 39102)
        self.assertAlmostEqual(x.high, 0.505 * (1 + 39298 / 21945) + 70e-9 * 39298)
        z = rails.SENSE.bounds(rails.RISE, 60)
        self.assertAlmostEqual(
            z.high, 1.194 * 1.01 * (1 + 2205.5 / 19551) + 115e-9 * 2205.5
        )

    def test_sense_low(self):
        # Even with R928 open, U7 PG can sink this current when pulling low.
        self.assertLess(1.450 / (2.2 * 0.9965), 1.0)  # mA
        self.assertLess(0.4, rails.FALL.low)

    def test_reset_logic(self):
        levels = rails.reset_levels()
        self.assertAlmostEqual(levels["U923 input low"], 240)
        self.assertAlmostEqual(levels["U923 input high"], 156)
        self.assertAlmostEqual(levels["U304 low from U923"], 17.5)
        self.assertAlmostEqual(levels["U304 low from U302"], 2.5)
        self.assertGreater(levels["U304 high"], 200)
        self.assertLess(rails.reset_levels(10)["U304 high"], 0)
        for load in (-1, float("inf"), float("nan")):
            with self.assertRaises(ValueError):
                rails.reset_levels(load)
        # Both outputs can sink the full worst-case R331 current.
        self.assertLess(1.96 / (47 * 0.97), 0.043)  # mA
        with Path(__file__).with_name("ldo_offsets.csv").open() as f:
            offsets = list(csv.DictReader(f))
        self.assertEqual(len(offsets), 24)
        for row in offsets:
            losses = [float(row[f"bldo2_{ref}_mV"]) for ref in ("U304", "U922", "U923")]
            self.assertLess(max(losses) - min(losses), 5)
            for key in ("detector_gate_gnd_mV", "gate_reset_gnd_mV"):
                self.assertLess(abs(float(row[key])), 5)

    def test_dc_offsets(self):
        with Path(__file__).with_name("rail_offsets.csv").open() as f:
            rows = list(csv.DictReader(f))
        self.assertEqual(len(rows), 72)
        for temp, losses in rails.LOSSES_MV.items():
            group = [r for r in rows if int(r["copper_C"]) == temp]
            self.assertEqual(len(group), 24)
            self.assertEqual(len({tuple(row.values())[:5] for row in group}), 24)
            for r in group:
                self.assertLessEqual(float(r["load_min_mV"]), float(r["load_max_mV"]))
                self.assertLessEqual(float(r["trip_min_mV"]), float(r["trip_max_mV"]))
                # Load error at regulation equals the sum of the indicated errors.
                for extreme in ("min", "max"):
                    self.assertAlmostEqual(
                        float(r[f"load_{extreme}_mV"]),
                        float(r["monitor_mV"]) + float(r[f"trip_{extreme}_mV"]),
                        delta=0.000002,
                    )
                for field, loss in zip(
                    ("load_min_mV", "trip_min_mV", "monitor_mV"), losses
                ):
                    self.assertGreaterEqual(float(r[field]), -loss)

    def test_static_headroom(self):
        for temp in rails.LOSSES_MV:
            self.assertGreater(min(rails.margins(temp, 100).values()), 15)
        # The old 348 kΩ high side could prevent the new comparator from clearing.
        old = rails.Divider(348, 200, 70, top_ppm=50)
        self.assertLess(
            old.bounds(rails.PWM, 60).low, rails.SENSE.bounds(rails.RISE, 60).high
        )
        self.assertLess(rails.PL.bounds(rails.RISE, 80).high, 3.3 * 0.98)
        self.assertGreater(rails.PL.bounds(rails.FALL, 80).low, 3.070)

    def test_soc_reset_sense(self):
        fall = rails.CLDO3.bounds(rails.CLDO3_FALL, 65)
        rise = rails.CLDO3.bounds(rails.CLDO3_RISE, 65)
        self.assertAlmostEqual(fall.nominal, 1.15 * 31.4 / 11.8)
        self.assertAlmostEqual(rise.nominal, fall.nominal * 1.00575)
        self.assertGreater(fall.low, 2.970 + 0.045)
        self.assertLess(rise.high, 3.201 - 0.070)
        # A 10 MΩ probe across the 11.8 kΩ arm raises the threshold.
        probed = rails.Divider(19.6, 1 / (1 / 11.8 + 1 / 10000), 100)
        self.assertAlmostEqual(
            probed.bounds(rails.CLDO3_FALL, 65).nominal - fall.nominal,
            1.15 * 19.6 / 10000,
        )

    def test_radio_voltage(self):
        v = rails.IO.bounds(rails.PFM, 65)
        self.assertAlmostEqual(v.nominal, 3.3)
        self.assertAlmostEqual(0.5 / rails.IO.bottom * 1000, 25)
        self.assertAlmostEqual(rails.IO.top * rails.IO.leakage_na / 1000, 7.84)
        self.assertLess(v.high, 3.39)
        with Path(__file__).with_name("radio_offsets.csv").open() as src:
            rows = list(csv.DictReader(src))
        self.assertEqual(len(rows), 12)
        self.assertEqual(len({tuple(r.values())[:3] for r in rows}), 12)
        for r in rows:
            # At 600 mA, allow 100 milliohms as a stress case for the bead.
            self.assertLess(float(r["vb_mV"]), 18.0)
            self.assertGreater(v.low - 0.060 - float(r["vb_mV"]) * 1e-3, 3.16)
            for k in ("io", "hub", "soc", "stm"):
                self.assertGreater(v.low - float(r[k + "_mV"]) * 1e-3, 3.22)

    def test_io_margins(self):
        result = rails.io_margins()
        self.assertGreater(result["CLDO3 falling at load"], 35)
        self.assertGreater(result["CLDO3 rising at monitor"], 65)
        self.assertGreater(result["ALDO3 falling at load"], 25)
        self.assertGreater(result["ALDO3 rising at monitor"], 25)

    def test_reset_delay(self):
        delay = rails.reset_delay_ms(65)
        # The A523 needs 6 ms. Check the fitted 5% C0G in both directions.
        self.assertGreater(delay.low, 6)
        self.assertAlmostEqual(delay.low, 15 * 0.94805 * 1.17 / 1.40 + 0.025)
        self.assertAlmostEqual(delay.high, 15 * 1.05195 * 1.29 / 0.85 + 0.025)
        self.assertAlmostEqual(delay.nominal, 15 * 1.23 / 1.15 + 0.025)
        self.assertLess(delay.high, 24)
        ideal = rails.reset_delay_ms(65, 0)
        self.assertLess(delay.low, ideal.low)
        self.assertGreater(delay.high, ideal.high)
        for d in (-1, 101, float("nan"), float("inf")):
            with self.assertRaises(ValueError):
                rails.reset_delay_ms(d)
        for leakage in (-1, 900, float("nan"), float("inf")):
            with self.assertRaises(ValueError):
                rails.reset_delay_ms(65, leakage)

    def test_temperature(self):
        for d in (-1, 101, float("nan"), float("inf")):
            with self.assertRaises(ValueError):
                rails.DRAM.bounds(rails.PWM, d)


if __name__ == "__main__":
    unittest.main()
