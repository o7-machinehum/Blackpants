"""Check a normal-operation D3-01 socket capture against a quiet refresh schedule.

Use a contiguous CK trace after initialization, starting with all banks
precharged. The trial schedule deliberately disallows posted refresh and
overlap across ranks. This checks the assumptions of the bench power study.
It does not prove full protocol, analog timing, power or data integrity.
"""

import argparse
from collections import deque
import csv
from dataclasses import dataclass, field
from fractions import Fraction
import json
from math import ceil
from pathlib import Path
import sys

import spd
from init_trace import CaptureError, PINS, pin_decoder


@dataclass
class Bank:
    opened: int | None = None
    precharge_after: int = 0
    ready: int = 0

    def precharge(self, ck, rp):
        # Keep a full tRP even if PRE targets an already idle bank.
        self.opened = None
        self.ready = max(self.ready, ck + rp)


@dataclass
class Rank:
    banks: list[Bank] = field(default_factory=lambda: [Bank() for _ in range(8)])
    recent: deque = field(default_factory=deque)
    count: int = 0
    max_gap: int = 0

    def record(self, ck, span, check):
        if self.recent:
            self.max_gap = max(self.max_gap, ck - self.recent[-1])
        while self.recent and ck - self.recent[0] >= span:
            self.recent.popleft()
        check(len(self.recent) < 16, "more than 16 refreshes within two tREFI")
        self.recent.append(ck)
        self.count += 1


def limits(profile, rate, ppm):
    if rate not in (1, 2) or not isinstance(ppm, int) or not 0 <= ppm <= 10000:
        raise ValueError(
            "Use 1x or 2x refresh and a clock uncertainty of 0 to 10000 ppm"
        )
    d = profile["device_clock_limits"]
    mhz = d["clock_MHz"]
    fast = Fraction(10**12, mhz * (10**6 + ppm))
    slow = Fraction(10**12, mhz * (10**6 - ppm))
    interval = 7_800_000 // rate
    t = profile["minimum_ps"]
    wr = d["MR0_write_recovery_nCK"]
    waits = spd.device_waits(t, fast, d["reference_bin_MT_s"], wr)
    waits.update(
        tRFC=ceil(t["tRFC"] / fast),
        tREFI=interval // slow,
        burst_window=ceil(2 * interval / fast),
    )
    return waits


def compare(records, profile, *, rate=1, ppm=0):
    """No memory training, reset, power-down, self-refresh or MRS in this capture."""
    timing = limits(profile, rate, ppm)
    mode = profile["mrs_reference"]
    cl, cwl = mode["cas"], mode["cwl"]
    ranks = [Rank() for _ in range(profile["ranks"])]
    first = last = last_ref = min_separation = None
    busy_until = drain_until = 0
    for line, row in enumerate(records, 2):
        ck, enabled, value, check = pin_decoder(row, line, last, len(ranks))
        if first is None:
            first = ck
        last = ck
        check(enabled, "capture normal operation with CKE high")
        odt = sum(value(f"odt{i}") for i in range(len(ranks)))
        check(odt <= 1, "both ODT inputs high")
        if odt:
            check(ck >= busy_until, "ODT asserted inside the refresh window")
            # Conservative extra quiet time for the bench, not a DRAM timing field.
            drain_until = max(drain_until, ck + 8)

        for i, rank in enumerate(ranks):
            prev = rank.recent[-1] if rank.recent else first - 1
            # REF is still possible on this edge.
            check(
                ck - prev <= timing["tREFI"],
                f"rank {i} exceeds the no-posting tREFI limit",
            )
        selected = [i for i in range(len(ranks)) if not value(f"cs{i}_n")]
        if not selected:
            continue
        cmd = value("ras_n") * 4 + value("cas_n") * 2 + value("we_n")
        if cmd == 7:
            continue  # NOP
        check(ck >= busy_until, f"command overlaps a refresh before CK {busy_until}")
        if cmd == 1:  # REF
            check(len(selected) == 1, "simultaneous rank refresh")
            check(ck >= drain_until, "data or ODT guard overlaps refresh")
            for r, rank in enumerate(ranks):
                for bank in rank.banks:
                    check(bank.opened is None, f"rank {r} bank open during refresh")
                    check(ck >= bank.ready, f"rank {r} precharge incomplete at refresh")
            ranks[selected[0]].record(ck, timing["burst_window"], check)
            if last_ref is not None:
                gap = ck - last_ref
                min_separation = (
                    gap if min_separation is None else min(min_separation, gap)
                )
            last_ref = ck
            busy_until = ck + timing["tRFC"]
            continue

        check(cmd in (2, 3, 4, 5), "capture outside the normal-operation profile")
        check(
            cmd == 2 or len(selected) == 1,
            "data or activate command selects both ranks",
        )
        # Tracking in socket coordinates also works for mirrored BA0/BA1.
        # Neither address permutation changes A10.
        all_or_auto = cmd != 3 and bool(value("a", 65535) & (1 << 10))
        for i in selected:
            banks = ranks[i].banks
            if cmd == 2:  # PRE or PREA
                for bank in banks if all_or_auto else [banks[value("ba", 7)]]:
                    check(ck >= bank.precharge_after, f"rank {i} precharge too early")
                    bank.precharge(ck, timing["tRP"])
                continue
            bank = banks[value("ba", 7)]
            if cmd == 3:  # ACT
                check(
                    bank.opened is None and ck >= bank.ready, f"rank {i} bank not ready"
                )
                bank.opened = ck
                bank.precharge_after = ck + timing["tRAS"]
                continue
            check(bank.opened is not None, f"rank {i} access without ACT")
            check(ck - bank.opened >= timing["tRCD"], f"rank {i} tRCD")
            if cmd == 4:  # WRITE, BL8, AL0
                done = ck + cwl + 4
                earliest = done + timing["tWR"]
            else:  # READ
                done = ck + cl + 4
                earliest = ck + timing["tRTP"]
            bank.precharge_after = max(bank.precharge_after, earliest)
            if all_or_auto:
                bank.precharge(bank.precharge_after, timing["tRP"])
            drain_until = max(drain_until, done)

    if last is None or any(rank.count < 2 for rank in ranks):
        raise CaptureError("capture at least two refreshes of every fitted rank")
    if last + 1 < busy_until:
        raise CaptureError(f"include the final refresh through CK {busy_until - 1}")
    # The next edge must still be a permissible time for a refresh.
    if any(last + 1 - rank.recent[-1] > timing["tREFI"] for rank in ranks):
        raise CaptureError("incomplete interval at end of trace")
    return dict(
        profile=profile["profile"],
        spd_hash=profile["sha256"],
        clock_mhz=profile["device_clock_limits"]["clock_MHz"],
        clock_ppm=ppm,
        refresh_rate=rate,
        samples=last - first + 1,
        refresh_counts=[r.count for r in ranks],
        max_gap_by_rank_nck=[r.max_gap for r in ranks],
        closest_refresh_nck=min_separation,
        tRFC_min_nck=timing["tRFC"],
        tREFI_max_nck=timing["tREFI"],
        status="quiet refresh comparison only",
        qualified=False,
    )


def check_file(path, profile, **options):
    with path.open(newline="", encoding="utf-8-sig") as f:
        rows = csv.DictReader(f, strict=True)
        if tuple(rows.fieldnames or []) != PINS:
            raise CaptureError("expected header " + ",".join(PINS))
        return compare(rows, profile, **options)


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("image", type=Path, help="original binary SPD dump")
    ap.add_argument("trace", type=Path, help="same CK and pin columns as init_trace.py")
    ap.add_argument("--expect", type=int, choices=(1, 2), required=True)
    ap.add_argument("--clock-mhz", type=int, choices=(324, 336), required=True)
    ap.add_argument(
        "--rate",
        type=int,
        choices=(1, 2),
        required=True,
        help="1 for normal refresh or 2 for twice the rate",
    )
    ap.add_argument(
        "--ppm", type=int, default=0, help="symmetric CK uncertainty in ppm"
    )
    args = ap.parse_args()
    try:
        profile = spd.inspect(args.image.read_bytes(), args.expect, args.clock_mhz)
        report = check_file(args.trace, profile, rate=args.rate, ppm=args.ppm)
    except (ValueError, OSError, csv.Error) as exc:
        print(f"Rejected {args.trace} ({exc})", file=sys.stderr)
        return 1
    print(json.dumps(report, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
