"""D3-01 local DSI breakout. Compare static coupling on KiCad 10.0.9 X2.

The reference is the solid In6 fill. Treat nearby balls and unused metal as
grounded and stop at the PCB copper. No BGA substrate, solder, driver or
flex model. Compare otherwise identical extractions with both cover media.
"""

import argparse
import csv
from pathlib import Path
import re
import sys

import numpy as np
import shapely as sh
from shapely.affinity import scale

from pair_spacing import collect, copper
from ground_access import ground
from verify_planes import plane
from surface_field import extract

PORTS = ("GND", "D1N", "CKP", "CKN", "D1P", "D0P", "D0N")
PREFIX = "/A523 Display DSI/DSI."
CX, CY = 63.869, 62.642
check = copper.require


def geometry(folder):
    """Check continuous reference, circular lands and clearance in a local window."""
    region = sh.box(CX - 1.42, CY - 1.42, CX + 1.42, CY + 1.42)
    layers, _ = copper.read_job(folder)
    check(plane(layers[6].read_text()).covers(region), "Check In6 ground under DSI")
    source = layers[7].read_text()
    rear = scale(ground(source, 8), 1, -1, origin=(0, 0))
    art = {name: [] for name in PORTS}
    art["GND"].append(rear.intersection(region))

    def key(net):
        return net.removeprefix(PREFIX) if net and net.startswith(PREFIX) else "GND"

    for f in collect(source, 7):
        if f.shape.distance(region) <= f.radius:
            if f.net.startswith(PREFIX):
                check(not f.via, "Unexpected via in DSI escape")
            art[key(f.net)].append(f.shape.buffer(f.radius, quad_segs=32))

    tools = {
        code: float(d) for code, d in re.findall(r"%ADD(\d+)C,([.0-9]+)\*%", source)
    }
    pin = tool = net = None
    pins = {}
    for row in source.split("G04 APERTURE END LIST*")[1].splitlines():
        if d := re.fullmatch(r"D(\d+)\*", row):
            tool = d[1]
        elif p := copper.PINS.match(row):
            pin = p.groups()
        elif row.startswith(("%TD*", "%TO.C,")):
            pin = net = None
        elif row.startswith("%TO.N,"):
            net = row[6:-2]
        elif pin and (m := copper.XY.fullmatch(row)) and m[3] == "3":
            pt = sh.Point(int(m[1]) * 1e-6, -int(m[2]) * 1e-6)
            if pt.distance(region) > 0.3:
                continue
            check(pin[0] == "U201" and tools.get(tool) == 0.27, "Review A523 land")
            name = key(net)
            if name != "GND":
                check(name not in pins, "Duplicate signal land")
                pins[name] = pin[1]
            art[name].append(pt.buffer(0.135, quad_segs=32))
    check(
        pins
        == {
            "D1N": "B25",
            "CKP": "A26",
            "CKN": "B26",
            "D1P": "A25",
            "D0P": "A24",
            "D0N": "B24",
        },
        "Check DSI breakout mapping",
    )
    shapes = [sh.union_all(art[k]) for k in PORTS]
    for j, p in enumerate(shapes):
        sh.prepare(p)
        for i in range(j):
            check(
                p.distance(shapes[i]) >= 0.0762,
                f"Check launch clearance {PORTS[i]} to {PORTS[j]}",
            )
    return shapes


def sample(shapes, n, step, offset):
    grid = (np.arange(n) - n * 0.5 + 0.5) * step
    x = grid + CX + offset[0]
    y = grid + CY + offset[1]
    a = np.full((n, n), -1, dtype=int)
    for i, p in enumerate(shapes):
        a[sh.contains_xy(p, x[None, :], y[:, None])] = i
    # Open margin between repeated cells of the periodic calculation.
    a[:4, :] = a[-4:, :] = a[:, :4] = a[:, -4:] = -1
    return a


def measure(folder, quick=False):
    parts = geometry(folder)
    cases = [(320, 0.0075, (0.003, 0.002))]
    if not quick:
        cases.extend(
            [
                (480, 0.005, (0.0, 0.0)),
                (480, 0.005, (0.0025, 0.0025)),
                (560, 0.005, (0.002, 0.001)),
            ]
        )
    for n, step, offset in cases:
        a = sample(parts, n, step, offset)
        for cover in (1.0, 2.0):
            (neg, _), (pos, _) = extract(a, step, (1, 4), upper=cover, rtol=1.0e-6)
            check(abs(neg[4] - pos[1]) < 0.001, "Reciprocity error")
            ck = -np.array([neg[2], neg[3], pos[2], pos[3]])
            check(np.all(ck > 0), "Unexpected coupling sign")
            # Apply the vector (-1,+1) to each pair. No division by
            # four here. This is the cross term for unit leg excursions.
            diff = abs(ck @ np.array([1.0, -1.0, -1.0, 1.0]))
            row = dict(
                step_um=step * 1000,
                span_mm=round(n * step, 6),
                dx_um=offset[0] * 1000,
                dy_um=offset[1] * 1000,
                cover_er=cover,
            )
            for name, value in zip(
                (
                    "n_ckp_fF",
                    "n_ckn_fF",
                    "p_ckp_fF",
                    "p_ckn_fF",
                    "sum_fF",
                    "differential_cross_term_fF",
                ),
                [*ck, ck.sum(), diff],
                strict=True,
            ):
                row[name] = round(float(value), 5)
            yield row


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    parser.add_argument("--quick", action="store_true")
    flags = parser.parse_args()
    results = iter(measure(flags.folder, flags.quick))
    first = next(results)
    writer = csv.DictWriter(sys.stdout, tuple(first), lineterminator="\n")
    writer.writeheader()
    writer.writerow(first)
    writer.writerows(results)
