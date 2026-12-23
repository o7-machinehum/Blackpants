"""Small-signal checks, with optional ngspice and TI model integration."""

import os
import unittest

import numpy as np

import vtt_step as step
import vtt_loop as loop


class Linear(unittest.TestCase):
    def test_crossover(self):
        # 20 dB/decade, constant phase and a crossing on a sample.
        f = np.geomspace(1, 1e6, 301)
        data = loop.margins(f, -1000j / f)
        self.assertEqual(data["crossings"], 1)
        self.assertAlmostEqual(data["first_Hz"], 1000)
        self.assertAlmostEqual(data["min_phase_deg"], 90)
        self.assertEqual(data["min_gain_dB"], "")
        # Three equal poles reach -180 degrees at sqrt(3) times the pole
        # frequency, where this loop has magnitude 4 / 2**3.
        data = loop.margins(f, 4 / (1 + 1j * f / 1000) ** 3)
        self.assertEqual(data["crossings"], 1)
        self.assertAlmostEqual(data["min_gain_dB"], 20 * np.log10(2), delta=0.01)
        self.assertAlmostEqual(data["first_Hz"], 1000 * np.sqrt(4 ** (2/3) - 1), delta=1)

    def test_bad_input(self):
        for f, t in (
            ([1, 10], [1, 10]),
            ([2, 1], [2, 0.1]),
            ([1, 2], [2, -1]),
            ([1, 2], [2, np.nan]),
            ([1, 2], [2, 0]),
        ):
            with self.assertRaises(ValueError):
                loop.margins(np.array(f), np.array(t))

    def test_bias(self):
        nominal = step.Feedback().local_pF
        self.assertEqual(nominal, 18)
        for stress, size in ((False, 384), (True, 1536)):
            cases = set(loop.cases(nominal, stress))
            self.assertEqual(len(cases), size)
            for case in cases:
                text = loop.deck(case)
                self.assertIn("\nVgate gate 0 0\n", text)
                self.assertIn("\nVen en 0 1\n", text)
                self.assertNotIn("PWL", text)
                self.assertEqual(text.count("Vprobe "), 1)
                self.assertEqual("Ecopy " in text, case.loop == "regulator")

    def test_reversal_profiles(self):
        nominal = step.Feedback().local_pF
        self.assertEqual(len(set(loop.reversal_cases(nominal, False))), 92)
        self.assertEqual(len(set(loop.reversal_cases(nominal, True))), 256)
        cases = set(loop.edge_cases(nominal))
        self.assertEqual(len(cases), 512)
        self.assertEqual({x.trial.edge_us for x in cases}, {0.1, 0.5, 1, 5})
        self.assertTrue(all(x.loop == "trim" and x.trial.load_A == 0.6 for x in cases))
        bus = {x.trial for x in loop.bus_cases(nominal)}
        self.assertEqual(len(bus), 512)
        self.assertEqual({abs(x.load_A) for x in bus}, {0.39})
        self.assertEqual(len(set(loop.bus_cases(nominal))), 4096)
        with self.assertRaisesRegex(ValueError, "Both VTT"):
            loop.reversal((loop.Case("regulator", step.Trial(), step.Feedback()), None))

    @unittest.skipUnless(os.getenv("OPA334_ARCHIVE"), "Provide TI SBOM272B and ngspice")
    def test_vendor(self):
        model = step.read_model(os.environ["OPA334_ARCHIVE"])
        for kind in ("regulator", "trim"):
            q = loop.Case(kind, step.Trial(), step.Feedback())
            data = loop.solve((q, model))
            self.assertEqual(data["crossings"], 1)
            self.assertGreater(data["min_phase_deg"], 60)
            self.assertLess(data["peak_sensitivity"], 1.35)
            self.assertLess(abs(data["mem_V"] - 0.725), 0.02)
            if kind == "trim":
                r = loop.reversal((q, model))
                self.assertAlmostEqual(r["step_mA"], 457.4, delta=1)
                self.assertAlmostEqual(r["step_mV"], 22.6, delta=0.5)
                self.assertAlmostEqual(r["at_current_us"], 1.13, delta=0.05)


if __name__ == "__main__":
    unittest.main()
