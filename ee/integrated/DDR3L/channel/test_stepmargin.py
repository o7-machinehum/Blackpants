"""Check VTT load selection, polarity and coupled CKE summaries."""

import tempfile
import unittest
from itertools import product
from pathlib import Path
from unittest.mock import patch

from neighbours import evaluate
import stepmargin as sm


class TerminationReplay(unittest.TestCase):
    def read(self, records):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "sweep.csv"
            p.write_text("load_A,step_mV\n" + records)
            return sm.levels(p)

    def test_separate_peak_for_each_load(self):
        self.assertEqual(
            self.read("0.6,47\n0.39,14\n0.39,33.4\n0.60,53\n0.60,14\n"),
            {"baseline": 31.6, "390mA": 33.4, "600mA": 53.0, "600+rail": 59.79},
        )

    def test_invalid_input(self):
        for sample in ("", "0.39,1\n", "0.6,nan\n", "0.6,-5\n", "0.9,1\n"):
            with self.assertRaises(ValueError):
                self.read("0.39,1\n" + sample)
        for v in (float("nan"), -0.001, float("inf")):
            with self.assertRaisesRegex(ValueError, "VTT"):
                next(evaluate(None, vtt_max=v))

    def test_static_load(self):
        # A linear model at 1.5 V must reduce to the Thevenin solution
        # after the driver's voltage and current axes scale together.
        class Linear:
            volts = 1.5

            def iv(self, v):
                return v / 34, (v - self.volts) / 34, 0

        with patch("stepmargin.driver", return_value=Linear()):
            for ranks, high, offset in product((1, 2), (False, True), (-0.034, 0.034)):
                opt = sm.Channel(ranks=ranks, vdd=1.283)
                drive = opt.vdd if high else 0
                vtt = 0.5 * opt.vdd + offset
                ordinary = 24 if ranks == 1 else 26
                current = ordinary * (vtt - drive) / (36 + 34)
                k = 4700 / (4700 + 34)
                current += (vtt - k * drive) / (36 / ranks + k * 34)
                self.assertAlmostEqual(sm.plateau(opt, high, offset), current)

    def test_plateau_range(self):
        lo, hi = sm.plateau_range(2, (34.2, 36, 37.8))
        self.assertAlmostEqual(lo, -0.332525, places=5)
        self.assertAlmostEqual(hi, 0.348309, places=5)
        self.assertLess(max(map(abs, sm.plateau_range(2, (28.5, 30, 31.5)))), 0.39)

    def test_edges(self):
        with tempfile.TemporaryDirectory() as d:
            base, edges = Path(d) / "sweep.csv", Path(d) / "edges.csv"
            base.write_text("load_A,step_mV\n0.39,14\n0.60,45\n")
            head = (
                "local_pF,gain_S,pole_ns,full_cap,card_uF,contact_mohm,edge_us,"
                "load_A,fast,regulator_mV,step_mV\n"
            )
            lines = [
                f"18,{g},{p},{u},{c},{r},{t},0.6,True,30.4,{g/4}\n"
                for g, p, u, c, r, t in product(
                    (55, 70, 160, 200), (92, 162), (True, False),
                    (0.5, 4.7, 12, 47), (0.1, 60), (0.1, 0.5, 1, 5),
                )
            ]
            edges.write_text(head + "".join(lines) + "10000,55,92,True,0.5,60,5,0.6,True,30.4,99\n")
            offsets = sm.levels(base, edges)
            self.assertEqual(offsets["edges"], 50)
            self.assertAlmostEqual(offsets["edges+rail"], 56.79)
            with self.assertRaises(ValueError):
                sm.levels(base, bus=edges)
            cases = [
                row.replace(",0.6,True,30.4,", f",{load},{fast},{error},")
                for row, load, fast, error in product(
                    lines, (-0.39, 0.39), (True, False), (-30.4, 30.4)
                )
            ]
            edges.write_text(head + "".join(cases))
            self.assertAlmostEqual(sm.levels(base, bus=edges)["bus+rail"], 56.79)
            for broken in (lines[1:], lines + lines[:1]):
                edges.write_text(head + "".join(broken))
                with self.assertRaises(ValueError):
                    sm.levels(base, edges)

    def test_scale_millivolts_once(self):
        with patch("stepmargin.evaluate", return_value=[{"rank": 1}]) as model:
            (row,) = sm.solve(("600mA", 54.0, "job"))
            model.assert_called_once_with("job", vtt_max=0.054)
            self.assertEqual(row, dict(profile="600mA", vtt_mV=54.0, rank=1))

    def test_fail_on_either_limit_and_require_both_signs(self):
        rows = [
            dict(ranks=r, MHz=f, sign=s, margin_mv=s, ring_mv=-s)
            for r, f in ((1, 324), (2, 324), (2, 336))
            for s in (1, -1)
        ]
        self.assertEqual([x["misses"] for x in sm.summary(rows)], [2, 2, 2])
        with self.assertRaisesRegex(ValueError, "directions"):
            list(sm.summary(rows[:-1]))
