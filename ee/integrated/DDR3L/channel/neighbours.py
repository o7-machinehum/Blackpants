"""D3-02 crosstalk estimates for selected groups of three signals.

Supply the current X2 output directory and an analysis directory with
enable_search.csv from enable.py. The input captures are model results,
not measurements. The output is a sensitivity test of straight runs only.
"""

import argparse
import csv
import math
from itertools import product
from multiprocessing import Pool
from pathlib import Path

import numpy as np

import coupled
import enable
import network as net
from parallel import bundle, routes, GROUPS
import reserve
from simulate import data_sweep


def patterns(n):
    block = np.repeat([1, 0], n)
    toggle = np.resize([1, 0], n * 2)
    n0 = np.roll(block, -1)
    for kind, v in [
        ("block", block),
        ("every", toggle),
        ("early", n0),
        ("late", np.roll(block, 1)),
    ]:
        for p, q in product((1, 0), repeat=2):
            yield (
                f"{kind}-{p}{q}",
                np.stack([block, v if p else 1 - v, v if q else 1 - v], axis=1),
            )


def evaluate(param, *, vtt_max=enable.VTT_MAX):
    """Apply the adverse VTT offset, in volts, for the complete CKE pattern."""
    if not math.isfinite(vtt_max) or vtt_max < 0:
        raise ValueError("Expected a finite, nonnegative VTT error in volts")
    group, rank, mhz, sign, n, steps, x, trial, models, step = param
    method = "open" if rank == 1 else "as_built"
    opt = (
        enable.search_option(x, models, rank)
        if trial == "directed"
        else enable.option(np.zeros(33), rank, method, 3.3, models, int(trial))
    )
    period = 1e6 / mhz
    w = net.angular_grid(period, 2 * n, steps)
    t = coupled.Multi(opt, group, "CA", w, step=step)
    ck = net.rising_delays(opt, mhz)
    tt = -sign * vtt_max
    independent = net.enable_wave(opt, np.repeat([1, 0], n), period, steps, tt)

    def measure(q):
        vals = []
        for (rk, j), arrival in ck.items():
            k = f"CKE{rk}.{j}"
            first = arrival + period * (0.5 + (0 if sign == 1 else n))
            y = sign * q[k] - (0.0035 + 0.01 * opt.vdd)
            row = enable.interval(y, first, period / steps, period, n)
            vals.append(
                (row["margin_mv"], row["first_dc_mv"], rk, j, row["first_sample_mv"])
            )
        return min(vals), min(r[1] for r in vals)

    direct, ring = measure(independent)
    for pattern, bits in patterns(n):
        for skew in [0, 120, -120]:
            waves = t.drive(bits, period, steps, (0.0, skew, skew), tt)["CKE"]
            point, level = measure(waves)
            yield dict(
                ranks=rank,
                MHz=mhz,
                sign=sign,
                trial=trial,
                cycles=n,
                steps=steps,
                pattern=pattern,
                skew_ps=skew,
                independent_mv=direct[0],
                margin_mv=point[0],
                ring_mv=level,
                worst_tap_sample_mv=point[-1],
                rank=point[2],
                tap=point[3],
                delta_mv=point[0] - direct[0],
                max_change_mv=1e3
                * max(np.max(np.abs(waves[k] - v)) for k, v in independent.items()),
            )


def job(params):
    return list(evaluate(params))


def enable_tasks(group, d, models, n=16, steps=256, step=0.003):
    with (d / "enable_search.csv").open(newline="") as f:
        data = list(csv.DictReader(f))
    if len(data) != 18:
        raise ValueError("Expected all 18 directed CKE cases")
    for row in data:
        if int(row["cycles"]) != n:
            continue
        r, f, s = (int(row[k]) for k in ["ranks", "mhz", "sign"])
        x = np.array(list(map(float, row["vector"].split())))
        yield group, r, f, s, n, steps, x, "directed", models, step
    for r, f in [(1, 324), (2, 336)]:
        for s, c in product((-1, 1), range(3)):
            yield group, r, f, s, n, steps, None, c, models, step


def stim(order=5):
    a = net.prbs(order)
    for p, q in product(range(2), repeat=2):
        yield f"sync{p}{q}", np.stack([a, a if p else 1 - a, a if q else 1 - a], axis=1)
    for j in [1, 2, 3, 6]:
        yield f"shift{j}", np.stack([a, np.roll(a, j), np.roll(a, -j)], axis=1)


def datarun(par):
    g, opt, mhz, steps, order, step = par
    signal = g.nets[0]
    kind = opt.which
    ui = 5e5 / mhz
    primary = net.prbs(order)
    n = len(primary)
    w = net.angular_grid(ui, n, steps)
    t = coupled.Multi(opt, g, kind, w, step=step)
    st = net.strobe(opt, mhz, net.lane_index(signal))
    phase = st["phase"]
    fall = st["fall_err"]
    base = net.data_voltages(opt, signal, ui, steps, primary)["rx"]

    def sample(q):
        x = np.minimum(
            *[net.frame(q, primary, steps, t, ui) for t in (phase, phase + fall)]
        )
        return reserve.stress(kind, mhz, opt.vdd, x, ui, steps, 0.020)

    ref = sample(base)
    for name, bits in stim(order):
        for delay in (0.0, 0.25 * ui, -0.25 * ui, 0.50 * ui):
            skew = [0.0, delay, -delay]
            actual = t.drive(bits, ui, steps, skew)[signal]["rx"]
            result = sample(actual)
            diff = actual - base
            yield dict(
                key=signal,
                other_1=g.nets[1],
                other_2=g.nets[2],
                ranks=opt.ranks,
                kind=kind,
                MHz=mhz,
                corner=opt.corner,
                order=order,
                steps=steps,
                pattern=name,
                offset_ps=delay,
                peak_error_mV=1000 * np.max(abs(diff)),
                sample_error_mV=1000
                * max(
                    np.max(abs(diff[(round(steps * (a / ui + 0.5)) % steps) :: steps]))
                    for a in (phase, phase + fall)
                ),
                before_ps=ref["available_ps"],
                erosion_ps=ref["available_ps"] - result["available_ps"],
                **result,
            )


def task(a):
    return list(datarun(a))


def options():
    for opt, mhz in data_sweep():
        if (opt.ranks, mhz) not in [(1, 324), (2, 336)]:
            continue
        if opt.which == "write" and (
            opt.drive != 34 or opt.rtt_selected != 60 or not math.isinf(opt.rtt_other)
        ):
            continue
        if opt.which == "read" and (opt.odt_soc != 120 or not math.isinf(opt.rd_extra)):
            continue
        yield opt, mhz


def data_tasks(bundles, opts):
    for g in bundles:
        for opt, mhz in options():
            if opt.which == "read" and any(k.startswith("DM") for k in g.nets):
                continue
            yield g, opt, mhz, opts.steps, opts.order, opts.mesh


def save(file, chunks):
    writer = None
    count = 0
    with file.open("w", newline="") as f:
        for rows in chunks:
            if not rows:
                continue
            if writer is None:
                writer = csv.DictWriter(
                    f, fieldnames=list(rows[0]), lineterminator="\n"
                )
                writer.writeheader()
            writer.writerows(rows)
            count += len(rows)
    if not count:
        raise ValueError(f"No cases written to {file}")
    print(file, count, flush=True)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("plots", type=Path)
    p.add_argument("results", type=Path)
    p.add_argument("--models", type=Path)
    p.add_argument("--steps", type=int, default=192)
    p.add_argument("--enable-steps", type=int, default=512)
    p.add_argument("--order", type=int, choices=(5, 6, 7), default=5)
    p.add_argument("--mesh", type=float, default=0.003, help="minimum grid scale, mm")
    p.add_argument("--jobs", type=int, choices=range(1, 9), default=4)
    p.add_argument("--skip-enable", action="store_true")
    opts = p.parse_args()
    if (
        min(opts.steps, opts.enable_steps) < 96
        or opts.steps % 2
        or not 0.0005 <= opts.mesh <= 0.008
    ):
        p.error(
            "Use >= 96 samples, an even number of data steps and a mesh from 0.0005..0.008 mm"
        )
    table = Path(__file__).resolve().parent.parent / "routes.csv"
    lines = list(routes(opts.plots, table))
    bundles = [bundle(lines, keys) for keys in GROUPS]
    root = opts.results
    root.mkdir(parents=True, exist_ok=True)
    inputs = []
    for g in bundles:
        if not g.parallel():
            raise ValueError(f"Review parallel runs for {g.nets}")
        for (a, b, gap), mm in g.parallel().items():
            inputs.append(
                dict(
                    primary=g.nets[0],
                    layer=g.layer,
                    line_1=a,
                    line_2=b,
                    width_mm=g.width,
                    edge_gap_mm=gap,
                    overlap_mm=round(mm, 6),
                )
            )
    save(root / "adjacent.csv", [inputs])
    models = str(opts.models.resolve()) if opts.models else ""
    with Pool(opts.jobs) as pool:
        if not opts.skip_enable:
            tasks = enable_tasks(
                bundles[0], root, models, steps=opts.enable_steps, step=opts.mesh
            )
            save(root / "enable_coupled.csv", pool.imap(job, tasks))
        save(root / "data_coupled.csv", pool.imap(task, data_tasks(bundles[1:], opts)))


if __name__ == "__main__":
    main()
