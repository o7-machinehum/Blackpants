"""Search clock variations independently on each rank and replay the candidates.

Direction searches are deterministic. They cannot exclude a weaker corner,
trace geometry or module revision. Use the same component archives as corners.py.
"""

import argparse
import csv
from dataclasses import replace
from itertools import product
from multiprocessing import Pool
from pathlib import Path

import numpy as np

from corners import export, run_clock, vector
from extremes import cost
from imbalance import BUILDS
from network import ClockLoad
from settling import slow

COUNT = 39
AXES = ("swing", "slew", "ac_time", "differential")


def channel(x, r, mode, cap, folder, corner=1):
    if len(x) != COUNT or not np.isfinite(x).all() or np.max(np.abs(x)) > 1:
        raise ValueError("Expected a bounded direction for every variable")
    base = vector(x[:26], r, mode, cap, folder, corner)

    # Individual inputs remain in 0.80 to 1.40 pF, with at most 0.15 pF
    # difference between CK and CK#. Both resistors stay in 28.5 to 31.5 ohms.
    def pair(c, y):
        delta = 0.15 * y
        return 1.10 + (0.30 - 0.5 * abs(delta)) * c, delta

    def rt(y1, y2):
        return 30 + 0.75 * (y1 + y2), 1.5 * (y1 - y2)

    def bypass(p):
        return 85000 + 35000 * x[p], 0.85 + 0.65 * x[p + 1], 0.085 + 0.065 * x[p + 2]

    v, w = pair(x[1], x[26])
    z, q = rt(x[4], x[27])
    second = (
        ClockLoad(
            *pair(x[28], x[29]), *rt(x[30], x[31]), cap * (1 + 0.1 * x[32]), *bypass(36)
        )
        if r == 2
        else None
    )
    pf, nh, ohm = bypass(33)
    return replace(
        base,
        m_cclk=v,
        ck_delta_pf=w,
        ck_r=z,
        ck_delta_r=q,
        ck_second=second,
        ck_bypass_pf=pf,
        ck_bypass_nh=nh,
        ck_bypass_ohm=ohm,
    )


def seek(task):
    (r, l, f), c, axis, seed, folder = task
    rng = np.random.default_rng(seed)
    x = rng.choice((-1.0, 1.0), COUNT) if seed else np.zeros(COUNT)
    indices = list(range(COUNT))
    if r == 1:
        indices = [j for j in indices if j < 28 or 33 <= j < 36]
        x[28:33] = x[36:] = 0.0
    elif not c:
        indices.remove(32)

    def ev():
        return channel(x, r, l, c, folder)

    def score():
        return cost(ev(), f, axis, 128)

    best = score()
    for i in range(5):
        improve = False
        for j in rng.permutation(indices):
            z = x[j]
            for y in (-1, 0, 1) if i % 2 == 0 else (-0.5, 0.5):
                if y == z:
                    continue
                x[j] = y
                m = score()
                if m < best - 1e-5:
                    z = y
                    best = m
                    improve = True
            x[j] = z
        if not improve and i >= 2:
            break
    v = ev()
    q = run_clock((f, l, c, seed, v, False, 512))
    return dict(**q, axis=axis, **{f"x{i}": p for i, p in enumerate(x)})


def replay(task):
    ix, row, folder, vdd, steps = task
    x = np.array([float(row[f"x{j}"]) for j in range(COUNT)])
    f, r, l, c = int(row["MHz"]), int(row["ranks"]), row["CK1"], float(row["card_pF"])
    opt = replace(channel(x, r, l, c, folder), vdd=vdd)
    q = run_clock((f, l, c, ix, opt, False, 512))
    return dict(**q, rail_V=vdd, axis=row["axis"], **slow(opt, f, steps))


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("output", type=Path)
    p.add_argument("--models", type=Path)
    p.add_argument("-j", type=int, default=4)
    p.add_argument("--seeds", nargs="+", type=int, default=[0, 18, 3545])
    p.add_argument("--steps", type=int, default=144)
    p.add_argument(
        "--replay", action="store_true", help="Replay the existing directions only"
    )
    a = p.parse_args()
    a.output.mkdir(exist_ok=True, parents=True)
    f = a.output / "spread.csv"
    model = str(a.models.resolve()) if a.models else ""
    with Pool(a.j) as pool:
        if not a.replay:
            tasks = product(BUILDS, (0.0, 3.3), AXES, a.seeds, [model])
            export(pool, seek, tasks, f)
        with f.open() as fh:
            rows = list(csv.DictReader(fh))
        if not rows:
            raise ValueError("No spread results")
        tasks = (
            (i, row, model, v, a.steps)
            for i, row in enumerate(rows)
            for v in (1.283, 1.335, 1.380)
        )
        export(pool, replay, tasks, a.output / "spread_start.csv")


if __name__ == "__main__":
    main()
