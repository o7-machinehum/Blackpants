"""Independent checks on the cold-start clock calculation."""

from dataclasses import replace
import os
import unittest

import numpy as np

from cold_start import Recovery, replay
from imbalance import unbalance
from network import Channel, ClockParts
from precharge import steady
from settling import swing


class ColdStart(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.opt = unbalance(
            Channel(
                ck_parts=ClockParts(archive_dir=os.environ.get("MURATA_MODELS", "")),
                vdd=1.283,
                corner=1,
                die_skew_ps=12.0,
            ),
            0.15,
            -3.0,
        )

    def test_signed_swing_and_current(self):
        # A new full two-port solution for every state vs one reused network.
        for ranks, mode in [(2, "as_built"), (1, "as_built"), (1, "open")]:
            cfg = replace(self.opt, ranks=ranks, ck2=mode)
            model = Recovery(cfg, 324, 96)
            for v in (0, 0.055, 0.625, -0.625, 0):
                hold = np.array([v, -0.85 * v])[:ranks]
                mv, amps = model.sample(hold)
                ref_mv, dv = swing(cfg, 324, hold, 96)
                self.assertAlmostEqual(mv, ref_mv, places=6)
                np.testing.assert_allclose(amps * 1e6 / model.cap_pf, dv, atol=1e-9)

    def test_initial_polarity(self):
        model = Recovery(self.opt, 336, 128)
        end = steady(self.opt, 336, 128)
        m0, _ = swing(self.opt, 336, end, 128)
        for a, b in ((1, 1), (-1, -1), (1, -1), (-1, 1)):
            start = self.opt.vdd / 2 * np.array([a, b])
            m, peak = model.run(start, (0, 20, 50, 80))
            # Common bias shifts both legs away from midpoint. Opposite
            # biases cause more current to flow between the two branches.
            if a == b:
                self.assertLess(m[0], 0)
                self.assertLess(peak, 0.02)
            else:
                self.assertGreater(m[0], 0)
                self.assertLess(m[0], m0)
                self.assertGreater(peak, 0.02)
            self.assertLess(peak, 0.06)
            self.assertLess(abs(m[-1] - m0), 0.1)
            self.assertLess(abs(m[-2] - m0), 1.0)

    def test_steady(self):
        model = Recovery(self.opt, 336, 128)
        m, peak = model.run(steady(self.opt, 336, 128))
        self.assertLess(np.ptp(m), 0.01)
        self.assertLess(peak, 1e-6)

    def test_one_rank(self):
        cfg = replace(self.opt, ranks=1, ck2="open")
        r = replay(("settling:0", cfg, 324, 96))
        self.assertEqual(r["ranks"], 1)
        self.assertGreater(r["after_80us_mV"], r["after_10us_mV"])
        self.assertLess(abs(r["after_50us_mV"] - r["after_80us_mV"]), 0.3)

    def test_bad_state(self):
        with self.assertRaises(ValueError):
            Recovery(self.opt, 0)
        model = Recovery(self.opt, 336, 96)
        for invalid in ([0.0], [np.nan, 0.0], [[0.0, 0.0]]):
            with self.assertRaises(ValueError):
                model.sample(invalid)
        for t in ([], [0], [-1, 1], [0, np.nan], [0, 1, 1]):
            with self.assertRaises(ValueError):
                model.run([0.0, 0.0], t)
        with self.assertRaises(ValueError):
            model.run([0.7, -0.7])


if __name__ == "__main__":
    unittest.main()
