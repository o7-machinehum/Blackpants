"""Explore sensitivity of the J301 split and the first clocks after idle.

A deterministic stress study, with no probability model of board yield.
The same parameter vectors are used for every population and frequency.
"""

import argparse
from dataclasses import replace
import csv
import math
from itertools import product
from multiprocessing import Pool
from pathlib import Path

import numpy as np
from scipy.stats import qmc
from network import Channel, ClockParts, RLGC, clock_summary, differential, rising

VARIANTS = ((1, "open"), (1, "as_built"), (2, "as_built"))
FREQ = (312, 324, 336, 348, 360)
VDD = (1.380, 1.283, 1.450)


def vector(x, ranks, links, cap, archives, corner=1):
    parts = ClockParts(
        archive_dir=archives,
        inductors=tuple(
            n * (1.0 + 0.02 * v)
            for n, v in zip((6.8, 6.8, 7.5, 7.5), x[16:20], strict=True)
        )
        + tuple(5.6 + 0.1 * v for v in x[21:23]),
        capacitor=4.0 + 0.1 * x[13],
        upstream_pf=2.7 + 0.1 * x[23],
        series_mount_nh=0.20 + 0.1 * x[24],
        upstream_mount_nh=0.10 + 0.06 * x[25],
        coil_mount_nh=0.20 + 0.1 * x[10],
        cap_mount_nh=0.10 + 0.06 * x[14],
        cap_pad_pf=0.055 + 0.020 * x[15],
    )
    return Channel(
        ranks=ranks,
        ck2=links,
        vdd=VDD[corner],
        corner=corner,
        ck_parts=parts,
        ck_cap=cap * (1 + 0.10 * x[0]),
        m_cclk=1.10 + 0.30 * x[1],
        m_t=6.97 * (1.0 + 0.06 * x[2]),
        m_z=1 + 0.08 * x[3],
        ck_r=30 * (1 + 0.05 * x[4]),
        out_z=1 + 0.08 * x[5],
        td_host=1 + 0.05 * x[6],
        td_sock=1 + 0.23 * x[7],
        socket_cap=0.325 + 0.12 * x[8],
        ck_1r_load=75 * (1 + 0.05 * x[9]),
        via_cap=0.14 + 0.04 * x[11],
        loss=RLGC(skin=0.076 + 0.020 * x[12]),
        die_skew_ps=12 * x[20],
    )


def run_clock(task):
    f, case, cap, i, opt, reference, steps = task
    if reference:
        # Counterfactual 0-ohm rework on the current PCB. Keep the empty
        # capacitor pads in the model. Never omit a populated rank.
        opt = replace(
            opt,
            ck_parts=replace(
                opt.ck_parts, inductors=(0,) * 6, capacitor=0.0, upstream_pf=0.0
            ),
        )
    z = clock_summary(opt, f, steps)
    bad = []
    for name, condition in (
        ("level", z["vmin"] < 0.16),
        ("diff", z["diff"] < 0.27),
        ("VIX", z["vix"] > 0.150),
        ("duty", z["dc"] > 0.03),
        ("edges", z["extra_edges"]),
        ("slew", z["slew"] < 1.0),
        ("AC", z["ac_margin"] < 0),
        ("reversal", z["ringback"] > 0.001),
    ):
        if condition:
            bad.append(name)
    return dict(
        MHz=f,
        ranks=opt.ranks,
        CK1=case,
        card_pF=cap,
        sample=i,
        population="0R" if reference else "fit",
        review=" ".join(bad),
        mV=round(float(z["vmin"]) * 1000, 3),
        tap=z["low"],
        diff_mV=round(float(z["diff"]) * 1000, 3),
        slew=round(float(z["slew"]), 4),
        ac_margin_ps=round(float(z["ac_margin"]), 3),
        vix_mV=round(float(z["vix"]) * 1000, 3),
        duty_error_pct=round(float(z["dc"]) * 100, 4),
    )


def stress(sample, archives, steps, reference):
    x = qmc.LatinHypercube(26, seed=2080).random(sample) * 2.0 - 1.0
    for i, v in [(-1, np.zeros(26)), *enumerate(x)]:
        for (r, links), cap in product(VARIANTS, (3.3, 0.0)):
            opt = vector(v, r, links, cap, archives)
            for f in FREQ:
                yield f, links, cap, i, opt, False, steps
                if reference and links != "open":
                    yield f, links, cap, i, opt, True, steps


def idle_metrics(opt, f, steps=160, cycles=20, *, quiet=9, high=False):
    if cycles < 18:
        raise ValueError(
            "Need twelve settling cycles and five full measurement periods"
        )
    # FFT periods include an interval with CK held at its initial logic level.
    # Swap probe labels on a falling start to measure both edge orders identically.
    if not isinstance(quiet, int) or quiet < 4:
        raise ValueError("Need at least four idle periods")
    bits = [0] * (2 * quiet) + [1, 0] * cycles
    v = differential(opt, f, steps, bits=[1 - i for i in bits] if high else bits)
    minimum = np.full(2 * cycles, np.inf)
    shortest = np.inf
    drift = 0.0
    error = 0.0
    valid_half = np.inf
    valid_ix = 0.0
    dt = 5e5 / (f * steps)
    for k, (a, b) in v.items():
        if not k.startswith("ck"):
            continue
        a, b = [
            np.roll(x, (2 - 2 * quiet) * steps) for x in ((b, a) if high else (a, b))
        ]
        start, stop = np.sort(rising(a - b)), np.sort(rising(b - a))
        if len(start) != cycles or len(stop) != cycles:
            raise ArithmeticError(f"Extra or missing edge {k} at {f} MHz")
        # Displacement of each edge compared with its steady-state phase.
        for seq in (start, stop):
            phase = seq - 2 * steps * np.arange(cycles)
            drift = max(drift, float(abs(phase - phase[-1]).max()) * 5e5 / (f * steps))
        times = np.column_stack([start, stop]).ravel()
        # Keep clear of the quiet interval on both sides of the record.
        # Edges 24 to 34 give five full clocks after twelve settling clocks.
        valid = times[24:35]
        valid_half = min(valid_half, float(np.diff(valid).min()) / steps)
        error = max(error, float(np.abs(np.diff(valid[::2]) - 2 * steps).max()) * dt)
        common = (a + b) * 0.5
        valid_ix = max(
            valid_ix,
            float(
                abs(np.interp(valid, np.arange(len(a)), common, period=len(a))).max()
            ),
        )
        shortest = min(shortest, float(np.diff(times).min()) / steps)
        if shortest <= 0:
            raise ArithmeticError(f"Bad clock order {k} at {f} MHz")
        for j, (t, u) in enumerate(zip(times, np.r_[times[1:], times[-1] + steps])):
            indices = np.arange(math.ceil(t), math.ceil(u)) % len(a)
            sign = 1 if j % 2 == 0 else -1
            minimum[j] = min(
                minimum[j], max(sign * a[indices]), max(-sign * b[indices])
            )
    return dict(
        min_peak_mV=round(float(minimum.min()) * 1000, 3),
        late_mV=round(float(minimum[10:].min()) * 1000, 3),
        valid_mV=round(float(minimum[24:34].min()) * 1000, 3),
        valid_width_UI=round(valid_half, 4),
        valid_period_error_ps=round(error, 3),
        valid_vix_mV=round(1000 * valid_ix, 3),
        min_width_UI=round(shortest, 4),
        displacement_ps=round(drift, 3),
    )


def start_record(task):
    f, (r, links), cap, corner, load, archives = task
    opt = Channel(
        ranks=r,
        ck2=links,
        vdd=VDD[corner],
        corner=corner,
        ck_cap=cap,
        m_cclk=load,
        ck_parts=ClockParts(archive_dir=archives),
    )
    return dict(
        MHz=f,
        ranks=r,
        CK1=links,
        card_pF=cap,
        corner=corner,
        load_pF=load,
        **idle_metrics(opt, f),
    )


def start_vector(task):
    f, case, cap, i, opt, _, steps = task
    return dict(
        MHz=f,
        ranks=opt.ranks,
        CK1=case,
        card_pF=cap,
        sample=i,
        **idle_metrics(opt, f, steps),
    )


def export(pool, proc, tasks, path):
    with path.open("w", newline="") as out:
        for i, row in enumerate(pool.imap(proc, tasks, chunksize=8)):
            if i == 0:
                w = csv.DictWriter(out, fieldnames=list(row), lineterminator="\n")
                w.writeheader()
            w.writerow(row)
            if i % 256 == 0:
                out.flush()
    print("Saved", path)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("output", type=Path)
    p.add_argument("--models", type=Path)
    p.add_argument("--samples", type=int, default=192)
    p.add_argument("--steps", type=int, default=256)
    p.add_argument("--jobs", type=int, default=2, choices=range(1, 9))
    p.add_argument("--compare", action="store_true")
    p.add_argument(
        "--startup-samples",
        type=int,
        default=0,
        help="Also test first pulses under the parameter spread at 324 and 336 MHz",
    )
    a = p.parse_args()
    a.output.mkdir(exist_ok=True, parents=True)
    model = str(a.models.resolve()) if a.models else ""
    with Pool(a.jobs) as pool:
        idle = product(
            FREQ, VARIANTS, (3.3, 0.0), range(3), (0.80, 1.10, 1.40), [model]
        )
        export(pool, start_record, idle, a.output / "idle.csv")
        if a.startup_samples:
            trials = (
                t
                for t in stress(a.startup_samples, model, 160, False)
                if t[0] in (324, 336)
            )
            export(pool, start_vector, trials, a.output / "restart.csv")
        export(
            pool,
            run_clock,
            stress(a.samples, model, a.steps, a.compare),
            a.output / "corners.csv",
        )
