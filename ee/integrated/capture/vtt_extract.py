"""Extract mutual and branch resistances for the two SO-DIMM VTT contacts.

Read unedited X2 and Excellon files from one build. Positive test
current enters a branch at its resistor and returns at the U303 source.
The results exclude both shunts, solder joints and the SO-DIMM connector.
"""

import argparse
from pathlib import Path

import numpy as np

from ldo_drop import Artwork, require

PREFIX = "/DDR3L SO-DIMM/Socket and SPD/VTT"
FEED = "DDR_VTT"
BRANCHES = (
    ("R336.1", "R336.2", "R346.1", "R346.2", "J301.203", "_A"),
    ("R337.1", "R337.2", "R347.1", "R347.2", "J301.204", "_B"),
)
NETS = {FEED, *(PREFIX + end for end in ("_A", "_B", "203", "204"))}
CASES = [(-20, 25), (85, 18), (110, 15)]


def solve(art, temperature, plating, pitch, fraction):
    def transfer(net, source, *loads):
        network = art.build(net, (source, *loads), pitch, temperature, plating, fraction)
        tests = [{load: 1, source: -1} for load in loads]
        voltages = network.solve(source, tests)
        matrix = np.array([voltages[pin] for pin in loads])
        require(np.allclose(matrix, matrix.T, atol=1e-8), "Nonreciprocal copper")
        return matrix

    pair = transfer(FEED, "U303.3", *(s[0] for s in BRANCHES))
    common = pair[0, 1]
    legs = []
    for i, (_, start, end, terminal, pad, part) in enumerate(BRANCHES):
        before = pair[i, i] - common
        middle = transfer(PREFIX + part, start, end)[0, 0]
        after = transfer(PREFIX + pad.split(".")[1], terminal, pad)[0, 0]
        legs.append((before, middle, after))
    return common, np.array(legs)


def main():
    arg = argparse.ArgumentParser(description=__doc__)
    arg.add_argument("plots", type=Path)
    arg.add_argument("--pitch", type=float, default=0.026)
    arg.add_argument("--fraction", type=float, default=0.64)
    args = arg.parse_args()
    art = Artwork.load(args.plots, NETS)
    for temp, plate in CASES:
        shared, legs = solve(art, temp, plate, args.pitch, args.fraction)
        print(f"{temp} C, {plate} um. Common and branch totals in mOhm")
        print(" ".join(f"{v:.6f}" for v in [shared, *legs.sum(axis=1)]))
        print(legs.round(6))


if __name__ == "__main__":
    main()
