"""Tests for measured-node selection, case replays and clock population."""

from dataclasses import replace
import unittest
from unittest.mock import patch

import numpy as np

import enable
import extremes
import network as net
import probe
from passives import ClockParts


class Probes(unittest.TestCase):
    def test_tip_is_only_at_requested_point(self):
        w = np.linspace(0, 0.004, 21)
        bare = ClockParts()
        for near_soc in (False, True):
            tipped = probe.WithTip(pf=0.5, at_soc=near_soc)
            for at_source in (True, False):
                delta = tipped.cap_y(w, at_source) - bare.cap_y(w, at_source)
                want = 0.5j * w if near_soc == at_source else np.zeros_like(w)
                np.testing.assert_allclose(delta, want, atol=1e-15, rtol=0)

    def test_clock_replay(self):
        dev = net.Channel(ranks=2)
        base = net.clock_summary(dev, 336, 512)
        case = (0, 336, dev, 1000 * base["vmin"], base["slew"])
        with patch.object(probe, "TIPS", (1.0,)):
            rows = probe.clock(case)
            self.assertEqual([r["point"] for r in rows], ["none", "C338", "C339"])
            self.assertNotEqual(rows[1]["slew"], rows[2]["slew"])
            with self.assertRaisesRegex(ValueError, "directions.csv"):
                probe.clock((*case[:-1], 0.0))

    def test_enable_replay(self):
        dev = enable.search_option(np.zeros(15), "", 2)
        base = enable.record(("replay", 336, 3, 1, 192, dev))
        case = (
            0,
            336,
            dev,
            3,
            1,
            192,
            min(base["margin_mv"], base["min_dc_after_first_ac_mv"]),
        )
        with patch.object(probe, "TIPS", (1.0,)):
            rows = probe.control(case)
            self.assertEqual([r["point"] for r in rows], ["none", "C340", "R309"])
            self.assertNotAlmostEqual(rows[1]["min_mV"], rows[2]["min_mV"])
            with self.assertRaisesRegex(ValueError, "enable_search.csv"):
                probe.control((*case[:-1], -1000.0))
        self.assertEqual(replace(dev, cke_r309_pf=0.32), dev)

    def test_startup(self):
        trials = list(extremes.startup_trials(""))
        self.assertEqual(len(trials), 60)
        self.assertEqual(len(set(trials)), len(trials))
        self.assertEqual(sum(r[3] == "initial" for r in trials), 18)
        self.assertEqual(sum(r[0] == (336, 1, "as_built") for r in trials), 24)
        self.assertTrue(all(r[2] == 1 for r in trials))


if __name__ == "__main__":
    unittest.main()
