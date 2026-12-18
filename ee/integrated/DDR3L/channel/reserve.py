"""Stress the 324 and 336 MHz windows with longer patterns and explicit budgets.

This is not a substitute for a controller timing specification. In
particular, a positive return budget is the amount still available for
the A523 receiver and the other omitted uncertainties combined.
"""

import argparse
import csv
from dataclasses import replace
from multiprocessing import Pool
from pathlib import Path

import numpy as np
from driver import verify_fixtures
from level import legs
from network import ClockParts, address_pins, command, data_eye, limits, paths, strobe
from simulate import command_sweep, data_sweep

RATES = (324, 336)
STRENGTH = (34, 40, 49, 60, 80, 120)


def budgets(signal, mhz):
    """Charge the largest nonnegative corrections in tables 62 and 67.

    AC135/DC90 margin to either edge. Data-sheet slew combinations
    outside the tabulated ranges still require validation. For a read,
    reserve the entire 800-rate tDQSQ at the front, then convert the
    0.38 CK minimum tQH to an erosion from 0.5 CK and debit the maximum
    period jitter once, following Table 58 note 21.
    """
    if mhz not in RATES:
        raise ValueError("Revisit timing bin")
    if signal == "CA":
        a, b = limits(mhz)
        return a + 108, b + 95, 213, 900
    if signal == "write":
        a, b = limits(mhz, "DQ")
        return a + 68, b + 45, 113, 600
    if signal == "read":
        return 200, 0.12 * 1.0e6 / mhz + 100, 0, 0
    raise ValueError(signal)


def contiguous(q):
    """Width in bins of the above-threshold run containing sample center."""
    c = len(q) // 2
    if not q[c]:
        return 0
    left = np.flatnonzero(~q[:c])
    right = np.flatnonzero(~q[c + 1 :])
    return int(
        (c + 1 + right[0] if len(right) else len(q))
        - (1 + left[-1] if len(left) else 0)
    )


def stress(kind, f, vdd, x, ui, steps, noise):
    if len(x) != 2 * steps or not np.all(np.isfinite(x)):
        raise ValueError("Incomplete envelope")
    ref = vdd * 0.02 + noise
    ac = 0.135 + ref
    setup, hold, tvac, ipw = budgets(kind, f)
    # Calculate the time on either side from the continuous interval
    # containing the intended sample. Exclude both bounding cells.
    valid = x >= ac
    if not valid[steps]:
        a = b = -ui
    else:
        before = np.flatnonzero(~valid[:steps])
        after = np.flatnonzero(x[steps + 1 :] < 0.090 + ref)
        a = (steps - (before[-1] + 1 if len(before) else 0)) * ui / steps - setup
        b = (after[0] if len(after) else steps - 1) * ui / steps - hold

    def width(level):
        return max(0, contiguous(x >= level) - 1) * ui / steps

    return dict(
        ac_excess_mV=(x[steps] - ac) * 1e3,
        ac_width_ps=width(ac),
        pulse_ps=width(ref),
        ac_margin_ps=width(ac) - tvac,
        pulse_margin_ps=width(ref) - ipw,
        setup_ps=a,
        hold_ps=b,
        available_ps=min(a, b),
    )


def measure(task):
    kind, f, opt, order, steps, noise = task
    base = dict(
        kind=kind,
        MHz=f,
        ranks=opt.ranks,
        corner=opt.corner,
        drive=opt.drive,
        steps=steps,
        order=order,
        extra_mV=noise * 1000,
        CK1=opt.ck2 if kind == "CA" else "",
        clock_pF=opt.ck_cap if kind == "CA" else "",
        die_pF=opt.m_cca if kind == "CA" else opt.m_cdq,
        ck_die_pF=opt.m_cclk if kind == "CA" else "",
        read_ohm=opt.odt_soc if kind == "read" else "",
    )
    result = []
    if kind == "CA":
        for key in address_pins(opt):
            for a in command(opt, f, key, steps, order, save=True):
                risk = stress(kind, f, opt.vdd, a["z"], a["ui"], steps, noise)
                result.append(
                    dict(**base, key=key, rank=a["rank"], tap=a["tap"], **risk)
                )
    else:
        ref = [
            (strobe(opt, f, i, steps * 2), legs(opt, f, i, steps * 2)) for i in range(4)
        ]
        for key in sorted(paths()):
            if key.startswith("DQS") or not key.startswith(
                "DQ" if kind == "read" else ("DQ", "DM")
            ):
                continue
            a = data_eye(opt, f, key, steps, order, True)
            risk = stress(kind, f, opt.vdd, a["envelope"], a["ui"], steps, noise)
            s, (sl, ac, back) = ref[a["lane"]]
            result.append(
                dict(
                    **base,
                    key=key,
                    rank="",
                    tap="",
                    **risk,
                    dqs_mV=s["amp"] * 1000,
                    slew_V_ns=sl,
                    dqs_ac_ps=ac,
                    ringback_mV=1000 * back,
                )
            )
    return result


def cases(archives, order, steps, noise, quick=False):
    for opt, f in command_sweep():
        if (
            f not in RATES
            or quick
            and (opt.corner != 1 or opt.m_cclk != 1.10 or opt.ck_cap == 0)
        ):
            continue
        yield (
            "CA",
            f,
            replace(opt, ck_parts=ClockParts(archive_dir=archives)),
            order,
            steps,
            noise,
        )
    for opt, f in data_sweep():
        if f not in RATES or quick and opt.corner != 1:
            continue
        if opt.which == "read" and opt.odt_soc == 120 and np.isinf(opt.rd_extra):
            yield "read", f, opt, order, steps, noise
        if opt.which == "write" and opt.drive == 34 and np.isinf(opt.rtt_other):
            for d in (34,) if quick else STRENGTH:
                yield "write", f, replace(opt, drive=d), order, steps, noise


def run(pool, options):
    tasks = cases(
        options.models,
        options.order,
        options.steps,
        0.001 * options.noise,
        options.quick,
    )
    with options.file.open("x", newline="") as out:
        w = None
        for i, group in enumerate(pool.imap(measure, tasks)):
            if w is None:
                w = csv.DictWriter(
                    out,
                    list(group[0])
                    + ["dqs_mV", "slew_V_ns", "dqs_ac_ps", "ringback_mV"],
                    lineterminator="\n",
                )
                w.writeheader()
            for row in group:
                w.writerow(
                    {
                        k: round(float(v), 4) if isinstance(v, float) else v
                        for k, v in row.items()
                    }
                )
            if i % 10 == 0:
                out.flush()
    print(i + 1, "cases")


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("file", type=Path)
    p.add_argument("--order", type=int, default=7)
    p.add_argument("--steps", type=int, default=160)
    p.add_argument(
        "--noise",
        type=float,
        default=20.0,
        help="additional adverse mV beyond a 2 percent VREF allowance",
    )
    p.add_argument("--models", default="")
    p.add_argument("--quick", action="store_true")
    p.add_argument("--jobs", type=int, default=4)
    args = p.parse_args()
    if (
        args.steps < 96
        or args.steps % 2
        or not 3 <= args.order <= 9
        or not 0 <= args.noise <= 200
        or args.jobs < 1
    ):
        p.error("Use even steps >=96, order 3..9, 0..200 mV and at least one process")
    for d in STRENGTH:
        for c in range(3):
            verify_fixtures(group="DQ", corner=c, drive=d)
    with Pool(args.jobs) as pool:
        run(pool, args)
