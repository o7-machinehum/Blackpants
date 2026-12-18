"""Independent checks for field extraction, traversal and multiconductor solver."""

import os
import unittest
from dataclasses import replace
from pathlib import Path
import numpy as np
from scipy.linalg import expm

import coupled
from cross_section import lines, modes
import driver
import network as net
import parallel


class Fields(unittest.TestCase):
    def test_isolated(self):
        for inner, width, z, t in (
            (False, 0.1143, 49.72, 5.823),
            (True, 0.11, 48.62, 6.759),
        ):
            L, C = lines(inner, (width,), (), 0.003)
            self.assertAlmostEqual(float(np.sqrt(L[0, 0] / C[0, 0])), z, delta=0.25)
            self.assertAlmostEqual(float(np.sqrt(L[0, 0] * C[0, 0])), t, delta=0.012)

    def test_matrix_and_modes(self):
        for inner, w in ((False, 0.1143), (True, 0.11)):
            L, C = lines(inner, (w,) * 3, (0.2, 0.35), 0.004)
            for array in (L, C):
                np.testing.assert_allclose(array, array.T, atol=1e-10)
                self.assertGreater(min(np.linalg.eigvalsh(array)), 0)
            self.assertGreater(L[0, 1], L[0, 2])
            self.assertLess(C[0, 1], C[0, 2])
            self.assertLess(C[0, 2], 0.0)
            even, te, odd, to, kl, kc = modes(inner, w, 0.204, 0.004)
            self.assertGreater(even, odd)
            self.assertGreater(te, to)
            self.assertGreater(kl, kc)
            self.assertGreater(kl, modes(inner, w, 0.41, 0.004)[4])

    def test_chain_matrix_against_block_exponential(self):
        loss = net.RLGC()
        L, C = lines(False, (0.1143,) * 3, (0.203898, 0.28168), 0.004)
        w = np.array([0, 0.0001, 0.003, 0.012, 0.044])
        mm = 13.7
        a, b, c, d = coupled.coupled(w, loss, L, C, mm)
        for i, f in enumerate(w):
            z = 1j * f * L + np.eye(3) * (
                loss.dc + (1 + 1j) * loss.skin * np.sqrt(500 * f / np.pi)
            )
            y = f * C * (1j + loss.tan)
            zero = 0 * z
            block = expm(mm * np.block([[zero, z], [y, zero]]))
            np.testing.assert_allclose(
                np.block([[a[i], b[i]], [c[i], d[i]]]), block, rtol=1e-10, atol=1e-9
            )

    def test_projected_section(self):
        def trace(start, end):
            return parallel.Run(
                "line",
                start,
                end,
                0.11,
                float(np.linalg.norm(np.subtract(start, end))),
                0.0,
                5,
            )

        a = trace((1.0, 2.0), (11.0, 2.0))
        b = trace((12.0, 2.46), (8.0, 2.46))
        s = parallel.geo(a, b, 0.36)
        self.assertAlmostEqual(s.gap, 0.35)
        self.assertEqual((s.direction, s.mm, s.pa, s.pb), (-1, 3.0, 7.0, 4.0))
        self.assertIsNone(parallel.geo(a, b, 0.30))
        self.assertIsNone(parallel.geo(a, trace((8, 2), (9, 3)), 0.5))


@unittest.skipUnless(
    os.getenv("GERBER_JOB_DIR"), "set GERBER_JOB_DIR to compare the D3-01 copper export"
)
class Board(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows = list(
            parallel.routes(
                Path(os.environ["GERBER_JOB_DIR"]),
                Path(__file__).resolve().parent.parent / "routes.csv",
            )
        )

    def test_order_and_coverage(self):
        for keys in parallel.GROUPS:
            g = parallel.bundle(self.rows, keys)
            self.assertEqual(g, parallel.bundle(self.rows[::-1], keys))
            self.assertTrue(g.parallel())
            total = np.sum([s.lengths for s in g.spans], axis=0)
            ref = [net.paths()[k]["trunk"][i][-1] for k, i in zip(keys, g.index)]
            np.testing.assert_allclose(total, ref, rtol=0.0, atol=1e-5)
        q = parallel.bundle(self.rows, parallel.GROUPS[1])
        close = sum(
            mm
            for (a, b, d), mm in q.parallel().items()
            if {a, b} == {"DQ11", "DQ3"} and d < 0.21
        )
        self.assertAlmostEqual(close, 8.14587, places=4)

    def test_damaged_path(self):
        keys = parallel.GROUPS[2]
        rows = list(self.rows)
        j = next(
            i
            for i, v in enumerate(rows)
            if v.sig == keys[0] and v.layer == 0 and v.length > 3
        )
        rows[j] = replace(rows[j], offset=rows[j].offset + 0.1)
        with self.assertRaises(ValueError):
            parallel.bundle(rows, keys)

    def test_single_line_reduction(self):
        for kind in ("CA", "write", "read"):
            ca = kind == "CA"
            g = parallel.bundle(self.rows, parallel.GROUPS[0 if ca else 1])
            opt = net.Channel() if ca else net.DataChannel(which=kind)
            ui = (1.0e6 if ca else 5.0e5) / 336
            bits = np.array([[1, 1, 0]] * 4 + [[0, 0, 1]] * 4)
            steps = 192
            w = driver.angular_grid(ui, len(bits), steps)
            reduced = coupled.Multi(opt, g, kind, w, independent=True)
            q = reduced.drive(bits, ui, steps, vtt=0.0316)
            for i, key in enumerate(g.nets):
                if key == "CKE":
                    reference = net.enable_wave(opt, bits[:, i], ui, steps, 0.0316)
                elif ca:
                    reference = driver.solve(
                        net.link(w, opt, key),
                        driver.driver("CA", opt.drive),
                        bits[:, i],
                        ui,
                        steps,
                        opt.vdd,
                    )
                else:
                    reference = net.data_voltages(opt, key, ui, steps, bits[:, i])
                for pin, v in q[key].items():
                    if "." in pin or pin == "rx":
                        np.testing.assert_allclose(
                            v, reference[pin], rtol=0.0, atol=2e-6
                        )
            multi = coupled.Multi(opt, g, kind, w, step=0.004)
            r = multi.drive(bits, ui, steps, vtt=0.0316)
            change = max(
                np.max(abs(q[key][pin] - v))
                for key in g.nets
                for pin, v in r[key].items()
                if "." in pin or pin == "rx"
            )
            self.assertTrue(0.0001 < change < 0.1)


if __name__ == "__main__":
    unittest.main()
