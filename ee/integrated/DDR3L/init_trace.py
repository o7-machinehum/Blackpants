"""Compare sampled, pin-level DDR3 initialization against the SPD and D3-01 profile.

Supply consecutive positive CK edges from the end of the powered reset
wait through the quiet time following ZQCL. Align rank samples by launch
cycle. No instruments or bootloader are accessed. This comparison cannot
check analog timing, pin slew, power sequencing or training.
"""

import argparse
import csv
import json
from pathlib import Path
import sys
from dataclasses import dataclass

import spd

PINS = (
    "ck",
    "reset_n",
    "cke0",
    "cke1",
    "cs0_n",
    "cs1_n",
    "ras_n",
    "cas_n",
    "we_n",
    "odt0",
    "odt1",
    "ba",
    "a",
)


class CaptureError(ValueError):
    """Malformed capture or a difference from the selected reference sequence."""


@dataclass
class Progress:
    index: int = 0
    mr_ck: int | None = None
    zq_ck: int | None = None


# D3-01 bench target after a long stop. This is a board-specific allowance
# for the two slow clock termination nodes in channel/settling.py.
SETTLING_US = 50


def pin_decoder(row, line, last, ranks):
    """Read a socket sample and validate the shared controls."""

    def check(ok, message):
        if not ok:
            raise CaptureError(f"line {line}, CK {row.get('ck')}: {message}")

    def value(pin, limit=1):
        s = row[pin]
        try:
            v = int(s, 16 if s.lower().startswith("0x") else 10)
        except (AttributeError, ValueError):
            raise CaptureError(f"line {line}: invalid {pin} {s!r}") from None
        check(0 <= v <= limit, f"{pin} out of range")
        return v

    check(
        set(row) == set(PINS) and all(v is not None for v in row.values()),
        "wrong column count or names",
    )
    ck = value("ck", 2**63 - 1)
    if last is not None:
        check(ck == last + 1, "missing or repeated clock")
    check(value("reset_n"), "start the capture after RESET# rises")
    enable = [value(f"cke{i}") for i in range(ranks)]
    check(len(set(enable)) == 1, "CKE branches disagree")
    return ck, enable[0], value, check


def compare(records, profile, *, check_settling=False):
    """Check the command fields consumed by each rank on every captured edge."""
    modes = profile["mrs_reference"]["ranks"]
    waits = profile["device_clock_limits"]["reference_waits_nCK"]
    warm = SETTLING_US * profile["device_clock_limits"]["clock_MHz"]
    pre_cke = warm + waits["tCKSRX"]
    active = [Progress() for _ in modes]
    events = []
    first = last = wake = None
    for line, row in enumerate(records, 2):
        ck, enabled, value, check = pin_decoder(row, line, last, len(active))
        if last is None:
            first = ck
        last = ck
        if not enabled:
            check(wake is None, "CKE dropped during initialization")
            continue

        if wake is None:
            wake = ck
            check(
                ck - first >= waits["tCKSRX"], "too few CK periods captured before CKE"
            )
            if check_settling:
                check(
                    ck - first >= pre_cke,
                    f"capture must include at least {pre_cke} consecutive pre-CKE clocks at this nominal frequency",
                )
        for i, progress in enumerate(active):
            check(value(f"odt{i}") == 0, f"ODT{i} asserted during initialization")
            if value(f"cs{i}_n"):
                continue
            cmd = tuple(value(p) for p in ("ras_n", "cas_n", "we_n"))
            if cmd == (1, 1, 1):
                continue
            check(ck - wake >= waits["tXPR"], f"rank {i} command inside tXPR")
            expected = modes[i]["commands"]
            if progress.index < len(expected):
                target = expected[progress.index]
                mr = target["MR"]
                check(cmd == (0, 0, 0), f"expected MR{mr} for rank {i}")
                check(
                    progress.mr_ck is None or ck - progress.mr_ck >= waits["tMRD"],
                    f"rank {i} tMRD",
                )
                ba, a = value("ba", 7), value("a", 65535)
                check(
                    (ba, a) == (target["J301_BA"], int(target["J301_A"], 16)),
                    f"rank {i} MR{mr} needs BA={target['J301_BA']} A={target['J301_A']}, saw BA={ba} A=0x{a:04X}",
                )
                progress.mr_ck = ck
                progress.index += 1
                events.append(
                    dict(ck=ck, rank=i, command=f"MR{mr}", ba=ba, a=f"0x{a:04X}")
                )
            else:
                check(
                    progress.zq_ck is None,
                    f"rank {i} expected DES/NOP through end of capture",
                )
                check(
                    cmd == (1, 1, 0) and value("a", 65535) & (1 << 10),
                    f"rank {i} expected ZQCL",
                )
                check(ck - progress.mr_ck >= waits["tMOD"], f"rank {i} tMOD")
                progress.zq_ck = ck
                events.append(dict(ck=ck, rank=i, command="ZQCL"))

    if wake is None:
        raise CaptureError("missing CKE release")
    allowed = []
    for i, p in enumerate(active):
        if p.zq_ck is None:
            raise CaptureError(f"rank {i} sequence incomplete")
        end = max(p.mr_ck + waits["tDLLK"], p.zq_ck + waits["tZQinit"])
        if last + 1 < end:
            raise CaptureError(f"rank {i} needs quiet clocks through CK {end - 1}")
        allowed.append(end)
    return dict(
        profile=profile["profile"],
        spd_hash=profile["sha256"],
        clock_mhz=profile["device_clock_limits"]["clock_MHz"],
        cke_rise=wake,
        captured_pre_cke_nck=wake - first,
        recommended_pre_cke_nck=pre_cke,
        covers_settling_window=wake - first >= pre_cke,
        events=events,
        earliest_next_ck_by_rank=allowed,
        status="initial command comparison only",
        qualified=False,
    )


def check_file(path, profile, *, check_settling=False):
    with path.open(newline="", encoding="utf-8-sig") as f:
        rows = csv.DictReader(f, strict=True)
        if tuple(rows.fieldnames or []) != PINS:
            raise CaptureError("expected header " + ",".join(PINS))
        return compare(rows, profile, check_settling=check_settling)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("image", type=Path, help="original binary SPD dump")
    p.add_argument("trace", type=Path, help="socket-level samples in CSV format")
    p.add_argument("--clock-mhz", type=int, choices=(324, 336), required=True)
    p.add_argument("--expect", type=int, choices=(1, 2), required=True)
    p.add_argument(
        "--check-settling",
        action="store_true",
        help="require 50 us at nominal CK plus five pre-CKE periods from the first captured edge",
    )
    args = p.parse_args()
    try:
        profile = spd.inspect(args.image.read_bytes(), args.expect, args.clock_mhz)
        report = check_file(args.trace, profile, check_settling=args.check_settling)
    except (OSError, ValueError, csv.Error) as exc:
        print(f"Rejected {args.trace} ({exc})", file=sys.stderr)
        return 1
    print(json.dumps(report, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
