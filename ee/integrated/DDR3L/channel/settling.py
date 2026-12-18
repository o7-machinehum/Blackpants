"""Check CK restart after an extended stop, including card bypass charge.

Two time scales are relevant. The first few clocks see almost fixed
capacitor voltages. The mean current in a toggling pair slowly moves
each midpoint to its periodic steady value. Use local linearization of
the cycle-averaged current for that drift and compare it with a large
initial step. This is a sensitivity calculation, not a release criterion.
"""

import argparse
from collections import defaultdict
import csv
from dataclasses import replace
from multiprocessing import Pool
from pathlib import Path
import numpy as np
from scipy.linalg import expm
from corners import export, idle_metrics, vector
from imbalance import BUILDS, cases, unbalance
from network import differential
from precharge import at_rest, steady, rates


def slope(opt, f, steps=144, dv=0.010):
    """Return equilibrium bias, small-signal decay matrix per us and slowest time in us."""
    end = steady(opt, f, steps)

    def drift(v):
        cfg = replace(opt, ck_hold=tuple(v))
        waves = differential(cfg, f, steps)
        return rates(waves, cfg)

    matrix = np.array(
        [(drift(end + v) - drift(end - v)) / (2 * dv) for v in np.eye(opt.ranks) * dv]
    ).T
    rate = -max(np.linalg.eigvals(matrix).real)
    if rate <= 0:
        raise ArithmeticError("Unstable midpoint")
    return end, matrix, 1 / rate


def swing(opt, f, v, steps):
    cfg = replace(opt, ck_hold=tuple(v))
    waves = differential(cfg, f, steps)
    mv = min(
        1000 * min(x.max(), -x.min())
        for k, w in waves.items()
        if k.startswith("ck")
        for x in w
    )
    return mv, rates(waves, cfg)


def slow(opt, f, steps):
    """Start at the DC potential for each clock polarity. Also try zero bias."""
    end, matrix, tau = slope(opt, f, steps)
    stopped = [at_rest(opt, f, h, steps) for h in (False, True)]
    err = 0.0
    swings = defaultdict(list)
    for v in [*stopped, np.zeros(opt.ranks)]:
        for t in (0, 5, 20, 50, 100):
            bias = end + expm(matrix * t) @ (v - end)
            mv, drift = swing(opt, f, bias, steps)
            swings[t].append(mv)
            err = max(err, np.linalg.norm(drift - matrix @ (bias - end), np.inf))
    # Differential() uses periodic FFT waveforms. Fixing the DC bypass
    # potential to its idle value avoids using the periodic mixed-state bias.
    fast = [
        idle_metrics(replace(opt, ck_hold=tuple(v)), f, steps, high=bool(h))
        for h, v in enumerate(stopped)
    ]
    return dict(
        tau_us=round(tau, 5),
        max_drift_error_mV_per_us=round(1000 * err, 5),
        shift_mV=round(1000 * max(np.max(abs(v - end)) for v in stopped), 4),
        early_mV=min(q["min_peak_mV"] for q in fast),
        twelve_mV=min(q["valid_mV"] for q in fast),
        **{f"after_{t}us_mV": round(min(v), 4) for t, v in swings.items()},
    )


def replay(task):
    row, data, model, steps = task
    r, o, cap, co, x = data
    dc = float(row["delta_pF"])
    dr = float(row["delta_ohm"])
    v = float(row["rail_V"])
    mhz = int(row["MHz"])
    opt = replace(unbalance(vector(x, r, o, cap, model, co), dc, dr), vdd=v)
    return dict(
        ranks=r,
        CK1=o,
        MHz=mhz,
        source=row["source"],
        corner=co,
        delta_pF=dc,
        delta_ohm=dr,
        rail_V=v,
        **slow(opt, mhz, steps),
    )


def selected(directory, n):
    groups = defaultdict(list)
    with (directory / "imbalance.csv").open() as f:
        for row in csv.DictReader(f):
            cfg = (int(row["ranks"]), row["CK1"], int(row["MHz"]))
            if cfg in BUILDS:
                groups[cfg, float(row["rail_V"])].append(row)
    for (_, rail), rows in groups.items():
        seen = set()
        for key in ("valid_mV", "min_peak_mV", "mV", "slew"):
            for row in sorted(rows, key=lambda r: float(r[key]))[
                : n if rail in (1.283, 1.355) else 1
            ]:
                k = (row["source"], row["delta_pF"], row["delta_ohm"])
                if k in seen:
                    continue
                seen.add(k)
                yield row


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("output", type=Path)
    p.add_argument("--models", type=Path)
    p.add_argument("--steps", type=int, default=144)
    p.add_argument("--per-metric", type=int, default=12)
    p.add_argument("--jobs", type=int, choices=range(1, 9), default=2)
    a = p.parse_args()
    if a.steps < 80 or a.per_metric < 1:
        p.error("Use at least 80 steps per half cycle and one case per metric")
    refs = dict(cases(a.output))
    models = str(a.models.resolve()) if a.models else ""
    tasks = [
        (r, refs[r["source"]], models, a.steps)
        for r in selected(a.output, a.per_metric)
    ]
    if not tasks:
        p.error("Missing stress cases")
    with Pool(a.jobs) as pool:
        export(pool, replay, tasks, a.output / "settling.csv")


if __name__ == "__main__":
    main()
