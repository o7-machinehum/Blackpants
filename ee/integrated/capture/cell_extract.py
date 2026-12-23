"""DC matrices at 70 °C for two independent cell emulators.

No hardware access. Sources and returns operate separately in the linear
model. Use the case with both converters active and VTT sourced to U201
for the spatial distribution of downstream returns. Scale to one ampere.
"""

import argparse
import json
from pathlib import Path

import numpy as np
from ldo_drop import Artwork, require, returns, terminals

BRANCHES = [
    [
        (f"Net-(BT{bay}-+)", f"BT{bay}.1", f"F{bay}.2"),
        (f"/CELL{bay}", f"F{bay}.1", f"R{shunt}.1"),
        (f"/Cell paths/BAT{bay}_F", f"R{shunt}.2", f"U91{bay}.5"),
    ]
    for bay, shunt in ((1, 940), (2, 960))
]
NEG = ["BT1.2", "BT2.2"]
SWITCH = ["U911.8", "U912.8"]
FEED = ["U911.6", "U912.6"]
BAT = ["U501.41", "U501.42"]
EP = "U501.53"


def extract(plots, netlist, pitch, ground_pitch):
    nets = {n for branch in BRANCHES for n, a, b in branch}
    art = Artwork.load(plots, {"VBAT", "GND", *nets})
    branches = []
    for branch in BRANCHES:
        row = []
        for net, a, b in branch:
            circuit = art.build(net, [a, b], pitch, temperature=70)
            row.append(circuit.solve(b, [{a: 1, b: -1}])[a][0])
        branches.append(row)
    circuit = art.build("VBAT", FEED + BAT, pitch, temperature=70, common=BAT)
    v = circuit.solve(BAT[0], [{p: 1, BAT[0]: -1} for p in FEED])
    feed = np.array([v[p] for p in FEED])
    del circuit
    # In the normalized load case replace the cell return with the PMIC
    # reference. Unit injections below permit arbitrary bay current split.
    group = terminals(art, netlist)
    load = returns(group, (0.6, 1, "U201", NEG[0]))
    amps = -load.pop(NEG[0])
    require(amps > 0 and abs(sum(load.values()) - amps) < 1e-8, "Unbalanced return")
    load[EP] -= amps
    cases = [{p: 1, EP: -1} for p in NEG] + [{p: a / amps for p, a in load.items()}]
    ports = sorted(set(SWITCH).union(*cases))
    circuit = art.build("GND", ports, ground_pitch, temperature=70)
    g = circuit.solve(EP, cases)
    m = np.array([g[p] for p in NEG + SWITCH])
    for sub in (feed, m[:2, :2]):
        require(np.max(abs(sub - sub.T)) < 1e-7, "Nonreciprocal resistance")
        require(np.linalg.eigvalsh(sub).min() > 0, "Non-passive matrix")
    return {
        "FEED": feed,
        "RETURN": m[:2, :2],
        "GROUND": m[2:, :2],
        "LOAD": m[:, 2],
        "BRANCH": np.array(branches),
    }


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("plots", type=Path)
    p.add_argument("netlist", type=Path)
    p.add_argument("--pitch", type=float, default=0.085)
    p.add_argument("--ground", type=float, default=0.36)
    args = p.parse_args()
    values = extract(args.plots, args.netlist, args.pitch, args.ground)
    print(json.dumps({k: v.round(9).tolist() for k, v in values.items()}, indent=2))


if __name__ == "__main__":
    main()
