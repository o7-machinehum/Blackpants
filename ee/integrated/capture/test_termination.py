"""Offline checks for the VTT models. Only the transient integration needs ngspice."""

import csv
from dataclasses import replace
import os
from pathlib import Path
import unittest
import numpy as np

import termination as dc
import vtt_step as step


class Sharing(unittest.TestCase):
    def sample(self, **kw):
        return dc.solve(dc.OperatingPoint(**kw), np.zeros((1, 11)))[0]

    def test_zero_load(self):
        x = self.sample(load=0)
        np.testing.assert_allclose(
            x, [0.675, 0.675, 0, 0, 0.675, 0.675, 0.675, 0.675], atol=1e-10
        )

    def test_equal_contacts(self):
        for load in (-0.6, 0.6):
            for contact in (0, 0.03, 0.06):
                p, q, i, j, m, b, o, v = self.sample(
                    load=load, contact_a=contact, contact_b=contact
                )
                self.assertAlmostEqual(i + j, load)
                self.assertAlmostEqual(v, 0.675)
                self.assertAlmostEqual(0.5 * (p + q) - m, load * contact * 0.5)
                self.assertAlmostEqual(o, v)
                self.assertAlmostEqual(
                    b,
                    p
                    + (0.035 + 0.005795705) * (i + 2 * (p - v) / 2200)
                    + 0.004668423 * load,
                )
                self.assertAlmostEqual(
                    b,
                    q
                    + (0.035 + 0.005620706) * (j + 2 * (q - v) / 2200)
                    + 0.004668423 * load,
                )

    def test_ballast(self):
        # Ideal common bus, one low-resistance contact, one high.
        for load in (-0.6, 0.6):
            case = dict(contact_a=0.0, load=load)
            self.assertGreater(
                abs(self.sample(**case, shunt_a=0.0, shunt_b=0.0)[2]), 0.50
            )
            self.assertLess(abs(self.sample(**case)[2]), 0.441)

    def test_independent_errors(self):
        s = np.eye(11)
        x = dc.solve(dc.OperatingPoint(load=0.0), s)
        # Raising the divider's top resistance lowers the target. A positive
        # U303 error calls for a positive correction at the sense input.
        self.assertLess(x[4, 4], 0.675)
        self.assertGreater(x[5, 4], 0.675)
        self.assertGreater(x[8, 6], 0.95)
        self.assertLess(x[9, 4], 0.675)
        self.assertGreater(x[10, 6], 0.675)
        with self.assertRaises(ValueError):
            dc.solve(dc.OperatingPoint(), 2 * s)

    def test_bounds(self):
        n, lo, hi = dc.envelope()
        self.assertEqual(n, 1990656)
        self.assertGreater(lo[5], 0.30)
        self.assertLess(hi[5], 1.1)
        self.assertLess(max(-lo[1], -lo[2], hi[1], hi[2]), 0.441)
        self.assertGreater(dc.LIMIT - (dc.RAIL_ERROR + max(-lo[3], hi[3])), 0.0064)

    def test_tracking_offsets(self):
        with Path(__file__).with_name("rail_offsets.csv").open() as fp:
            rows = list(csv.DictReader(fp))
        self.assertEqual(len(rows), 72)
        for row in rows:
            self.assertLessEqual(float(row["servo_min_mV"]), float(row["servo_max_mV"]))
            self.assertLessEqual(abs(float(row["servo_min_mV"])), 1.0)
            self.assertLessEqual(abs(float(row["servo_max_mV"])), 1.0)
            self.assertLessEqual(abs(float(row["reference_difference_mV"])), 0.4)

    def test_time_window(self):
        early, late = dc.rc_times()
        np.testing.assert_allclose(early, [33.8892, 565.6865], atol=0.0001)
        np.testing.assert_allclose(late, [145.2145, 1245.5615], atol=0.0001)
        self.assertLess(late[0] + 220 + 440, 1000)
        # Transient sweep brackets the earliest fall of VDD.
        self.assertGreater(early[1], 565)
        self.assertLessEqual(step.rails(step.Trial(fast=True))[0], early[0])
        self.assertGreaterEqual(step.rails(step.Trial(fast=False))[0], late[0] + 220)


class Transient(unittest.TestCase):
    def test_profiles(self):
        cases = set(step.trials(True))
        self.assertEqual(len(cases), 256)
        base = set(step.trials())
        self.assertEqual(len(base), 192)
        self.assertTrue(base < cases)
        self.assertIn(step.Trial(), base)
        self.assertEqual({q.card_uF for q in cases - base}, {47.0})
        for q in cases:
            t, rise, _, _ = step.rails(q)
            self.assertLess(t + rise + 10, 900)

    def test_recorded_sweep(self):
        with Path(__file__).with_name("vtt_steps.csv").open() as f:
            rows = list(csv.DictReader(f))
        # Each physical case appears once, with both edge rates and load levels.
        self.assertEqual(len(rows), 256)
        recorded = set()
        for row in rows:
            for flag in ("fast", "full_cap"):
                self.assertIn(row[flag], ("True", "False"))
            q = step.Trial(
                float(row["card_uF"]),
                float(row["load_A"]),
                float(row["contact_mohm"]),
                row["fast"] == "True",
                row["full_cap"] == "True",
                float(row["regulator_mV"]),
                float(row["edge_us"]),
            )
            recorded.add(q)
            for k in ("start_mA", "step_mA", "off_mA"):
                self.assertLess(float(row[k]), 500)
            self.assertLess(float(row["step_mA"]), 446 if q.card_uF == 47 else 477)
            # Reserve the separate carrier and contact offset before
            # checking at least 6 mV of unused DC budget.
            late = float(row["steady_mV"]) * 1e-3
            self.assertGreater(dc.LIMIT - dc.RAIL_ERROR - late, 0.006)
            self.assertLess(float(row["load_last_crossing_us"]), 7.5)
            self.assertLess(float(row["ramp_end_mV"]), 15.5 if q.card_uF == 47 else 12.5)
        self.assertEqual(recorded, set(step.trials(True)))
        # The circuit can leave the DC band momentarily on load reversals.
        peak = max(float(row["step_mV"]) for row in rows)
        self.assertGreater(peak, 1000 * dc.LIMIT)
        self.assertLess(peak, 41.0)

    def test_incomplete(self):
        with self.assertRaises(RuntimeError):
            step.summarize(step.Trial(), np.zeros((9, 50)))

    @unittest.skipUnless(
        os.getenv("OPA334_ARCHIVE"),
        "Supply TI sbom272b.zip and ngspice for transient integration",
    )
    def test_vendor_model(self):
        model = step.read_model(os.environ["OPA334_ARCHIVE"])
        a = step.Trial()
        for q in (
            a,
            replace(a, fast=False, full_cap=True, regulator_mV=-30.4, contact_mohm=60),
        ):
            r = step.simulate((q, model))
            self.assertGreater(dc.LIMIT - dc.RAIL_ERROR - r["steady_mV"] * 1e-3, 0.006)
            self.assertGreater(r["step_mA"], 300)
            self.assertLess(r["step_mA"], 460)
            self.assertLess(r["after_ramp_us"], 5)


if __name__ == "__main__":
    unittest.main()
