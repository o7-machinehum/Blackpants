"""Replay coupled CKE transitions with adverse termination-voltage offsets.

Hold each peak from capture/vtt_steps.csv for the whole pattern. Add the
carrier and contact DC allowance to the 600 mA reversal and each optional
wide sweep. The rail and signal simulations do not share the timing or
direction of the actual module current. Requires enable_search.csv.
"""

import argparse
import csv
import math
from dataclasses import replace
from itertools import product
from multiprocessing import Pool
from pathlib import Path

from scipy.optimize import brentq

import enable
from driver import driver
from neighbours import GROUPS, bundle, enable_tasks, evaluate, routes
from network import Channel, address_pins

# Round up the mV equivalent of capture/termination.py RAIL_ERROR.
RAIL_MV = 6.79


def plateau(opt, high, offset):
    """Amperes from VTT for static all-high or all-low CA pins.

    Ignore series path resistance. CKE has one driver and R309, with
    a separate termination for each attached rank. The clock resistors
    terminate to their own AC bypass. This excludes switching currents.
    """
    keys = address_pins(opt)
    keys.remove("CKE")
    dev = driver("CA", opt.drive, opt.corner)
    ratio = opt.vdd / dev.volts
    vtt = 0.5 * opt.vdd + offset

    def current(resistance, pull=math.inf):
        def balance(v):
            low, up, clamp = dev.iv(v / ratio)
            sink = (opt.scale * (up if high else low) + clamp) * ratio
            return sink + v / pull + (v - vtt) / resistance

        v = brentq(balance, 0.0, opt.vdd)
        return (vtt - v) / resistance

    return len(keys) * current(opt.ca_r) + current(opt.ca_r / opt.ranks, opt.cke_pull)


def plateau_range(ranks, resistances):
    """Span all three driver corners independently of the memory voltage."""
    values = []
    base = Channel(ranks=ranks)
    for rail, corner, r, pull, high, err in product(
        (1.283, 1.38, 1.45), range(3), resistances, (4653, 4747),
        (False, True), (-0.060, 0.0, 0.060),
    ):
        opt = replace(base, vdd=rail, corner=corner, ca_r=r, cke_pull=pull)
        values.append(plateau(opt, high, err))
    return min(values), max(values)


def edge_peak(source, bus=False):
    """Select the fitted C342 and require every stress case exactly once."""
    loads = (-0.39, 0.39) if bus else (0.6,)
    rails = ("True", "False") if bus else ("True",)
    offsets = (-30.4, 30.4) if bus else (30.4,)
    expected = set(product(
        (55, 70, 160, 200), (92, 162), ("True", "False"), (0.5, 4.7, 12, 47),
        (0.1, 60), (0.1, 0.5, 1, 5), loads, rails, offsets,
    ))
    peak = 0.0
    with source.open(newline="") as stream:
        for row in csv.DictReader(stream):
            if float(row["local_pF"]) == 10000:  # optional old part
                continue
            key = (
                float(row["gain_S"]), float(row["pole_ns"]), row["full_cap"],
                float(row["card_uF"]), float(row["contact_mohm"]), float(row["edge_us"]),
                float(row["load_A"]), row["fast"], float(row["regulator_mV"]),
            )
            error = float(row["step_mV"])
            if (
                float(row["local_pF"]) != 18 or key not in expected
                or not math.isfinite(error) or error < 0
            ):
                raise ValueError("Check edge sweep")
            expected.remove(key)
            peak = max(peak, error)
    if expected:
        raise ValueError(f"Missing {len(expected)} edge cases for the installed C342")
    return peak


def levels(source, edges=None, bus=None):
    """Return the baseline, peaks and combined stress value in mV."""
    peaks = {0.39: None, 0.60: None}
    with source.open(newline="") as stream:
        for row in csv.DictReader(stream):
            load, error = float(row["load_A"]), float(row["step_mV"])
            if load not in peaks or not math.isfinite(error) or error < 0:
                raise ValueError("Check termination load and voltage error")
            if peaks[load] is None or error > peaks[load]:
                peaks[load] = error
    if None in peaks.values():
        raise ValueError("Expected both 390 and 600 mA sweeps")
    result = {
        "baseline": 1000 * enable.VTT_MAX,
        "390mA": peaks[0.39],
        "600mA": peaks[0.60],
        "600+rail": peaks[0.60] + RAIL_MV,
    }
    for name, path in (("edges", edges), ("bus", bus)):
        if path is not None:
            result[name] = edge_peak(path, bus=name == "bus")
            result[name + "+rail"] = result[name] + RAIL_MV
    return result


def solve(params):
    profile, mv, task = params
    return [
        dict(profile=profile, vtt_mV=mv, **row)
        for row in evaluate(task, vtt_max=mv / 1000)
    ]


def summary(rows):
    for ranks, mhz in ((1, 324), (2, 324), (2, 336)):
        cases = [x for x in rows if (x["ranks"], x["MHz"]) == (ranks, mhz)]
        if not cases or {x["sign"] for x in cases} != {-1, 1}:
            raise ValueError("Missing CKE transition directions")
        yield {
            "ranks": ranks,
            "MHz": mhz,
            "cases": len(cases),
            "margin": min(x["margin_mv"] for x in cases),
            "ring": min(x["ring_mv"] for x in cases),
            "misses": sum(min(x["margin_mv"], x["ring_mv"]) < 0 for x in cases),
        }


def replay(plots, folder, models, source, jobs, edges=None, bus=None):
    offsets = levels(source, edges, bus)
    if bus:
        for ranks, z in product((1, 2), ((34.2, 36, 37.8), (28.5, 30, 31.5))):
            lo, hi = plateau_range(ranks, z)
            print(f"{ranks}R {z[1]} ohm CA  {lo*1000:.2f} to {hi*1000:.2f} mA")
    table = Path(__file__).resolve().parents[1] / "routes.csv"
    group = bundle(list(routes(plots, table)), GROUPS[0])
    # Keep the same steps per period, field mesh and 16-clock states as
    # the reference coupled simulation. Check both ranks and both signs.
    tasks = list(
        enable_tasks(group, folder, str(models.resolve()), steps=768, step=0.002)
    )
    out = folder / "enable_vtt.csv"
    with Pool(jobs) as pool, out.open("w", newline="") as stream:
        writer = None
        for name, mv in offsets.items():
            chunks = pool.imap(solve, ((name, mv, job) for job in tasks))
            rows = [row for chunk in chunks for row in chunk]
            for stats in summary(rows):
                print(
                    f"{name:8} {mv:.5f} mV  {stats['ranks']}R {stats['MHz']} MHz  "
                    f"{stats['cases']} cases  min {stats['margin']:.4f} mV  "
                    f"ring {stats['ring']:.4f} mV  below zero {stats['misses']}"
                )
            if writer is None:
                writer = csv.DictWriter(stream, fieldnames=rows[0])
                writer.writeheader()
            writer.writerows(rows)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("plots", type=Path)
    p.add_argument("folder", type=Path)
    p.add_argument("--models", required=True, type=Path)
    p.add_argument(
        "--vtt",
        type=Path,
        default=Path(__file__).resolve().parents[2] / "capture" / "vtt_steps.csv",
        help="transient summary from vtt_step.py",
    )
    p.add_argument("--edges", type=Path, help="Also replay vtt_loop.py --edges CSV")
    p.add_argument("--bus", type=Path, help="Compare CA plateaus and replay --bus CSV")
    p.add_argument("-j", "--jobs", default=4, type=int, choices=range(1, 9))
    args = p.parse_args()
    replay(args.plots, args.folder, args.models, args.vtt, args.jobs, args.edges, args.bus)
