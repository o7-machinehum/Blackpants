"""Physical bounds and zero-based replay indexing of the rank-specific CK study."""

import unittest
import numpy as np
from spread import channel, COUNT, replay


class Search(unittest.TestCase):
    def test_range(self):
        for y in (-1.0, 0.0, 1.0):
            for z in (-1.0, 0.0, 1.0):
                x = np.zeros(COUNT)
                x[[1, 4]] = y
                x[[26, 27]] = z
                x[[28, 30]] = z
                x[[29, 31]] = y
                x[33:36] = y
                x[36:] = z
                opt = channel(x, 2, "as_built", 3.3, "")
                for i, v in enumerate((y, z)):
                    q = opt.for_clock(i)
                    self.assertEqual(q.ck_bypass_pf, 85000 + 35000 * v)
                    self.assertAlmostEqual(q.ck_r + q.ck_delta_r / 2, 30 + 1.5 * v)
                    for sign in (-1, 1):
                        cap = q.m_cclk + sign * q.ck_delta_pf / 2
                        self.assertGreaterEqual(cap, 0.8 - 1.0e-9)
                        self.assertLessEqual(cap, 1.4 + 1.0e-9)
        for q in (np.ones(COUNT - 1), np.full(COUNT, 1.01), np.full(COUNT, np.nan)):
            with self.assertRaises(ValueError):
                channel(q, 2, "as_built", 3.3, "")

    def test_one(self):
        a = np.zeros(COUNT)
        b = a.copy()
        b[28:33] = 1.0
        b[36:] = -1.0
        self.assertEqual(channel(a, 1, "open", 0.0, ""), channel(b, 1, "open", 0.0, ""))
        self.assertNotEqual(
            channel(a, 2, "as_built", 0.0, ""), channel(b, 2, "as_built", 0.0, "")
        )

    def test_replay(self):
        row = {f"x{i}": str(x) for i, x in enumerate(np.linspace(-0.5, 0.5, COUNT))}
        row.update(MHz="336", ranks="2", CK1="as_built", card_pF="3.3", axis="slew")
        a = replay((91, row, "", 1.335, 96))
        self.assertEqual((a["sample"], a["rail_V"], a["axis"]), (91, 1.335, "slew"))
        self.assertGreater(a["tau_us"], 0)
        self.assertLess(a["max_drift_error_mV_per_us"], 0.1)
        self.assertAlmostEqual(a["after_100us_mV"], a["mV"], delta=0.3)
