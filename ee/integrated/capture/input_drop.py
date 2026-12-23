"""Positive-path losses from the carrier X2 films, at fixed test currents.

Use mV, A, mW and mm. The source lands are equipotential. GND, package
and contact losses, switches, fuses and the converters are outside the
model. In particular these loads are independent sensitivity cases.
"""

import argparse
from pathlib import Path

from ldo_drop import Artwork, require

CHARGER = "/Cell paths/CHARGER_FEED"
FEED = {
    "U913.1": 0.445,
    "U914.1": 0.445,
    "R956.2": 0.002,
    "R957.2": 0.002,
    "R976.2": 0.002,
    "R977.2": 0.002,
    "U915.5": 0.0001,
    "U916.5": 0.0001,
    "R981.1": 0.000028,
    "R984.1": 0.000028,
}
CASES = {
    # Each B contact shares its land with the matching A contact on J101.
    "VBUS": (
        ("J101.B4", "J101.B9"),
        {"U501.49": 0.5, "U501.50": 0.5, "U910.5": sum(FEED.values())},
        85,
    ),
    CHARGER: (("U910.6",), FEED, 85),
    "+5V": (
        ("U901.3", "U901.4"),
        {"L801.1": 0.139, "U801.6": 0.001, "L3.1": 0.074, "U15.6": 0.001, "U4.7": 0.5},
        85,
    ),
    "VCC_3V3": (("U102.5",), {"U917.14": 1.0}, 85),
    "VSYS": (
        ("U501.43", "U501.44"),
        {
            "U302.1": 1.38,
            "L901.1": 1.12,
            "U7.1": 0.67,
            "U303.10": 0.02,
            "U502.17": 0.15,
            "U502.20": 0.15,
            "U502.2": 0.20,
            "U501.9": 0.30,
            "U501.32": 0.25,
            "U501.31": 0.05,
            "U501.15": 0.15,
            "U501.20": 0.05,
            "U501.25": 0.20,
        },
        70,
    ),
    "VBAT": (("U911.6", "U912.6"), {"U501.41": 2.345, "U501.42": 2.345}, 70),
}


def solve(art, net, pitch):
    sources, loads, temp = CASES[net]
    circuit = art.build(
        net, [*sources, *loads], pitch, temperature=temp, common=sources
    )
    current = {k: -amps for k, amps in loads.items()}
    current[sources[0]] = sum(loads.values())
    v = circuit.solve(sources[0], [current])
    drops = {k: -float(v[k][0]) for k in loads}
    require(min(drops.values()) > 0, "Expected a positive loss")
    return drops, sum(drops[k] * amps for k, amps in loads.items())


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("plots", type=Path)
    p.add_argument("--pitch", type=float, default=0.065)
    p.add_argument("--net", nargs="+", choices=list(CASES), default=list(CASES))
    args = p.parse_args()
    art = Artwork.load(args.plots, set(args.net))
    for net in args.net:
        drops, loss = solve(art, net, args.pitch)
        print(net, f"{sum(CASES[net][1].values()):.6f} A, {loss:.5f} mW")
        print(" ".join(f"{k}={mv:.5f}mV" for k, mv in drops.items()), flush=True)


if __name__ == "__main__":
    main()
