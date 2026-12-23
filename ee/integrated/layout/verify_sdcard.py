"""Measure the removable card bus from a KiCad 10 X2 and drill job.

Follow the PF pins to J105 via R203 on CLK. Use centreline copper and
the layer stack, excluding resistor span, package delay and card internals.
All coordinates in the calculations are mm unless stated otherwise.
"""

import argparse
import csv
import math
from pathlib import Path
import re
import sys
from shapely import LineString, Point, box
from verify_pairs import copper, bend, ground_vias
from pair_spacing import collect

check = copper.require
# A523 ball, socket pin, pull-up reference, ESD device
CHANNELS = {
    "CLK": ("B12", "5", None, "D105"),
    "CMD": ("A12", "3", "R103", "D103"),
    "D0": ("B13", "7", "R104", "D107"),
    "D1": ("C13", "8", "R105", "D108"),
    "D2": ("B11", "1", "R106", "D101"),
    "D3": ("C11", "2", "R107", "D102"),
}
PREFIX = "/A523 SD and GPIO/SD0."
PF2 = "Net-(U201D-PF2)"
NETS = {PREFIX + k: k for k in CHANNELS} | {PF2: "CLK"}


def millimetres(node):
    return node[0] / copper.MILLION, -node[1] / copper.MILLION


def inductor(rear):
    """Project the L902 courtyard from its two pad centres and orientation."""

    def centre(num, net):
        found = re.findall(
            rf"%TO\.P,L902,{num}\*%\s*%TO\.N,{re.escape(net)}\*%\s*X(\d+)Y(-\d+)D03\*",
            rear,
        )
        check(len(found) == 1, f"Missing L902.{num} reference")
        return millimetres(tuple(map(int, found[0])))

    a, b = centre(1, "Net-(U7-SW)"), centre(2, "+3V3")
    check(
        abs(a[0] - b[0]) < 1e-6 and abs(b[1] - a[1] - 1.30) < 1e-6,
        "Check L902 pitch and orientation",
    )
    x, y = a[0], (a[1] + b[1]) / 2
    # FTC201610S courtyard half extents, including the 0.05 mm line
    # and rounded outwards from 1.145 and 1.345 mm.
    return box(x - 1.15, y - 1.35, x + 1.15, y + 1.35)


def separation(front, rear):
    """Copper-edge gaps to the other five signals, excluding pads and vias."""
    tracks = [t for t in collect(front, 0) if t.net in NETS and not t.via]
    coil = inductor(rear)
    result = {}
    for k in CHANNELS:
        mine = [a for a in tracks if NETS[a.net] == k]
        check(
            mine and all(abs(a.radius - 0.055) < 1e-7 for a in mine),
            f"SD0.{k} front width",
        )
        other = [b for b in tracks if NETS[b.net] != k]
        gap = min(
            a.shape.distance(b.shape) - a.radius - b.radius for a in mine for b in other
        )
        coil_gap = min(a.shape.distance(coil) - a.radius for a in mine)
        check(
            gap >= (0.3048 if k == "CLK" else 0.2286) - 1e-6,
            f"SD0.{k} front spacing {gap}",
        )
        check(coil_gap >= 0.57, f"SD0.{k} under or too close to L902")
        result[k] = (gap, coil_gap)
    return result


def verify_channel(graph, pins, edges, gnd, signal):
    ball, sock, pull, diode = CHANNELS[signal]
    net = PREFIX + signal

    def pin(ref, idx, want=net):
        pt = pins.get((ref, idx))
        check(pt and pt[2:] == (7, want), f"Check {ref}.{idx} on {want}")
        return pt

    start = pin("U201", ball, PF2 if signal == "CLK" else net)
    # Imported escape ends may round to a 0.1 µm grid. Only the launch
    # point can differ from the pad centre. Never join close track ends.
    starts = [
        u for u in graph if u[2:] == start[2:] and math.dist(start[:2], u[:2]) <= 100
    ]
    check(len(starts) == 1, f"Check U201.{ball} launch")
    source = starts[0]
    sections = []
    before_r = 0.0
    if signal == "CLK":
        p = pin("R203", "1", PF2)
        q = pin("R203", "2")
        check(
            abs(math.dist(millimetres(p), millimetres(q)) - 1.02) < 1e-5, "R203 spacing"
        )
        sections.append(copper.walk(graph, source, p))
        before_r = sum(edges[key][1] for a, b, key in sections[0])
        check(
            before_r <= 3.0 and all(a[2] == b[2] == 7 for a, b, _ in sections[0]),
            "Check R203 position",
        )
        source = q
    end = pin("J105", sock)
    sections.append(copper.walk(graph, source, end))
    last = sections[-1][-1]
    check(
        last[0][2] == 7
        and LineString([millimetres(p) for p in last[:2]]).distance(
            Point(millimetres(pin(diode, "1")))
        )
        < 1e-6,
        f"{diode} is off the final socket segment",
    )
    used = set()
    planar = via = stitch = angle = stub = 0.0
    transitions = []
    for legs in sections:
        vertices = [legs[0][0]] + [v for _, v, _ in legs]
        for a, b, c in zip(vertices, vertices[1:], vertices[2:]):
            angle = max(angle, bend(a, b, c))
        for a, b, key in legs:
            check(key not in used, "Shared trace in a signal path")
            used.add(key)
            kind, d = edges[key]
            if kind == "via_mm":
                transitions.append((a, b))
                via += d
                stitch = max(
                    stitch, min(math.dist(a[:2], v) for v in gnd) / copper.MILLION
                )
            else:
                check(a[2] == b[2] and a[2] in (0, 7), f"Inner trace on {net}")
                planar += d
    check(
        [(a[2], b[2]) for a, b in transitions] == [(7, 0), (0, 7)],
        f"Check SD0.{signal} transitions",
    )
    if pull:
        # Only the short rear spur to the bias resistor may leave the path.
        branch = copper.walk(graph, pin(pull, "2"), transitions[-1][1])
        check(
            all(a[2] == b[2] == 7 and key not in used for a, b, key in branch),
            f"Check spur to {pull}",
        )
        used.update(key for a, b, key in branch)
        stub = sum(edges[key][1] for _, _, key in branch)
        check(stub < 1.8, f"{pull} stub is {stub:.3f} mm")
    check(stitch <= 1.45 and angle <= 45.01, f"Check return or bend on {net}")
    return dict(
        signal=signal,
        ball=ball,
        pin=sock,
        xy_mm=planar,
        vertical_mm=via,
        length_mm=planar + via,
        vias=len(transitions),
        max_turn_deg=angle,
        stitch_mm=stitch,
        pull_spur_mm=stub,
        before_R203_mm=before_r or "",
    ), used


def inspect(folder):
    files, _ = copper.read_job(folder)
    graph, pins, edges = copper.plot_graph(
        folder, select=lambda n: n if n in NETS else ""
    )
    gnd = ground_vias(files[1].read_text()) & ground_vias(files[6].read_text())
    check(gnd, "Missing ground stitching")
    gaps = separation(files[0].read_text(), files[7].read_text())
    rows = {}
    used = set()
    for signal in CHANNELS:
        row, keys = verify_channel(graph, pins, edges, gnd, signal)
        check(used.isdisjoint(keys), "Shared bus copper")
        used.update(keys)
        row["front_gap_mm"], row["L902_gap_mm"] = gaps[signal]
        rows[signal] = row
    check(used == set(edges), "Off-path copper on the SD bus")
    check(len(pins) == 25, "Unexpected pin count on the SD bus")
    for row in rows.values():
        row["vs_clock_mm"] = row["length_mm"] - rows["CLK"]["length_mm"]
        check(abs(row["vs_clock_mm"]) < 12.7, "SD card 500 mil clock mismatch")
    return [
        {k: round(v, 6) if isinstance(v, float) else v for k, v in row.items()}
        for row in rows.values()
    ]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("job", type=Path)
    rows = inspect(parser.parse_args().job)
    out = csv.DictWriter(sys.stdout, fieldnames=list(rows[0]), lineterminator="\n")
    out.writeheader()
    out.writerows(rows)


if __name__ == "__main__":
    main()
