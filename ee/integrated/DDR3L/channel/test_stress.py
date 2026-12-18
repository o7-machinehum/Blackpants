"""Independent regressions for the D3-01 channel studies."""

import shutil
import unittest
from dataclasses import replace

import numpy as np

import enable
import inactive
import level
import network as net
import reserve


def dc_reference(opt, die, vtt):
    """Solve an independent resistor ladder from AH27 through the socket.

    The reference uses dimensioned lengths, not the route dictionaries.
    No terminal admittance or voltage transfer from the AC tree is reused.
    """
    both = opt.ranks == 2
    n = 8 if both else 4
    # Solve for tee, near pads of R307 and R308, followed by fly-by taps.
    m = 3 + opt.ranks * n
    a, b = np.zeros((m, m)), np.zeros(m)

    def feed(i, r, voltage):
        a[i, i] += 1 / r
        b[i] += voltage / r

    def wire(i, j, r):
        a[i, i] += 1 / r
        a[j, j] += 1 / r
        a[i, j] -= 1 / r
        a[j, i] -= 1 / r

    dc = opt.loss.dc
    trunk = 0.39612 + dc * (2.73957 + 0.21844 + 21.475174)
    feed(0, trunk, die)
    feed(1, opt.cke_pull, -opt.vdd / 2)
    for p in (1, 2):
        wire(0, p, dc * (2.960833 + 1.31552 + 1.452548))
    for rank in range(opt.ranks):
        start = 3 + n * rank
        pin = (opt.socket_even_ps if rank else opt.socket_odd_ps) * opt.td_sock / 5.3
        first = (28.15 - 0.58 / 1.1) if both else (76.9 - 3.8 / 1.1)
        r = opt.cke_res + 0.020 + dc * (0.922132 + 1.53396 + 1.56 + pin + first)
        wire(rank + 1, start, r)
        gaps = (
            [30.05, 14.65, 24.25, 27.5, 24.25, 14.65, 30.05]
            if both
            else [15.2, 20.05, 15.2]
        )
        for j, mm in enumerate(gaps):
            wire(start + j, start + j + 1, mm * dc)
        feed(start + n - 1, opt.ca_r + dc * (17.4 if both else 14.0), vtt)
    u = np.linalg.solve(a, b)
    return (die - u[0]) / trunk, {
        f"CKE{j // n}.{j % n}": v for j, v in enumerate(u[3:])
    }


class Enable(unittest.TestCase):
    def test_die_current_and_each_receiver(self):
        for ranks in (1, 2):
            for pull in (4700, 330):
                opt = net.Channel(ranks=ranks, cke_pull=pull, cke_res=0.075)
                t = net.link(np.array([0.0]), opt, "CKE")
                for vtt in (0.0, 0.0316, -0.0316):
                    eq, offsets = net.enable_offsets(t, opt, vtt)
                    for die in (-0.49, 0.0, 0.42):
                        i, nodes = dc_reference(opt, die, vtt)
                        self.assertAlmostEqual(i, die * t.y[0].real - eq, places=11)
                        self.assertEqual(offsets.keys(), nodes.keys())
                        for name, v in nodes.items():
                            self.assertAlmostEqual(
                                v, die * t.t[name][0].real + offsets[name], places=11
                            )

    def test_c340_on_upper_barrel(self):
        w = np.array([0.0, 1e-9, 0.003])
        opt = net.Channel()
        branches = []
        for pf in (0.0, 3.9):
            t = net.Tree(w)
            net.enable_trunk(
                w, replace(opt, cke_pf=pf), [["via", 0.21844, 0.35, 0.15]], t
            )
            branches.append(t.y)
        change = branches[1] - branches[0]
        self.assertEqual(change[0], 0j)
        self.assertAlmostEqual(change[1].imag / w[1], 3.9, places=6)
        self.assertGreater(abs(change[2]), 0.01)
        with self.assertRaises(ValueError):
            net.enable_trunk(w, opt, [["via", 1.31552, 0.35, 0.15]], net.Tree(w))

    def test_enable_limits_and_wrapping(self):
        # A 220 ps excursion above AC followed by DC through the final hold.
        v = np.full(1800, -0.25)
        v[165:188] = 0.154
        v[188:1046] = 0.108
        good = enable.interval(v, 4000, 10, 3000, 3)
        self.assertAlmostEqual(good["margin_mv"], 18)
        moved = enable.interval(np.roll(v, -232), 4000 - 2320, 10, 3000, 3)
        self.assertEqual(good, moved)
        short = v.copy()
        short[187] = 0.108
        self.assertLess(enable.interval(short, 4000, 10, 3000, 3)["margin_mv"], 0)
        # A previous false AC excursion must fail even with a later good interval.
        v[150:154] = 0.18
        false = enable.interval(v, 4000, 10, 3000, 3)
        self.assertGreater(false["margin_mv"], 0)
        self.assertLess(false["first_dc_mv"], 0)
        v[1045] = 0.079
        self.assertLess(enable.interval(v, 4000, 10, 3000, 3)["margin_mv"], 0)

    def test_activation(self):
        for r in (1, 2):
            opt = net.Channel(ranks=r, ck2="open" if r == 1 else "as_built")
            for sign in (-1, 1):
                rows = enable.case(opt, 324, sign, 3, 192)
                self.assertEqual(len(rows), 4 if r == 1 else 16)
                self.assertGreater(min(q["margin_mv"] for q in rows), 0.0)
                self.assertGreater(min(q["first_dc_mv"] for q in rows), 0.0)
        with self.assertRaises(ValueError):
            enable.case(opt, 336, 1, 2, 192)


class OtherSignals(unittest.TestCase):
    def test_byte_feedback(self):
        rows = level.feedback()
        for j, mask in enumerate([0x40202004, 0x04202004, 0x20040420]):
            four = rows[4 * j : 4 * j + 4]
            self.assertEqual(sum(int(q["mask"], 0) for q in four), mask)
            self.assertEqual([q["module_byte"] for q in four], [4, 5, 3, 2])

    def test_write_leveling(self):
        for e in (-150.0, 0.0, 150.0):
            self.assertEqual(
                level.write_window(1900, 400, e, 3000), (750.0, 1500.0, 2250.0)
            )
        with self.assertRaises(ValueError):
            level.write_window(1900, 400, 151.0, 3000)

    def test_windows(self):
        self.assertEqual(
            reserve.contiguous(np.array([True, False, True, True, True, False])), 3
        )
        self.assertEqual(reserve.contiguous(np.array([True, False, True])), 0)
        x = np.full(400, 0.130)
        x[82:210] = 0.232
        a = reserve.stress("CA", 324, 1.35, x, 2000, 200, 0.02)
        self.assertAlmostEqual(a["setup_ps"], 1180 - 473)
        self.assertAlmostEqual(a["hold_ps"], 90 - 380)
        self.assertAlmostEqual(a["ac_margin_ps"], 1270 - 213)
        self.assertAlmostEqual(a["ac_excess_mV"], 50)
        with self.assertRaises(ValueError):
            reserve.budgets("read", 600)

    @unittest.skipUnless(shutil.which("ngspice"), "ngspice is optional")
    def test_odt_divider(self):
        for ranks in (1, 2):
            for kind in ("dm", "dqs"):
                load = inactive.Load(ranks=ranks, kind=kind)
                point = inactive.solve(load)
                midpoint = load.v * (0.49 if kind == "dm" else 0.5)
                self.assertAlmostEqual(
                    point["dcbias"], midpoint - load.v * 0.5 * 115 / 175, delta=0.0003
                )
                self.assertGreater(point["minbias"], 0.09)


if __name__ == "__main__":
    unittest.main()
