"""Independent checks for the estimated DDR3L channels."""

import csv
import os
import unittest
from dataclasses import replace
from pathlib import Path

import numpy as np

import driver
import network as net


class Board(unittest.TestCase):
    def test_fixtures_and_line(self):
        driver.verify_solver()

    def test_lengths_and_pins(self):
        table = Path(__file__).resolve().parents[1] / "routes.csv"
        with table.open() as f:
            rows = {r["net"]: r for r in csv.DictReader(f)}
        self.assertEqual(len(net.paths()), 73)
        count = 0
        for source in net.paths().values():
            for name, leg in source["out"].items():
                count += 1
                r = rows.pop(name)
                self.assertEqual(r["ball"], source["ball"])
                self.assertEqual(r["contact"], str(leg["pin"]))
                for j, key in zip("rlc", ["pkg_r_ohm", "pkg_l_nh", "pkg_c_pf"]):
                    self.assertAlmostEqual(source[j], float(r[key]), places=5)
                path = source["trunk"] + leg["branch"]
                length = sum(t[3] for t in path if t[0] == "trace")
                vertical = sum(t[1] for t in path if t[0] == "via")
                self.assertAlmostEqual(length, float(r["copper_mm"]), places=4)
                self.assertAlmostEqual(vertical, float(r["via_mm"]), places=4)
                self.assertEqual(sum(t[0] == "via" for t in path), int(r["via_count"]))
                self.assertEqual(
                    r["links"], " ".join(t[1] for t in path if t[0] in ("res", "L"))
                )
        self.assertEqual(count, 76)
        self.assertEqual(set(rows), {"RESET_N", "SPD_SDA", "SPD_SCL"})

    def test_signed_frame(self):
        b = net.prbs(5)
        n = 180
        x = np.roll(np.repeat(b - 0.5, n), n + 7)
        z = net.frame(x, b, n, n + 7, n)
        self.assertTrue(np.allclose(z[n // 2 : 3 * n // 2], 0.5))
        self.assertTrue(np.allclose(z[: n // 2], -0.5))
        m = net.measure_eye(z, n, n, 10, 12)
        self.assertEqual((m["setup"], m["hold"]), (80, 77))
        self.assertLess(net.measure_eye(z * 0, n, n, 10, 12)["width"], 0)

    def test_clock_unwrap_and_convergence(self):
        for rank in [1, 2]:
            opt = net.Channel(ranks=rank, corner=1, vdd=1.283)
            t = net.rising_delays(opt, 792)
            anchor = net.rising_delays(opt, 396)
            self.assertEqual(len(t), 4 if rank == 1 else 16)
            self.assertLess(max(abs(t[k] - a) for k, a in anchor.items()), 320)
            for mhz in (360, 396, 792):
                a, b = [net.clock_summary(opt, mhz, n) for n in (256, 512)]
                self.assertEqual(a["crossings"], 2)
                self.assertAlmostEqual(a["vmin"], b["vmin"], delta=0.001)

    def test_tail_dc(self):
        opt = net.Channel()
        w = net.angular_grid(5e5 / 336, 2, 256)
        self.assertEqual(net.termination(w, opt, True)[0], 0)
        self.assertEqual(net.termination(w, opt, False), 1 / 30)
        # Impedance per leg with in-phase current I into each resistor.
        z0 = 0.06 + 600j * w[1:] + 1 / (100000j * w[1:])
        np.testing.assert_allclose(
            1 / net.termination(w, opt, True)[1:], 30 + 2 * z0, atol=1e-10
        )
        self.assertEqual(
            net.termination(w, replace(opt, ck_bypass_pf=None), True), 1 / 30
        )

    @unittest.skipUnless(os.getenv("MURATA_MODELS"), "Provide Murata model archives")
    def test_clock_inductor_fits(self):
        # Compare each component at its terminals before mounting.
        fit = net.ClockParts(coil_mount_nh=0, series_mount_nh=0)
        lib = replace(fit, archive_dir=os.environ["MURATA_MODELS"])
        ghz = np.r_[0, np.geomspace(0.002, 3.5, 601), np.linspace(0.05, 3.5, 501)]
        w = 2 * np.pi * ghz / 1000
        for i in (0, 2, 4):
            z = lib.coil_z(w, i) - 0.05
            approx = fit.coil_z(w, i) - 0.05
            self.assertGreater(approx.real.min(), 0)
            error = np.abs((approx - z) / z)
            self.assertLess(error.max(), 0.007)
            self.assertLess(error[(ghz >= 0.3) & (ghz <= 0.4)].max(), 0.0014)

    def test_single_rank_option(self):
        clk = net.Channel(vdd=1.283, corner=1, ranks=1)
        fitted = net.clock_summary(clk, 360)
        isolated = net.clock_summary(replace(clk, ck2="open"), 360)
        self.assertFalse(isolated["extra_edges"])
        # 360 MHz, 1.283 V, 3.3 pF on CK0, passive coil approximations.
        # Reference values from the independent nodal solve in test_clock_nodes.py.
        self.assertAlmostEqual(isolated["vmin"], 0.267616, delta=0.0001)
        self.assertAlmostEqual(fitted["vmin"], 0.216828, delta=0.0001)
        # Reproduce the earlier fixed-midpoint comparison.
        fixed = replace(clk, ck_bypass_pf=None)
        self.assertAlmostEqual(
            net.clock_summary(fixed, 360)["vmin"], 0.218998, delta=0.0001
        )
        self.assertAlmostEqual(
            net.clock_summary(replace(fixed, ck2="open"), 360)["vmin"],
            0.270729,
            delta=0.0001,
        )
        with self.assertRaisesRegex(ValueError, "single-rank"):
            net.clock_summary(replace(clk, ranks=2, ck2="open"), 360)

    def test_pair_without_cross_loads(self):
        # With cross caps open and midpoints fixed, reduce to two
        # independent scalar circuits, even with mismatched inductors.
        parts = net.ClockParts(
            inductors=(6.936, 6.664, 7.35, 7.65, 6.1, 6.3),
            capacitor=0.0,
            upstream_pf=0.0,
        )
        opt = net.Channel(ck_parts=parts, ck_cap=0.0, ck_bypass_pf=None)
        ui = 5e5 / 336
        n = 256
        w = net.angular_grid(ui, 2, n)
        y = net.differential(opt, 336, n)
        for j, key in enumerate(("CKP", "CKN")):
            host = net.paths()[key]
            tee = driver.Tree(w, opt.loss)
            for i in range(2):
                name = f"CK{i}" + key[-1]
                leg = host["out"][name]
                branch = leg["branch"]
                index = next(k for k, x in enumerate(branch) if x[0] == "L")
                line = net.module_bus(driver.Tree(w, opt.loss), opt, key, name)
                net.contact(opt, line, leg["pin"])
                net.board(opt, line, branch[index + 1 :], True)
                line.shunt(0.108).series(parts.coil_z(w, 2 * i + j)).shunt(0.108)
                tee.fork(net.board(opt, line, branch[:index], True))
            net.board(opt, tee, host["trunk"][-1:], True)
            tee.shunt(parts.cap_pad_pf)
            trunk = host["trunk"]
            self.assertEqual(trunk[5], ["L", f"L{306 + j}"])
            net.board(opt, tee, trunk[6:-1], True)
            tee.shunt(0.108).series(parts.coil_z(w, 4 + j)).shunt(0.108)
            net.board(opt, tee, trunk[4:5], True)
            tee.shunt(parts.cap_pad_pf)
            net.board(opt, tee, trunk[:4], True)
            tee.package(host["r"], host["l"], host["c"] + 0.028)
            out = driver.solve(
                tee,
                driver.driver("CA", opt.drive, opt.corner),
                [1 - j, j],
                ui,
                n,
                opt.vdd,
                maxtol=1e-6,
            )
            for k, v in out.items():
                np.testing.assert_allclose(v, y[k][j], atol=2e-6)

    def test_clock_reciprocity(self):
        parts = net.ClockParts(inductors=(6.936, 6.664, 7.35, 7.65, 6.3, 6.1))
        opt = net.Channel(ck_parts=parts)
        w = driver.angular_grid(5e5 / 348, 2, 256)
        pair = net.clock_pair(opt, w)
        np.testing.assert_allclose(pair.y[0, 1], pair.y[1, 0], atol=1e-11)
        self.assertGreater(abs(pair.y[0, 1]).max(), 0.001)
        # The passive two-port cannot supply net real power.
        z = pair.y.transpose(2, 0, 1)
        self.assertGreaterEqual(
            np.linalg.eigvalsh(z + z.conj().transpose(0, 2, 1)).min(), -1e-10
        )

    def test_clock_thresholds(self):
        # 2 V/ns differential ramp followed by a flat top.
        y = np.clip(
            np.r_[np.arange(-500, 500), np.arange(500, -500, -1)] * 0.002, -0.44, 0.44
        )
        slew, width, margin, back = net.edge(y, 1.0)
        self.assertAlmostEqual(slew, 2)
        self.assertAlmostEqual(width, 730.0)
        self.assertAlmostEqual(margin, 596.0)
        self.assertEqual(back, 0.0)
        self.assertLess(net.edge(0.5 * y, 1.0)[2], 0.0)
        glitch = y.copy()
        glitch[800:860] = 0.16
        self.assertEqual(net.edge(glitch, 1.0)[0], 0.0)

    def test_two_stage_clock(self):
        opt = net.Channel(vdd=1.283, corner=1)
        p = net.differential(opt, 336)
        self.assertEqual(set(p) & {"C338", "C339", "tee"}, {"C338", "C339", "tee"})
        self.assertGreater(np.max(abs(p["C339"] - p["C338"])), 0.05)
        self.assertAlmostEqual(
            net.clock_summary(opt, 336)["vmin"], 0.203569, delta=0.0001
        )
        for mount in ("capacitor", "upstream_pf"):
            cfg = replace(opt, ck_parts=replace(opt.ck_parts, **{mount: 0.0}))
            self.assertGreater(
                np.max(abs(net.differential(cfg, 336)["ck0.7"] - p["ck0.7"])), 0.008
            )
        with self.assertRaises(ValueError):
            net.ClockParts(inductors=(6.8,) * 4)

    def test_cold_clock(self):
        import corners

        o = net.Channel(vdd=1.283, corner=1)
        self.assertEqual(corners.vector(np.zeros(26), 2, "as_built", 3.3, ""), o)
        a, b = [corners.idle_metrics(o, 324, steps=n) for n in (128, 256)]
        self.assertLess(abs(a["valid_mV"] - b["valid_mV"]), 0.1)
        self.assertGreater(b["valid_mV"], 160.0)
        self.assertGreater(b["valid_width_UI"], 0.86)
        self.assertLess(b["valid_period_error_ps"], 1.0)
        with self.assertRaises(ValueError):
            corners.idle_metrics(o, 324, cycles=17)

    def test_direction_and_convergence(self):
        opt = net.DataChannel()
        for mode in ("write", "read"):
            q = replace(opt, which=mode)
            for key in ("DQ0", "DQ13", "DQ16", "DQ31"):
                a, b = [
                    net.data_eye(q, 360, key, nstep=n, order=order)
                    for n, order in ((144, 5), (288, 7))
                ]
                self.assertLess(abs(a["v"] - b["v"]), 0.012)
                for k in ("setup", "hold"):
                    self.assertLess(abs(a[k] - b[k]), 25)
                self.assertGreater(a["dqs_m"], 0.2)


if __name__ == "__main__":
    unittest.main()
