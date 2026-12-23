"""Test the paired interfaces using exported artwork and disposable copies."""

import os
from pathlib import Path
import shutil
import tempfile
import unittest

import verify_pairs as v


class Geometry(unittest.TestCase):
    def test_angles(self):
        p = (0, 0, 0)
        self.assertEqual(v.bend((-8, 0, 0), p, (1, 1, 0)), 45)
        self.assertEqual(v.bend((-8, 0, 0), p, (0, 1, 0)), 90)
        self.assertEqual(v.bend((-8, 0, 0), p, (0, 0, 7)), 0)

    def test_ground_via(self):
        plot = """%TA.AperFunction,ViaPad*%
%ADD20C,0.350000*%
G04 APERTURE END LIST*
%TO.N,GND*%
D17*
X120Y220D03*
D20*
X220Y100D03*
%TO.N,VBUS*%
X310Y110D03*
"""
        self.assertEqual(v.ground_vias(plot), {(220, 100)})


@unittest.skipUnless(
    os.getenv("GERBER_JOB_DIR"), "Needs D3-02 X2 artwork and PTH drills"
)
class Pairs(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.p = Path(tmp.name)
        src = Path(os.environ["GERBER_JOB_DIR"])
        copper, _ = v.copper.read_job(src)
        for f in [*copper.values(), *src.glob("*.gbrjob"), *src.glob("*-PTH.drl")]:
            shutil.copyfile(f, self.p / f.name)

    def alter(self, pattern, before, after):
        (p,) = self.p.glob(pattern)
        s = p.read_text()
        self.assertEqual(s.count(before), 1)
        p.write_text(s.replace(before, after))
        with self.assertRaises(ValueError):
            v.inspect(self.p)

    def test_nominal(self):
        rows = {r["pair"]: r for r in v.inspect(self.p)}
        self.assertEqual(len(rows), 9)
        self.assertAlmostEqual(rows["USB-C A"]["difference_mm"], 0.671514, 5)
        self.assertAlmostEqual(rows["USB-C B"]["difference_mm"], -0.671515, 5)
        self.assertAlmostEqual(rows["USB host"]["positive_mm"], 54.631327, 5)
        for name, count in [
            ("J4", 0),
            ("J5", 0),
            ("DSI CK", 1),
            ("DSI D0", 1),
            ("DSI D1", 1),
            ("STM32", 2),
        ]:
            self.assertEqual(rows[name]["via_count_per_leg"], count)
            self.assertLess(abs(rows[name]["difference_mm"]), 0.00001)

    def test_reversible_contact_lengths(self):
        rows = {r["pair"]: r for r in v.inspect(self.p)}
        a, b = rows["USB-C A"], rows["USB-C B"]
        for row in (a, b):
            self.assertEqual(row["via_count_per_leg"], 0)
            self.assertEqual(row["via_travel_mm_per_leg"], 0)
            self.assertLessEqual(row["max_turn_deg"], 45.001)
            self.assertLess(max(row["positive_mm"], row["negative_mm"]), 25)
        self.assertAlmostEqual(a["unused_dp_mm"], 0)
        self.assertAlmostEqual(b["unused_dp_mm"], 2.231729)
        self.assertAlmostEqual(a["unused_dm_mm"], 0.8225)
        self.assertAlmostEqual(b["unused_dm_mm"], 1.711201)
        self.assertAlmostEqual(a["difference_mm"] + b["difference_mm"], 0, 5)

    def test_oversize_contact_link(self):
        # Both contact pads remain connected through a detour.
        self.alter(
            "*.gbl",
            "X37950000Y-60037000D02*\nX37950000Y-59623000D01*",
            "X37950000Y-60037000D02*\nX36950000Y-60037000D01*\n"
            "X36950000Y-59623000D01*\nX37950000Y-59623000D01*",
        )

    def test_swapped_pin(self):
        self.alter("*.gtl", "%TO.P,J801,17,Pin_17_17*", "%TO.P,J801,18,Pin_18_18*")

    def test_undrilled_port(self):
        self.alter("*-PTH.drl", "X68.06Y-69.55\n", "")

    def test_missing_trace(self):
        self.alter("*.gtl", "X70198000Y-111424238D01*", "X70198000Y-111424238D02*")

    def test_stub(self):
        tail = "X70198000Y-113211000D02*\nX70079000Y-113330000D01*"
        self.alter(
            "*.gtl", tail, tail + "\nX70198000Y-113211000D02*\nX69998000Y-113211000D01*"
        )
