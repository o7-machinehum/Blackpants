"""Constructed edge samples. No measured data or register writes."""

import csv
from pathlib import Path
import tempfile
import unittest

import init_trace as tr
import spd
from test_spd import sample


def capture(mirror=False):
    # 336 MHz, 260 ns tRFC. CKE at 5, first MRS at 96.
    out = [
        dict(
            zip(
                tr.PINS,
                map(
                    str, [i, 1, int(i >= 5), int(i >= 5), 1, 1, 1, 1, 1, 0, 0, "x", "x"]
                ),
            )
        )
        for i in range(632)
    ]

    def command(i, cs0, cs1, ba, a):
        out[i].update(
            cs0_n=str(cs0),
            cs1_n=str(cs1),
            ras_n="0",
            cas_n="0",
            we_n="0",
            ba=str(ba),
            a=a,
        )

    for i, (ba, a) in enumerate([(2, "0"), (3, "0"), (1, "0x0006"), (0, "0x1520")]):
        command(96 + 4 * i, 0, int(mirror), ba, a)
    if mirror:
        for i, (ba, a) in enumerate([(1, "0"), (3, "0"), (2, "6"), (0, "0x14C0")]):
            command(97 + 4 * i, 1, 0, ba, a)
        out.append(out[-1] | {"ck": "632"})
    out[120 + int(mirror)].update(cs0_n="0", cs1_n="0", we_n="0", a="0x400")
    return out


class Checks(unittest.TestCase):
    def setUp(self):
        self.two = spd.inspect(sample(2), 2, 336)
        self.mirror = spd.inspect(sample(2, True), 2, 336)

    def test_one(self):
        one = spd.inspect(sample(1), 1, 336)
        data = capture()
        for q in data:
            q.update(cke1="x", cs1_n="x", odt1="x")
        report = tr.compare(data, one)
        self.assertEqual(report["earliest_next_ck_by_rank"], [632])
        self.assertFalse(report["qualified"])
        with self.assertRaises(tr.CaptureError):
            tr.compare(data, self.two)

    def test_mirror(self):
        self.assertEqual(
            tr.compare(capture(True), self.mirror)["earliest_next_ck_by_rank"],
            [633, 633],
        )
        self.assertEqual(len(tr.compare(capture(), self.two)["events"]), 10)
        with self.assertRaisesRegex(tr.CaptureError, "rank 1 MR2"):
            tr.compare(capture(), self.mirror)
        data = capture(True)
        data[109]["a"] = "0x1520"
        with self.assertRaisesRegex(tr.CaptureError, "rank 1 MR0"):
            tr.compare(data, self.mirror)

    def test_cycles(self):
        with self.assertRaisesRegex(tr.CaptureError, "quiet"):
            tr.compare(capture()[:-1], self.two)
        with self.assertRaisesRegex(tr.CaptureError, "too few"):
            tr.compare(capture()[1:], self.two)
        for i, msg in [(96, "tXPR"), (104, "tMRD"), (120, "tMOD")]:
            data = capture()
            data[i - 1] = data[i] | {"ck": str(i - 1)}
            with self.assertRaisesRegex(tr.CaptureError, msg):
                tr.compare(data, self.two)

    def test_missing_and_wrong(self):
        for i, change in [
            (3, {"ck": "5"}),
            (6, {"cke0": "0"}),
            (7, {"cke0": "0", "cke1": "0"}),
            (33, {"reset_n": "0"}),
            (5, {"odt1": "1"}),
            (104, {"cs0_n": "1"}),
            (108, {"a": "0x1F14"}),
            (108, {"ba": "-1"}),
            (120, {"a": "0x0"}),
            (121, {"cs0_n": "0", "we_n": "0"}),
            (108, {"ras_n": "x"}),
            (107, {"bad": "1"}),
        ]:
            with self.subTest(i=i, change=change), self.assertRaises(tr.CaptureError):
                data = capture()
                data[i].update(change)
                tr.compare(data, self.two)

    def test_settling(self):
        # Exercise the exact boundary with a nonzero start index to ensure
        # a large absolute timestamp cannot masquerade as a long capture.
        for rate, total in ((324, 16205), (336, 16805)):
            cfg = spd.inspect(sample(2), 2, rate)

            def edges(extra):
                base = capture()
                for i in range(extra):
                    yield base[0] | dict(ck=str(97500 + i))
                for i, row in enumerate(base):
                    yield row | dict(ck=str(97500 + extra + i))

            self.assertFalse(tr.compare(edges(0), cfg)["covers_settling_window"])
            with self.assertRaisesRegex(tr.CaptureError, str(total)):
                tr.compare(edges(total - 6), cfg, check_settling=True)
            q = tr.compare(edges(total - 5), cfg, check_settling=True)
            self.assertTrue(q["covers_settling_window"])
            self.assertEqual(q["recommended_pre_cke_nck"], total)
            self.assertEqual(q["captured_pre_cke_nck"], total)
            self.assertFalse(q["qualified"])

    def test_csv(self):
        with tempfile.TemporaryDirectory() as path:
            table = Path(path) / "samples.csv"
            with table.open("w", newline="") as f:
                w = csv.DictWriter(f, fieldnames=tr.PINS)
                w.writeheader()
                w.writerows(capture(True))
            self.assertEqual(tr.check_file(table, self.mirror)["cke_rise"], 5)
            table.write_text("ck,cke0\n0,1\n")
            with self.assertRaises(tr.CaptureError):
                tr.check_file(table, self.two)


if __name__ == "__main__":
    unittest.main()
