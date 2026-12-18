"""Estimate CK recovery with a different initial bypass voltage for each rank.

Uses one periodic waveform per slow integration step. The passive network
is linear in its DC sources. Driver current and capacitor drift are solved
again at each state. Assumes stable VDD and continuous CK with CKE low.
"""

import argparse
import csv
from dataclasses import replace
from itertools import product
from multiprocessing import Pool
from pathlib import Path

import numpy as np
from scipy.integrate import solve_ivp

from corners import export, vector
from driver import angular_grid
from imbalance import cases, unbalance
from network import clock_pair
from precharge import current
import spread

BUILDS = {
    (1, "open", 324),
    (1, "as_built", 324),
    (2, "as_built", 324),
    (2, "as_built", 336),
}
TIMES_US = (0, 1, 5, 10, 20, 30, 40, 50, 60, 80)


class Recovery:
    """Reuse a passive network and its response to each unit bias."""

    def __init__(self, opt, mhz, steps=160):
        if (
            not np.isfinite(mhz)
            or mhz <= 0
            or steps < 32
            or not np.isfinite(opt.vdd)
            or opt.vdd <= 0
        ):
            raise ValueError("Check rail, clock and sampling grid")
        self.ui = 500000 / mhz
        self.steps = steps
        self.opt = opt
        w = angular_grid(self.ui, 2, steps)
        patterns = [
            clock_pair(replace(opt, ck_hold=tuple(v)), w) for v in np.eye(opt.ranks)
        ]
        self.cap_pf = np.array(
            [opt.for_clock(i).ck_bypass_pf for i in range(opt.ranks)]
        )
        self.sources = np.stack([p.current for p in patterns])
        self.offsets = {
            k: np.stack([p.offset[k] for p in patterns]) for k in patterns[0].offset
        }
        self.pair = patterns[0]

    def sample(self, bias):
        """Return minimum signed leg swing in mV and mean bypass currents in A."""
        v = np.asarray(bias)
        if v.shape != (self.opt.ranks,) or not np.isfinite(v).all():
            raise ValueError("Give one finite bias in V per populated rank")
        self.pair.current = v @ self.sources
        self.pair.offset = {k: v @ a for k, a in self.offsets.items()}
        cfg = replace(self.opt, ck_hold=tuple(v))
        waves = self.pair.transient(cfg, (1, 0), self.ui, self.steps, False)
        legs = np.stack([w for k, w in waves.items() if k.startswith("ck")])
        mv = 1000 * min(legs.max(axis=-1).min(), -legs.min(axis=-1).max())
        return mv, current(waves, cfg)

    def run(self, start, times=TIMES_US):
        """Integrate cycle-averaged capacitor currents. Time is in µs."""
        if (
            not len(times)
            or times[0] < 0
            or times[-1] <= 0
            or not np.isfinite(times).all()
            or np.any(np.diff(times) <= 0)
        ):
            raise ValueError("Use increasing, finite sample times in µs")
        if np.any(np.abs(start) > self.opt.vdd / 2):
            raise ValueError("Initial midpoint must be between ground and VDD")

        def slope(_, v):
            return self.sample(v)[1] * 1.0e6 / self.cap_pf

        result = solve_ivp(
            slope,
            (0, times[-1]),
            start,
            t_eval=times,
            method="RK23",
            atol=1.0e-6,
            rtol=2.0e-4,
        )
        if not result.success:
            raise ArithmeticError(result.message)
        samples = [self.sample(v) for v in result.y.T]
        return np.array([s[0] for s in samples]), np.abs([s[1] for s in samples]).max()


def replay(task):
    label, opt, mhz, steps = task
    model = Recovery(opt, mhz, steps)
    trials = [
        model.run(np.array(signs) * opt.vdd / 2)
        for signs in product((-1, 1), repeat=opt.ranks)
    ]
    worst = np.min([r[0] for r in trials], axis=0)
    peak = max(r[1] for r in trials)
    return dict(
        source=label,
        ranks=opt.ranks,
        CK1=opt.ck2,
        MHz=mhz,
        rail_V=opt.vdd,
        sampled_max_abs_mean_mA=round(1000 * peak, 4),
        **{
            f"after_{t}us_mV": round(mv, 5)
            for t, mv in zip(TIMES_US, worst, strict=True)
        },
    )


def tasks(directory, models, steps):
    """Reconstruct the two earlier sweeps from the same directory and models."""

    def rows(name):
        with (directory / (name + ".csv")).open() as stream:
            return list(csv.DictReader(stream))

    origins = dict(cases(directory))
    directions = rows("spread")
    for source in ("settling", "spread_start"):
        for i, row in enumerate(rows(source)):
            r, mode, f = int(row["ranks"]), row["CK1"], int(row["MHz"])
            if (r, mode, f) not in BUILDS:
                continue
            if source == "settling":
                nr, branch, cap, co, x = origins[row["source"]]
                if (nr, branch, co) != (r, mode, int(row["corner"])):
                    raise ValueError("Inconsistent settling source")
                base = vector(x, r, mode, cap, models, co)
                opt = unbalance(base, float(row["delta_pF"]), float(row["delta_ohm"]))
            else:
                sample = int(row["sample"])
                if not 0 <= sample < len(directions):
                    raise ValueError("Missing spread direction")
                orig = directions[sample]
                if any(orig[k] != row[k] for k in ("ranks", "CK1", "MHz", "card_pF")):
                    raise ValueError("Inconsistent spread source")
                x = np.array([float(orig[f"x{j}"]) for j in range(spread.COUNT)])
                opt = spread.channel(x, r, mode, float(row["card_pF"]), models)
            yield f"{source}:{i}", replace(opt, vdd=float(row["rail_V"])), f, steps


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    parser.add_argument("--models", type=Path)
    parser.add_argument("--jobs", "-j", type=int, default=4)
    parser.add_argument("--steps", type=int, default=160)
    args = parser.parse_args()
    models = str(args.models.resolve()) if args.models else ""
    pending = list(tasks(args.directory, models, args.steps))
    if {(opt.ranks, opt.ck2, f) for _, opt, f, _ in pending} != BUILDS:
        raise ValueError("Missing clock configurations")
    with Pool(args.jobs) as pool:
        export(pool, replay, pending, args.directory / "cold_start.csv")


if __name__ == "__main__":
    main()
