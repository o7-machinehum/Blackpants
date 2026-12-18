"""Search clock stress directions, then replay steady and startup waveforms.

No distribution is assumed. Deterministic coordinate search can miss worse
combinations. It does not bound manufacturing variation or prove compliance.
"""

import argparse
from itertools import product
from multiprocessing import Pool
from pathlib import Path

import numpy as np
from corners import export, idle_metrics, run_clock, vector
from network import clock_summary, clock_voltages

BUILDS = (
    (336, 2, "as_built"),
    (324, 1, "as_built"),
    (336, 1, "open"),
    (324, 2, "as_built"),
    (324, 1, "open"),
)
DIMENSIONS = 26


def cost(opt, mhz, axis, steps):
    if axis == "initial":
        # Coarse search only. direction() replays with the longer, finer record.
        return idle_metrics(opt, mhz, steps=58, cycles=18)["min_peak_mV"]
    if axis == "swing":
        p, n = clock_voltages(opt, mhz, steps)
        return 1000 * min(
            min(max(a), -min(a))
            for side in (p, n)
            for k, a in side.items()
            if k.startswith("ck")
        )
    m = clock_summary(opt, mhz, steps)
    return {
        "slew": 100 * m["slew"],
        "differential": 1000 * m["diff"],
        "ac_time": max(-1000, m["ac_margin"]),
        "peak": -1000 * m["vmax"],
        "crossing": -1000 * m["vix"],
        "reversal": -1000 * m["ringback"],
    }[axis]


def direction(task):
    (f, r, links), cap, co, axis, seed, folder = task
    rng = np.random.default_rng(seed)
    x = np.zeros(DIMENSIONS) if not seed else rng.choice([-1.0, 1.0], DIMENSIONS)

    def setup():
        return vector(x, r, links, cap, folder, co)

    score = cost(setup(), f, axis, 144)
    for step in range(4):
        progress = False
        for j in rng.permutation(DIMENSIONS):
            best = x[j]
            for q in (-1.0, 1.0, 0.0) if step % 2 == 0 else (-0.5, 0.5):
                if q == best:
                    continue
                x[j] = q
                v = cost(setup(), f, axis, 144)
                if v < score - 0.0001:
                    best = q
                    score = v
                    progress = True
            x[j] = best
        if not progress:
            break
    opt = setup()
    t = run_clock((f, links, cap, seed, opt, False, 512))
    m = clock_summary(opt, f, 512)
    return dict(
        **t,
        corner=co,
        seek=axis,
        peak_mV=round(m["vmax"] * 1000, 3),
        reversal_mV=round(m["ringback"] * 1000, 4),
        **idle_metrics(opt, f, steps=224),
        **{f"x{i}": v for i, v in enumerate(x)},
    )


def trials(seeds, model):
    for seed in seeds:
        for setup, cap in product(BUILDS, (3.3, 0.0)):
            for co, axes in [
                (
                    1,
                    (
                        "swing",
                        "slew",
                        "differential",
                        "ac_time",
                        "crossing",
                        "reversal",
                    ),
                ),
                (2, ("peak", "crossing", "reversal", "slew")),
            ]:
                for axis in axes:
                    yield setup, cap, co, axis, seed, model


def startup_trials(model):
    """Explore startup, then retest the fitted 1R stick at the target 2R rate."""
    for seed, setup, cap in product(
        (0, 159, 801),
        ((336, 2, "as_built"), (324, 1, "as_built"), (324, 2, "as_built")),
        (3.3, 0.0),
    ):
        yield setup, cap, 1, "initial", seed, model
    for task in trials((0, 159, 801), model):
        setup, _, corner, axis, _, _ = task
        if (
            setup == (336, 2, "as_built")
            and corner == 1
            and axis in ("swing", "slew", "ac_time")
        ):
            yield task
    for seed, cap, axis in product(
        (0, 18, 3545), (3.3, 0.0), ("swing", "slew", "ac_time", "differential")
    ):
        yield (336, 1, "as_built"), cap, 1, axis, seed, model


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("output", type=Path)
    p.add_argument("--models", type=Path)
    p.add_argument("--seeds", nargs="+", type=int, default=[0, 18, 3545])
    p.add_argument("--jobs", type=int, choices=range(1, 9), default=2)
    p.add_argument(
        "--startup",
        action="store_true",
        help="Also run the 60 startup and cross-check trials with fixed seeds.",
    )
    a = p.parse_args()
    a.output.mkdir(exist_ok=True, parents=True)
    model = str(a.models.resolve()) if a.models else ""
    with Pool(a.jobs) as pool:
        export(pool, direction, trials(a.seeds, model), a.output / "directions.csv")
        if a.startup:
            export(pool, direction, startup_trials(model), a.output / "startup.csv")


if __name__ == "__main__":
    main()
