"""D3-02 load and voltage regression. The optional test reads fresh artwork."""

import csv
import os
from pathlib import Path
import unittest

import numpy as np

import ldo_drop as model


def saved(stem):
    with Path(__file__).with_name(stem + ".csv").open(newline="") as f:
        records = list(csv.DictReader(f))
    cases = [
        (
            float(r["vtt_A"]),
            int(r["other_loads"]),
            r["termination_return"],
            r["source_return"],
        )
        for r in records
    ]
    return cases, {
        k: np.array([float(r[k]) for r in records])
        for k in records[0]
        if k.endswith("_mV")
    }


class Sweep(unittest.TestCase):
    def test_current_balance(self):
        groups = [["cpu1", "cpu2"], ["socket"], ["lcd1", "lcd2"], ["radio"], ["mcu"]]
        linear_amps = sum(sum(d.values()) for pin, d in model.SUPPLIES.values())
        self.assertAlmostEqual(linear_amps, 0.669337)
        self.assertAlmostEqual(sum(model.SUPPLIES["VCC_3V3"][1].values()), 0.26511)
        self.assertAlmostEqual(sum(model.SUPPLIES["VCC_PL"][1].values()), 0.103127)
        cases = list(model.scenarios())
        self.assertEqual(len(set(cases)), 24)
        self.assertEqual(len(cases), 24)
        for s in cases:
            vtt, busy, end, src = s
            with self.subTest(case=s):
                r = model.returns(groups, s)
                self.assertAlmostEqual(sum(r.values()), 0)
                self.assertAlmostEqual(r["lcd1"] + r["lcd2"], 0.120)
                self.assertAlmostEqual(r["U802.3"], 0.001)
                self.assertAlmostEqual(
                    r["socket"], 2.4312 + (0.6 if end == "J301" else 0)
                )
                # The single source supplies linear regulators and converter
                # inputs. The U501 exposed pad also carries buck current.
                vin = 3.8 * 0.9
                memory = (2.983053 + abs(vtt)) * 1.391
                auxiliary = (0.215 + busy * 0.5) * 5
                core_and_io = busy * (3.2 * 0.9 + 1.120025 * 3.3)
                expected = linear_amps + (memory + auxiliary + core_and_io) / vin
                if src == "U501.53" and busy:
                    expected += 1.8 * (1 - 0.9 / vin)
                self.assertAlmostEqual(-r[src], expected)

    def test_saved_voltages(self):
        cases, table = saved("ldo_offsets")
        self.assertEqual(cases, list(model.scenarios()))
        self.assertEqual(cases, saved("cc_rail")[0])
        for rail in ("cldo3", "aldo3"):
            np.testing.assert_allclose(
                table[rail + "_load_mV"] - table[rail + "_sense_mV"],
                table[rail + "_diff_mV"],
                atol=2e-6,
                rtol=0,
            )
        for key, bound in (
            ("sd_mV", 11),
            ("panel_mV", 11),
            ("logic_mV", 6),
            ("buffer_mV", 6),
            ("avcc_mV", 9),
            ("cpus_mV", 9),
            ("cldo1_mV", 11),
            ("bldo2_U304_mV", 4),
            ("bldo2_U922_mV", 4),
            ("bldo2_U923_mV", 4),
        ):
            self.assertTrue(all(0 < v < bound for v in table[key]), key)
        for key in ("detector_gate_gnd_mV", "gate_reset_gnd_mV"):
            self.assertLess(max(abs(table[key])), 5, key)
        self.assertLess(max(abs(table["converter_reset_gnd_mV"])), 10)

    @unittest.skipUnless(
        os.getenv("GERBER_JOB_DIR") and os.getenv("SCHEMATIC_XML"),
        "Requires KiCad X2 copper, drill files and schematic export",
    )
    def test_fresh_artwork(self):
        results = model.sweep(
            Path(os.environ["GERBER_JOB_DIR"]), Path(os.environ["SCHEMATIC_XML"])
        )
        for name, fresh in zip(("ldo_offsets", "cc_rail"), results, strict=True):
            _, previous = saved(name)
            self.assertEqual(set(fresh), set(previous))
            for column, values in fresh.items():
                # Allow small meshing differences from changed X2 drawing order.
                np.testing.assert_allclose(
                    values, previous[column], atol=0.005, rtol=0, err_msg=column
                )


if __name__ == "__main__":
    unittest.main()
