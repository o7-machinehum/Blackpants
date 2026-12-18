"""DC invariants and startup checks for the clock termination."""

import os
import unittest
from dataclasses import replace

import numpy as np

from corners import idle_metrics
from imbalance import unbalance
from network import Channel, ClockLoad, ClockParts, differential
from precharge import at_rest, current, means, steady, rates
from settling import slope, slow


class Bias(unittest.TestCase):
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

    def test_individual_limits(self):
        for u in (0.8, 1.4):
            for sign in (-1, 1):
                q = unbalance(Channel(m_cclk=u), 0.15 * sign, 3.0 * sign)
                self.assertAlmostEqual(
                    min(abs(q.m_cclk - s) for s in (0.8, 1.4)), 0.075
                )
                self.assertEqual(
                    sorted([q.ck_r + q.ck_delta_r / 2, q.ck_r - q.ck_delta_r / 2]),
                    [28.5, 31.5],
                )
        for d, r in ((0.16, 0.0), (0.0, -3.1)):
            with self.assertRaises(ValueError):
                unbalance(Channel(), d, r)

    def test_fixed_point(self):
        for ranks, links in ((1, "open"), (1, "as_built"), (2, "as_built")):
            opt = replace(self.opt, ranks=ranks, ck2=links, ck_read_tail=True)
            for bits in ((0, 0), (1, 1), (1, 0), (0, 0, 0, 1, 0, 1)):
                ref = differential(opt, 336, 96, bits=bits)
                bias = means(ref, opt)
                held = replace(opt, ck_hold=tuple(bias))
                res = differential(held, 336, 96, bits=bits)
                np.testing.assert_allclose(current(res, held), 0.0, atol=1.0e-7)
                self.assertEqual(ref.keys(), res.keys())
                for k in ref:
                    np.testing.assert_allclose(
                        res[k], ref[k], rtol=0, atol=3.0e-6, err_msg=k
                    )

    def test_rank_specific_bias(self):
        other = ClockLoad(0.9, -0.15, 30.5, 2.0, 3.0, 52_000.0, 0.23, 0.13)
        a = replace(self.opt, ck_second=other, ck_read_tail=True)
        self.assertEqual(a.for_clock(0).m_cclk, self.opt.m_cclk)
        self.assertEqual(a.for_clock(1).m_cclk, 0.9)
        with self.assertRaises(ValueError):
            replace(a, ranks=1)
        for values in [
            dict(ck_r=1.0),
            dict(ck_delta_r=float("nan")),
            dict(ck_cap=-1.0),
            dict(ck_bypass_ohm=0.0),
        ]:
            with self.assertRaises(ValueError):
                replace(other, **values)
        expected = differential(a, 336, 96)
        bias = means(expected, a)
        config = replace(a, ck_hold=tuple(bias))
        res = differential(config, 336, 96)
        np.testing.assert_allclose(current(res, config), 0.0, atol=1.0e-7)
        for k in expected:
            np.testing.assert_allclose(
                res[k], expected[k], rtol=0, atol=3.0e-6, err_msg=k
            )
        v = replace(a, ck_hold=(0.04, -0.02))
        sample = differential(v, 336, 96)
        # Independently sum the currents into the CK1 midpoint and solve
        # for ESR feedback between that midpoint and the held voltage.
        p, n = sample["tail1"].mean(axis=1)
        expected_i = ((p + 0.02) / 31.5 + (n + 0.02) / 29.5) / (
            1 + 0.13 * (1 / 31.5 + 1 / 29.5)
        )
        self.assertAlmostEqual(expected_i, current(sample, v)[1], 14)
        self.assertAlmostEqual(expected_i * 1.0e6 / 52000.0, rates(sample, v)[1], 14)

    def test_polarities(self):
        self.assertGreater(
            abs(at_rest(self.opt, 336, False) - at_rest(self.opt, 336, True)).max(),
            0.002,
        )
        a = idle_metrics(self.opt, 336, 96)
        b = idle_metrics(self.opt, 336, 96, quiet=9, high=False)
        self.assertEqual(a, b)
        for high in (False, True):
            x = idle_metrics(self.opt, 336, 96, quiet=20, high=high)
            self.assertGreater(x["valid_width_UI"], 0.9)
            self.assertLess(x["valid_vix_mV"], 150)

    def test_decay(self):
        opt = self.opt
        a, b, t = slope(opt, 336, 112)
        self.assertTrue(2 < t < 10)
        np.testing.assert_allclose(a, steady(opt, 336, 112), atol=1.0e-12)
        self.assertTrue((np.linalg.eigvals(b).real < 0).all())
        z = slow(opt, 336, 112)
        self.assertLess(abs(z["after_50us_mV"] - z["after_100us_mV"]), 0.06)
        self.assertLess(z["max_drift_error_mV_per_us"], 0.06)
        twice = replace(opt, ck_bypass_pf=2 * opt.ck_bypass_pf)
        self.assertAlmostEqual(slope(twice, 336, 112)[2] / t, 2.0, delta=0.005)

    def test_bad_parameters(self):
        for bias in ((0.01,), (0.01, 0.02, 0.01), (0.0, np.nan)):
            with self.assertRaises(ValueError):
                differential(replace(self.opt, ck_hold=bias), 336, 96)
        for cfg in (
            replace(self.opt, ck_bypass_ohm=0.0),
            replace(self.opt, ck_bypass_pf=None),
        ):
            with self.assertRaises(ValueError):
                differential(replace(cfg, ck_hold=(0.0, 0.0)), 336, 96)
        with self.assertRaises(ValueError):
            idle_metrics(self.opt, 336, 96, quiet=3)
        with self.assertRaises(ValueError):
            current({}, self.opt)
