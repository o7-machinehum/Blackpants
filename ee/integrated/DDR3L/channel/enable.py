"""Clock-enable sensitivity at the DRAM devices.

Drive CKE for at least three clocks at a time. Score the first edge and
the whole stable state, allowing the two command paths to see different
clock delays. Model estimates only. The exact module requires measurement.
"""

import argparse
import csv
from dataclasses import replace
from itertools import product
import math
from multiprocessing import Pool
from pathlib import Path

import numpy as np
from scipy.stats import qmc
from scipy.optimize import differential_evolution

from network import enable_wave, rising_delays
from corners import vector

# Table 60, 62 and 64, 800 bin, AC135/DC90. Charge the largest
# nonnegative table entries independent of slew. Add a 65 ps timing
# allocation on each side separately. Slow and fast edges outside the
# derating table still require the memory manufacturer's characterization.
SETUP = 365 + 108
HOLD = 285 + 95
JITTER = 65
AC = 0.135
DC = 0.090
T_VAC = 213
VTT_MAX = 0.0316


def interval(v, first, tick, period, cycles, jitter=JITTER):
    """Return spare volts at the best valid AC crossing and the first ringback.

    v has polarity and receiver-reference offsets applied. The waveform
    wraps periodically. Include a full tVAC above AC, then stay above
    DC through hold on the last active sample. Separately report any
    earlier AC crossing followed by ringback below DC.
    """
    if cycles < 3 or not math.isclose(tick * len(v), period * 2 * cycles):
        raise ValueError("Expected equal CKE high and low epochs of at least 3 CK")
    i0 = math.ceil((first - period + HOLD + jitter) / tick)
    last = math.floor((first - SETUP - jitter) / tick)
    n = last - i0 + 1
    if n <= 0:
        raise ValueError("No space for the CKE transition")
    end = math.ceil((first + (cycles - 1) * period + HOLD + jitter) / tick)
    vals = v[np.arange(i0, end + 1) % len(v)]
    steady = np.minimum.accumulate(vals[::-1])[::-1]
    length = math.ceil(T_VAC / tick) + 1
    ac = np.lib.stride_tricks.sliding_window_view(vals, length)[:n].min(1)
    spare = np.minimum(ac - AC, steady[:n] - DC)
    k = spare.argmax()
    crossing = np.flatnonzero(vals[:n] >= AC)
    # A missing crossing is a failure. Retain the signed deficit.
    ring = spare[k]
    slew = None
    if len(crossing):
        j = crossing[0]
        ring = steady[j] - DC
        zero = np.flatnonzero(vals[:j] <= 0)
        if len(zero):
            a = zero[-1]
            start = a + vals[a] / (vals[a] - vals[a + 1])
            finish = j - (vals[j] - AC) / (vals[j] - vals[j - 1])
            slew = 1000 * AC / ((finish - start) * tick)
    return dict(
        margin_mv=1000 * spare[k],
        first_dc_mv=1000 * ring,
        ac_mv=1000 * ac[k],
        held_mv=1000 * steady[k],
        first_sample_mv=1000 * v[round(first / tick) % len(v)],
        valid_ps=first - (i0 + k) * tick,
        nominal_slew=slew,
    )


def case(opt, mhz, sign, cycles, steps):
    if (
        sign not in (1, -1)
        or mhz not in (324, 336)
        or cycles < 3
        or steps < 96
        or opt.drive != 34
    ):
        raise ValueError("Check CKE stimulus or the speed-specific budget")
    vtt = -sign * VTT_MAX
    period = 1e6 / mhz
    wave = enable_wave(opt, [1] * cycles + [0] * cycles, period, steps, vtt)
    clocks = rising_delays(opt, mhz)
    out = []
    for (rank, i), arrival in clocks.items():
        name = f"CKE{rank}.{i}"
        first = arrival + period * (0.5 + (0 if sign == 1 else cycles))
        # Use 3.5 mV for carrier DC errors, plus 1% VDD AC disturbance.
        y = sign * wave[name] - (0.0035 + 0.01 * opt.vdd)
        row = interval(y, first, period / steps, period, cycles)
        out.append(dict(rank=rank, tap=i, **row))
    if len(out) != len(wave):
        raise ValueError("Clock taps and CKE receivers differ")
    return out


def option(x, ranks, mode, cap, models, corner):
    o = vector(x, ranks, mode, cap, models, corner)
    return replace(
        o,
        ca_r=34.2 if corner == 1 else 37.8 if corner == 2 else 36,
        m_cca=0.975 + 0.225 * x[26],
        link_l=0.405 + 0.15 * x[27],
        cke_res=0.05 + 0.03 * x[28],
        cke_pf=3.9 + 0.1 * x[29],
        cke_mount_nh=0.36 + 0.12 * x[30],
        cke_pad_pf=0.075 + 0.025 * x[31],
        cke_pull=4700 * (1 + 0.01 * x[32]),
    )


def record(task):
    trial, mhz, cycles, sign, steps, o = task
    rows = case(o, mhz, sign, cycles, steps)
    worst = min(rows, key=lambda z: z["margin_mv"])
    sr = [z["nominal_slew"] for z in rows if z["nominal_slew"] is not None]
    return dict(
        trial=trial,
        ranks=o.ranks,
        ck1=o.ck2,
        mhz=mhz,
        vdd=o.vdd,
        corner=o.corner,
        cycles=cycles,
        sign=sign,
        steps=steps,
        min_dc_after_first_ac_mv=min(x["first_dc_mv"] for x in rows),
        min_slew=min(sr, default=None),
        max_slew=max(sr, default=None),
        missing_slews=len(rows) - len(sr),
        **worst,
    )


def scenarios(samples, models, steps):
    variants = (
        (1, "open", 324),
        (1, "as_built", 324),
        (2, "as_built", 324),
        (2, "as_built", 336),
    )
    for rank, links, f in variants:
        for corner, ck, n, sign in product(range(3), (0.0, 3.3), (3, 16), (-1, 1)):
            o = option(np.zeros(33), rank, links, ck, models, corner)
            yield f"base-ck{ck}", f, n, sign, steps, o
    if not samples:
        return
    for i, x in enumerate(qmc.LatinHypercube(33, seed=9142).random(samples) * 2 - 1):
        for r, mode, f in variants:
            o = option(x, r, mode, 3.3 if i % 2 else 0, models, (1, 1, 1, 2, 0)[i % 5])
            for sign in (1, -1):
                yield i, f, (3, 4, 8, 12)[(i // 2) % 4], sign, steps, o


def search_option(x, models, rank):
    a = np.zeros(33)
    a[[2, 3, 5, 6, 7, 8, 11, 12, 26, 27, 28, 29, 30, 31, 32]] = x
    return option(a, rank, "as_built" if rank == 2 else "open", 3.3, models, 1)


def seek(params):
    """Look for low margins at the slow driver corner with fixed clock parasitics.

    This is a heuristic search, independent of the stratified scenarios.
    Refine both 3 and 16 clock epochs with a denser time grid.
    """
    models, rank, mhz, sign, steps, iterations = params

    def objective(x):
        opt = search_option(x, models, rank)
        q = case(opt, mhz, sign, 8, steps)
        return min(min(a["margin_mv"], a["first_dc_mv"]) for a in q)

    result = differential_evolution(
        objective,
        [(-1, 1)] * 15,
        popsize=5,
        maxiter=iterations,
        seed=800 + rank * 19 + mhz + sign,
        updating="deferred",
        polish=False,
    )
    solution = search_option(result.x, models, rank)
    for n in (3, 8, 16):
        task = ("search", mhz, n, sign, 2 * steps, solution)
        yield record(task) | {
            "evaluations": result.nfev,
            "coarse_mv": result.fun,
            "vector": " ".join(format(q, ".12g") for q in result.x),
        }


def seek_task(params):
    return list(seek(params))


def write_rows(file, rows):
    writer = None
    with file.open("w", newline="") as f:
        for row in rows:
            if writer is None:
                writer = csv.DictWriter(f, fieldnames=list(row))
                writer.writeheader()
            writer.writerow(row)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    parser.add_argument("--models", type=Path)
    parser.add_argument("--samples", type=int, default=256)
    parser.add_argument("--steps", type=int, default=320)
    parser.add_argument(
        "--iterations", type=int, default=0, help="Set >0 for a directed search"
    )
    parser.add_argument("--jobs", type=int, choices=range(1, 9), default=4)
    p = parser.parse_args()
    if min(p.samples, p.iterations) < 0 or p.steps < 96:
        parser.error("Expected nonnegative counts and at least 96 samples per clock")
    p.output.mkdir(exist_ok=True, parents=True)
    folder = str(p.models.resolve()) if p.models else ""
    with Pool(p.jobs) as pool:
        tasks = scenarios(p.samples, folder, p.steps)
        write_rows(p.output / "enable.csv", pool.imap(record, tasks, chunksize=3))
        if p.iterations:
            args = [
                (folder, rank, f, pol, p.steps, p.iterations)
                for rank, f in [(1, 324), (2, 324), (2, 336)]
                for pol in (1, -1)
            ]
            write_rows(
                p.output / "enable_search.csv",
                (q for rows in pool.imap(seek_task, args) for q in rows),
            )


if __name__ == "__main__":
    main()
