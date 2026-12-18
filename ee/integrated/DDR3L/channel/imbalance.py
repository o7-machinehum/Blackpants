"""Replay directed CK stresses with mismatched loads and terminations.

Keep the source vector ID to allow inspection of every result. Also replay
a subset of slow-corner cases at an intermediate rail to distinguish
sensitivity to voltage from sensitivity to component imbalance.
"""

import argparse
import csv
from dataclasses import replace
from itertools import product
from multiprocessing import Pool
from pathlib import Path

from corners import export, idle_metrics, run_clock, vector
from extremes import DIMENSIONS

BUILDS = (
    (2, "as_built", 336),
    (1, "as_built", 324),
    (1, "open", 324),
    (2, "as_built", 324),
    (2, "as_built", 348),
    (1, "as_built", 312),
)
IMBALANCES = tuple(product((0.0, -0.15, 0.15), (0.0, -3.0, 3.0)))


def cases(directory):
    """Keep all distinct vectors for each rank and stuffing option."""
    seen = set()
    for name in ("directions", "startup"):
        with (directory / f"{name}.csv").open() as f:
            for i, row in enumerate(csv.DictReader(f)):
                vals = (
                    int(row["ranks"]),
                    row["CK1"],
                    float(row["card_pF"]),
                    int(row["corner"]),
                    tuple(float(row[f"x{j}"]) for j in range(DIMENSIONS)),
                )
                if vals in seen:
                    continue
                seen.add(vals)
                yield f"{name}:{i}", vals


def unbalance(opt, dc, dr):
    """Bound both legs to 0.8–1.4 pF and both resistors to 30 ohm ±5%."""
    lo, hi = 0.8 + abs(dc) / 2, 1.4 - abs(dc) / 2
    if lo > hi or abs(dc) > 0.15 or abs(dr) > 3.0:
        raise ValueError("Outside the screening range")
    return replace(
        opt,
        m_cclk=min(hi, max(lo, opt.m_cclk)),
        ck_delta_pf=dc,
        ck_r=30.0 if dr else opt.ck_r,
        ck_delta_r=dr,
    )


def replay(task):
    tag, (r, links, cap, corner, x), mhz, dc, dr, rail, archives, steps = task
    opt = unbalance(vector(x, r, links, cap, archives, corner), dc, dr)
    if rail is not None:
        opt = replace(opt, vdd=rail)
    return dict(
        source=tag,
        delta_pF=dc,
        delta_ohm=dr,
        corner=corner,
        rail_V=opt.vdd,
        **run_clock((mhz, links, cap, 0, opt, False, steps * 2)),
        **idle_metrics(opt, mhz, steps=steps),
    )


def tasks(directory, archives, steps):
    data = list(cases(directory))
    for r, links, mhz in BUILDS:
        for tag, vals in data:
            if vals[:2] != (r, links):
                continue
            for dc, dr in IMBALANCES:
                yield tag, vals, mhz, dc, dr, None, archives, steps
                if vals[3] == 1 and (r, links, mhz) in BUILDS[:3]:
                    yield tag, vals, mhz, dc, dr, 1.355, archives, steps


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("output", type=Path)
    p.add_argument("--models", type=Path)
    p.add_argument("--steps", type=int, default=160, choices=range(64, 513))
    p.add_argument("--jobs", type=int, default=2, choices=range(1, 9))
    a = p.parse_args()
    archives = str(a.models.resolve()) if a.models else ""
    with Pool(a.jobs) as pool:
        export(
            pool, replay, tasks(a.output, archives, a.steps), a.output / "imbalance.csv"
        )


if __name__ == "__main__":
    main()
