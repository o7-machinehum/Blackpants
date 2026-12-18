"""Synthetic pin traces for the D3-01 quiet refresh profile."""

import csv
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

import refresh_trace as tr
import spd
from test_spd import sample, checksum


def command(rank, command=1, bank=0, address=0):
    return dict(
        cs0_n=str(int(rank == 1)),
        cs1_n=str(int(rank == 0)),
        ras_n=str((command >> 2) & 1),
        cas_n=str((command >> 1) & 1),
        we_n=str(command & 1),
        ba=str(bank),
        a=hex(address),
    )


def trace(changes, length, offset=0):
    idle = dict.fromkeys(tr.PINS, "1")
    idle.update(odt0="0", odt1="0", ba="0", a="0")
    for i in range(length):
        yield idle | {"ck": str(i + offset)} | changes.get(i, {})


class Refresh(unittest.TestCase):
    def setUp(self):
        self.one = spd.inspect(sample(1), 1, 324)
        self.two = spd.inspect(sample(2), 2, 336)
        self.mirror = spd.inspect(sample(2, True), 2, 336)
        self.cycle = {0: command(0), 88: command(1), 1000: command(0), 1088: command(1)}

    def test_nominal(self):
        for profile in (self.two, self.mirror):
            q = tr.compare(trace(self.cycle, 1176, 1200), profile, rate=2, ppm=100)
            self.assertEqual(q["tRFC_min_nck"], 88)
            self.assertEqual(q["tREFI_max_nck"], 1310)
            self.assertEqual(q["refresh_counts"], [2, 2])
            self.assertEqual(q["max_gap_by_rank_nck"], [1000, 1000])
            self.assertEqual(q["closest_refresh_nck"], 88)
            self.assertFalse(q["qualified"])

    def test_single_rank(self):
        # Ignore missing signals on a module with no second rank.
        rows = {0: command(0), 1: dict(cke1="X", odt1="X", cs1_n="X"), 2527: command(0)}
        q = tr.compare(trace(rows, 2612), self.one)
        self.assertEqual(q["tRFC_min_nck"], 85)
        self.assertEqual(q["max_gap_by_rank_nck"], [2527])
        with self.assertRaisesRegex(tr.CaptureError, "no-posting"):
            tr.compare(trace(rows, 2612), self.one, rate=2)

    def test_overlap(self):
        for ck, change, e in (
            (0, command(None), "simultaneous"),
            (87, command(1), "overlaps"),
            (4, command(1, 3), "overlaps"),
            (70, dict(odt1="1"), "inside"),
            (92, dict(cke0="0"), "branches"),
            (300, dict(cke1="0", cke0="0"), "CKE high"),
            (301, dict(odt0="1", odt1="1"), "both ODT"),
            (999, dict(odt1="1"), "guard"),
            (333, dict(ck="332"), "repeated"),
            (2, dict(reset_n="0"), "RESET"),
        ):
            with self.subTest(ck=ck), self.assertRaisesRegex(tr.CaptureError, e):
                tr.compare(trace(self.cycle | {ck: change}, 1176), self.two)

    def test_banks(self):
        ev = {
            200: command(1, 3, 3),
            205: command(1, 4, 3, 0x400),
            225: command(1, 3, 3),
            230: command(1, 5, 3),
            237: command(None, 2, 0, 0x400),
        }
        good = self.cycle | ev
        tr.compare(trace(good, 1176), self.mirror)
        for ck, change, e in (
            (204, command(1, 4, 3), "tRCD"),
            (205, command(1, 4, 1), "without ACT"),
            (224, command(1, 3, 3), "not ready"),
            (236, command(1, 2, 3), "too early"),
            (237, command(1, 2, 1), "bank open"),
            (999, command(1, 2, 3), "incomplete"),
        ):
            with self.subTest(ck=ck), self.assertRaisesRegex(tr.CaptureError, e):
                tr.compare(trace(good | {ck: change}, 1176), self.mirror)

    def test_read_drain(self):
        a = {978: command(1, 3, 6), 990: command(1, 5, 6, 0x400)}
        tr.compare(trace(self.cycle | a, 1176), self.two)
        with self.assertRaisesRegex(tr.CaptureError, "guard"):
            tr.compare(trace(self.cycle | {978: a[978], 991: a[990]}, 1176), self.two)

    def test_posting_and_boundaries(self):
        with self.assertRaisesRegex(tr.CaptureError, "two refreshes"):
            tr.compare(trace({0: command(0), 88: command(1)}, 176), self.two)
        with self.assertRaisesRegex(tr.CaptureError, "final refresh"):
            tr.compare(trace(self.cycle, 1175), self.two)
        with self.assertRaisesRegex(tr.CaptureError, "end of trace"):
            tr.compare(trace(self.cycle, 3621), self.two)
        with self.assertRaisesRegex(tr.CaptureError, "no-posting"):
            tr.compare(trace({}, 2621), self.two)
        with self.assertRaisesRegex(tr.CaptureError, "16 refreshes"):
            tr.compare(
                trace({i * 85: command(0) for i in range(17)}, 17 * 85), self.one
            )

    def test_frequency_and_spd(self):
        t = tr.limits(self.two, 1, 10000)
        self.assertEqual((t["tRFC"], t["tREFI"]), (89, 2594))
        with self.assertRaisesRegex(tr.CaptureError, "overlaps"):
            tr.compare(trace(self.cycle, 1176), self.two, ppm=10000)
        d = sample(2)
        d[24:26] = (280 * 8).to_bytes(2, "little")
        profile = spd.inspect(checksum(d), 2, 336)
        self.assertEqual(tr.limits(profile, 1, 0)["tRFC"], 95)
        with self.assertRaisesRegex(tr.CaptureError, "overlaps"):
            tr.compare(trace(self.cycle, 1176), profile)
        for r, p in ((3, 0), (1, -1), (1, 10001)):
            with self.assertRaises(ValueError):
                tr.limits(self.two, r, p)

    def test_file(self):
        with TemporaryDirectory() as work:
            path = Path(work) / "pins.csv"
            with path.open("w", newline="") as f:
                writer = csv.DictWriter(f, tr.PINS)
                writer.writeheader()
                writer.writerows(trace(self.cycle, 1176))
            self.assertEqual(tr.check_file(path, self.two)["samples"], 1176)
            path.write_text("ck,cs0_n\n1,0\n")
            with self.assertRaisesRegex(tr.CaptureError, "header"):
                tr.check_file(path, self.two)


if __name__ == "__main__":
    unittest.main()
