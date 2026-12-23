"""Rebuild SO-DIMM contact matrices and simultaneous supply offsets from X2.

All currents are in A and voltages in mV. Supply variables are loss
relative to an inductor output. Return voltages are relative to U501.53.
The rail and radio cases share the same 24 return conditions as ldo_drop.
Run on fresh plots into a separate directory. Inspect results before use.
"""

import argparse
import csv
from collections import defaultdict
from pathlib import Path

import numpy as np

from ldo_drop import Artwork, pins, require, returns, scenarios, share, terminals

CASES = list(scenarios())
VDD = "VCC_DRAM"
RAILS = {
    VDD: ("L301.2", ("R343.1", "R314.1", "R924.1")),
    "GND": ("U501.53", ("R344.2", "U302.2", "R316.2", "U922.5", "R928.2")),
}
PITCH = {18: (0.150, 0.360), 25: (0.075, 0.270)}


def write(path, header, data):
    with path.open("w", newline="") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(header)
        w.writerows(data)


def dram_current(cpu, scenario):
    """Fixed loads besides the 2.4 A at J301. VTT sourced by U303 or U201."""
    vtt = scenario[0]
    load = defaultdict(float)
    share(load, cpu, 0.50 + max(0, -vtt))
    load["U303.2"] = max(0, vtt)
    for i in range(310, 314):
        load[f"R{i}.1"] = 0.0053
    load.update({"R317.1": 0.007, "R321.1": 0.007})
    for i in range(323, 330, 2):
        load[f"R{i}.1"] = 0.01185
    load.update({"R314.1": 0.000023, "R343.1": 0.000365, "R924.1": 0.000065})
    require(abs(sum(load.values()) + 2.4 - 2.983053 - abs(vtt)) < 1e-9, "DDR load")
    load["L301.2"] -= sum(load.values())
    return load


def port_cases(art, groups, net):
    """Split socket current from background. Retain the fixed 10 mA SPD return."""
    _, socket, *_ = groups
    anchor, taps = RAILS[net]
    if net == VDD:
        pads = pins(art, net, "J301")
        current = np.full(len(CASES), 2.4)
        cpu = pins(art, net, "U201")
        background = [dram_current(cpu, s) for s in CASES]
        extra = {"U303.1"}
    else:
        pads = socket
        current = np.array([2.4212 + (s[0] if s[2] == "J301" else 0) for s in CASES])
        background = [returns(groups, s) for s in CASES]
        for amps, loads in zip(current, background):
            share(loads, socket, -amps)
            loads[anchor] += amps
        extra = {"U303.8", "U305.2", "U7.2", "R921.2", "U3.37", "U502.9", "U501.8"}
    pads = sorted(pads, key=lambda s: int(s.split(".")[1]))
    require(len(pads) == (18 if net == VDD else 52), "Unexpected number of supply pins")
    cases = [{p: 1.0, anchor: -1.0} for p in pads] + background
    ports = sorted(extra.union(taps, *cases))
    return pads, ports, cases, current


def solve(art, groups, net, folder, plating, pitch):
    anchor, taps = RAILS[net]
    pads, ports, cases, amps = port_cases(art, groups, net)
    circuit = art.build(
        net, ports, pitch, plating=plating, disks=(net == VDD and plating == 18)
    )
    print(net, plating, pitch, circuit.count, "nodes", len(cases), "cases", flush=True)
    v = circuit.solve(anchor, cases)
    n = len(pads)
    m = np.array([v[pin][:n] for pin in pads])
    require(np.max(abs(m - m.T)) < 1e-7, "Nonreciprocal socket matrix")
    require(np.linalg.eigvalsh(m).min() > 0, "Non-passive socket matrix")
    nodes = [*pads, *taps]
    start = folder / "socket" / f"{plating}um"
    start.mkdir(parents=True, exist_ok=True)
    write(
        start / (net.lower() + "_mohm.csv"),
        ["pad", *pads],
        [[p, *(f"{x:.9f}" for x in v[p][:n])] for p in nodes],
    )
    write(
        start / (net.lower() + "_mv.csv"),
        [
            "vtt_A",
            "other_loads",
            "termination_return",
            "source_return",
            "socket_A",
            *nodes,
        ],
        [
            [*s, round(amps[i], 7), *(f"{v[p][n + i]:.9f}" for p in nodes)]
            for i, s in enumerate(CASES)
        ],
    )
    return {key: vec[n:] + vec[:n].mean() * amps for key, vec in v.items()}, pads


def limits(values, ports):
    stack = np.array([values[k] for k in ports])
    return stack.min(axis=0), stack.max(axis=0)


def sense(g, chip, bottom, ratio):
    return g[chip] + ratio * (g[chip] - g[bottom])


def offsets(v, g, vp, gp, folder):
    lo, hi = limits(v, vp)
    gl, gh = limits(g, gp)
    fb = sense(g, "U302.2", "R316.2", 39.2 / 22)
    mon = sense(g, "U922.5", "R928.2", 2.2 / 19.6)
    adjust = v["R314.1"] + fb
    read = v["R924.1"] + mon
    delta = lo - v["R343.1"] + g["R344.2"] - gh
    top = hi - v["R343.1"] + g["R344.2"] - gl
    # Difference between two half-rail midpoints, including local grounds.
    ref = v["R343.1"] - v["U303.1"] + g["U303.8"] - g["R344.2"]
    result = {
        "load_min": adjust - hi - gh,
        "load_max": adjust - lo - gl,
        "trip_min": read - hi - gh,
        "trip_max": read - lo - gl,
        "monitor": adjust - read,
        "feedback_ground": fb,
        "monitor_ground": mon,
        "servo_min": 0.5 * delta,
        "servo_max": 0.5 * top,
        "reference_difference": 0.5 * ref,
        "opamp_ground": g["U305.2"] - g["R344.2"],
    }
    rows = []
    for temperature in [70, 85, 105]:
        k = (1 + 0.00393 * (temperature - 20)) / (1 + 0.00393 * 65)
        for i, s in enumerate(CASES):
            rows.append(
                [
                    temperature,
                    *s,
                    round(2.983053 + abs(s[0]), 6),
                    *(f"{val[i] * k:.6f}" for val in result.values()),
                ]
            )
    write(
        folder / "rail_offsets.csv",
        [
            "copper_C",
            "vtt_A",
            "other_loads",
            "termination_return",
            "source_return",
            "dram_A",
            *(key + "_mV" for key in result),
        ],
        rows,
    )
    for k, val in result.items():
        print(k, round(val.min(), 5), round(val.max(), 5))


def peripherals(art, groups, g, folder, pitch):
    cpu, _, _, module, stm = groups
    net = "+3V3"
    source = "L902.2"
    loads = defaultdict(float, {"L701.1": 0.6, "U701.22": 0.2, "R920.1": 0.000025})
    hub = [f"U3.{i}" for i in (5, 10, 15, 23, 29, 36)]
    share(loads, hub, 0.16)
    share(loads, pins(art, net, "U1"), 0.05)
    share(loads, pins(art, net, "U201"), 0.10)
    share(loads, [f"R{i}.1" for i in (710, 711, 712, 713, 714, 721)], 0.010)
    require(abs(sum(loads.values()) - 1.120025) < 1e-10, "Unexpected 3V3 load")
    loads[source] = -sum(loads.values())
    v = art.build(net, loads, pitch).solve(source, [loads])
    bead = {"U701.9": 0.6, "L701.2": -0.6}
    radio = art.build("VCC_WIFI", bead, pitch).solve("L701.2", [bead])
    fb = v["R920.1"] + sense(g, "U7.2", "R921.2", 112 / 20)
    result = {
        "feedback": fb,
        "vb": v["L701.1"] + radio["U701.9"] + limits(g, module)[1] - fb,
        "io": v["U701.22"] + limits(g, module)[1] - fb,
        "hub": limits(v, hub)[1] + g["U3.37"] - fb,
        "soc": limits(v, pins(art, net, "U201"))[1] + limits(g, cpu)[1] - fb,
        "stm": limits(v, pins(art, net, "U1"))[1] + limits(g, stm)[1] - fb,
    }
    rows = [
        [s[0], *s[2:], *(f"{val[i]:.6f}" for val in result.values())]
        for i, s in enumerate(CASES)
        if s[1]
    ]
    write(
        folder / "radio_offsets.csv",
        [
            "vtt_A",
            "termination_return",
            "source_return",
            *(key + "_mV" for key in result),
        ],
        rows,
    )
    for k, val in result.items():
        print(k, round(max(val[i] for i, s in enumerate(CASES) if s[1]), 5))


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("plots", type=Path)
    p.add_argument("netlist", type=Path)
    p.add_argument("out", type=Path)
    p.add_argument("--plating", nargs="+", type=int, choices=(18, 25), default=[18, 25])
    p.add_argument("--radio", type=float, default=0.075)
    args = p.parse_args()
    art = Artwork.load(args.plots, {"GND", VDD, "+3V3", "VCC_WIFI"})
    groups = terminals(art, args.netlist)
    for plating in args.plating:
        p1, p2 = PITCH[plating]
        v, vp = solve(art, groups, VDD, args.out, plating, p1)
        g, gp = solve(art, groups, "GND", args.out, plating, p2)
        if plating == 18:
            offsets(v, g, vp, gp, args.out)
            peripherals(art, groups, g, args.out, args.radio)


if __name__ == "__main__":
    main()
