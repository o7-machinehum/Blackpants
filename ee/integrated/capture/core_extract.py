"""Extract the four A523 core DC matrices at 85 °C from D3-02 X2 copper.

Drive inductor outputs at one reference voltage. Solve a one-ampere
load on each ball separately and retain all transfer impedances.
The return profiles are independent stress cases described in power.md.
"""

import argparse
import csv
from pathlib import Path

import numpy as np
from ldo_drop import Artwork, pins, require, terminals

RAILS = {
    "VDD_CPUL": (("L501.2",), 4, 4.0, "U501.8", "U501.53"),
    "VDD_CPUB": (("L505.2", "L506.2"), 7, 3.4, "U502.9", "U502.21"),
    "VDD_SYS": (("L502.2",), 12, 3.0, "U501.8", "U501.53"),
    "VDD_DNR": (("L507.2",), 4, 2.0, "U502.9", "U502.21"),
}


def weights(art, cpu, net, lands):
    ground = np.array([art.pads["GND"][pin][1].centroid.coords[0] for pin in cpu])
    pos = np.array([art.pads[net][pin][1].centroid.coords[0] for pin in lands])
    sq = np.sum((pos[:, None, :] - ground[None, :, :]) ** 2, axis=2)
    w = np.exp(-sq / (2 * 2.0**2))
    w /= w.sum(axis=1, keepdims=True)
    return w.mean(axis=0)


def ground(art, cpu, banks, pitch, plating):
    cases = []
    ports = set(cpu)
    for net, (_, _, amps, sense, sink) in RAILS.items():
        ports.update((sense, sink))
        for w in [np.full(len(cpu), 1 / len(cpu)), weights(art, cpu, net, banks[net])]:
            cases.append({sink: -amps, **dict(zip(cpu, amps * w))})
    circuit = art.build("GND", sorted(ports), pitch, plating=plating)
    g = circuit.solve("U501.8", cases)
    peak = np.maximum.reduce([g[p] for p in cpu])
    return {
        net: (peak - g[sense])[2 * i : 2 * i + 2]
        for i, (net, (_, _, _, sense, _)) in enumerate(RAILS.items())
    }


def matrix(art, net, sources, lands, pitch, plating):
    graph = art.build(
        net, [*sources, *lands], pitch, plating=plating, disks=True, common=sources
    )
    response = graph.solve(sources[0], [{sources[0]: 1.0, pin: -1.0} for pin in lands])
    r = -np.array([response[p] for p in lands])
    require(np.max(np.abs(r - r.T)) < 1e-7, "Failed reciprocity test")
    require(np.all(np.linalg.eigvalsh(r) > 0), "Non-passive network")
    return (r + r.T) / 2


def emit(art, cpu, w, pitch, gpitch, plating):
    banks = {n: pins(art, n, "U201") for n in RAILS}
    offsets = ground(art, cpu, banks, gpitch, plating)
    for net, (sources, count, amps, _, _) in RAILS.items():
        lands = banks[net]
        require(len(lands) == count, f"Changed ball count on {net}")
        r = matrix(art, net, sources, lands, pitch, plating)
        returns = offsets[net]
        drop = r.sum(axis=1) * amps / count
        print(
            net,
            plating,
            "feed",
            round(max(drop), 5),
            "loss",
            round(drop.mean() * amps, 5),
            "ground",
            *returns.round(5),
            flush=True,
        )
        for i, land in enumerate(lands):
            w.writerow(
                (
                    net,
                    plating,
                    amps,
                    pitch * 1000,
                    *(f"{v:.8f}" for v in returns),
                    land,
                    " ".join(f"{v:.9f}" for v in r[i, : i + 1]),
                )
            )


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("plots", type=Path)
    p.add_argument("netlist", type=Path)
    p.add_argument("out", type=Path)
    p.add_argument("--pitch", type=float, default=0.055)
    p.add_argument("--ground", type=float, default=0.27)
    p.add_argument("--plating", type=int, nargs="+", default=[18, 25])
    args = p.parse_args()
    art = Artwork.load(args.plots, {"GND", *RAILS})
    cpu, *_ = terminals(art, args.netlist)
    with args.out.open("w", newline="") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(
            "rail,barrel_um,load_A,pitch_um,return_mV,local_mV,land,lower_triangle_mOhm".split(
                ","
            )
        )
        for p in args.plating:
            emit(art, cpu, w, args.pitch, args.ground, p)


if __name__ == "__main__":
    main()
