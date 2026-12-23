"""Check D3-02 SDIO traces, signal pads, guards and through holes on KiCad X2.

Assume a uniform 6.3 ps/mm on the module. Track C excludes packages, vias,
pads, cross-coupling and the module. Resistive delay is not included. The
flight-time estimate is a geometry check, not the timing margin at the pins.
"""

import argparse
import csv
from functools import lru_cache
import hashlib
from itertools import combinations
from math import dist
from pathlib import Path
import re
import sys

from shapely import Point, LineString, get_parts, offset_curve
from shapely.affinity import scale, translate

from impedance import section
from verify_pairs import copper, bend, ground_vias
from verify_planes import plane

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "assembly"))
from stencil import aperture, ROUND_RECT

check = copper.require

# U701 pin, A523 ball, pull-up and nominal mm from Quectel FCS950R
# Hardware Design, table 8. Arrows below follow the copper from U701.
CHANNEL = {
    "D2": ("14", "T3", "R713", 10.77),
    "D3": ("15", "T2", "R714", 10.92),
    "CMD": ("16", "R2", "R710", 10.90),
    "CLK": ("17", "R1", "R721", 10.87),
    "D0": ("18", "P3", "R711", 10.85),
    "D1": ("19", "P2", "R712", 10.89),
}
PREFIX = "/A523 Wifi and BT/SD1."
SOURCE = "Net-(U201F-PG0)"
NAMES = {PREFIX + name: name for name in CHANNEL} | {SOURCE: "CLK"}
delay = lru_cache(maxsize=None)(section)


def mm(node):
    return node[0] * 1e-6, -node[1] * 1e-6


def pads(source, pins):
    """Resolve circular ball pads and rotated shunt lands in the rear X2."""
    header, commands = source.split("G04 APERTURE END LIST*")
    macros = re.findall(r"%AMRoundRect\*.*?\*%", header, re.S)
    check(
        len(macros) == 1
        and hashlib.sha256(macros[0].encode()).hexdigest() == ROUND_RECT,
        "Check corner macro",
    )
    aps = {
        int(k): (kind, args)
        for k, kind, args in re.findall(r"%ADD(\d+)(\w+),([^*]+)\*%", header)
    }
    selected = {k: v for k, v in pins.items() if v[2] == 7}
    shapes = {}
    pin = tool = None
    for row in commands.splitlines():
        if t := re.fullmatch(r"D(\d+)\*", row):
            tool = int(t[1])
        elif p := copper.PINS.match(row):
            pin = p.groups()
        elif row.startswith(("%TD*", "%TO.C,")):
            pin = None
        elif pin in selected and (m := copper.XY.fullmatch(row)) and m[3] == "3":
            check(pin not in shapes and tool in aps, "Ambiguous SDIO land")
            kind, args = aps[tool]
            if pin[0] == "U201":
                check(kind == "C" and float(args) == 0.27, "Check A523 lands")
            else:
                check(kind == "RoundRect", "Check shunt land")
            shape = scale(aperture(kind, args), 1, -1, origin=(0, 0))
            shapes[pin] = translate(shape, *mm(selected[pin]))
    check(shapes.keys() == selected.keys(), "Missing rear SDIO land")
    return shapes


def separation(art, edges, pins, rear):
    """Trace/via gaps use exact radii. Report fixed lands separately."""
    features = []
    for key, (kind, _) in edges.items():
        a, b = key
        name = NAMES[a[3]]
        if kind == "via_mm":
            for layer in (0, 2, 7):
                features.append((name, layer, Point(mm(a)), 0.175, "via"))
        else:
            features.append(
                (name, a[2], LineString((mm(a), mm(b))), art.width[key] / 2, "track")
            )
    for key, shape in rear.items():
        features.append(
            (
                NAMES[pins[key][-1]],
                7,
                shape,
                0,
                "ball" if key[0] == "U201" else "resistor",
            )
        )
    gaps = {name: {} for name in CHANNEL}
    for (n, i, p, r, k), (o, j, q, t, h) in combinations(features, 2):
        if n == o or i != j:
            continue
        gap = p.distance(q) - r - t
        need = (
            max(
                [2 * radius for typ, radius in ((k, r), (h, t)) if typ == "track"]
                or [0.11]
            )
            * 2
        )
        if "ball" in (k, h):
            metric = "ball"
            limit = 0.0762
        elif "resistor" in (k, h):
            metric = "resistor"
            limit = 0.12
        else:
            metric = {0: "front", 2: "inner", 7: "rear"}[i]
            limit = need
        check(
            gap + 1e-6 >= limit,
            f"{n} to {o} {metric} gap {gap:.5f} mm below {limit:.5f}",
        )
        for name in (n, o):
            gaps[name][metric] = min(gap, gaps[name].get(metric, float("inf")))
    return gaps


def references(folder, layers):
    planes = {i: plane(layers[i].read_text(), mixed=i in (2, 3)) for i in (1, 2, 3, 6)}
    a, b = (ground_vias(layers[i].read_text()) for i in (1, 6))
    check(a == b, "Missing return via land")
    drills = set().union(
        *(copper.read_drills(folder, d) for d in (0.15, 0.20, 0.25, 0.30))
    )
    # The independent full plane test also checks the drill diameter.
    for pt in a:
        copper.check_drill(pt, drills)
    returns = [Point(mm(p)) for p in a]
    for region in get_parts(planes[2]):
        check(
            sum(region.covers(p) for p in returns) >= 2,
            "Isolated or singly stitched guard",
        )
    return planes, returns


def check_reference(planes, returns, inner, name):
    """Project the full middle width, exempting local antipads only."""
    a, b = get_parts(inner.boundary)
    keep = inner.boundary.buffer(0.425)
    signal = inner.buffer(0.055) - keep
    for i in (1, 3):
        check((signal - planes[i]).area < 1e-8, f"Void in In{i} under {name}")
    if name == "CLK":
        for d in (-0.26, 0.26):
            guard = offset_curve(inner, d) - keep
            check(
                guard.length > inner.length - 1.2 and (guard - planes[2]).length < 1e-5,
                "Break in clock guard",
            )
    nearby = [min(v.distance(p) for p in returns) for v in (a, b)]
    check(max(nearby) < 1.20, f"Check {name} return stitch")
    return nearby


def inspect(folder):
    files, z = copper.read_job(folder)
    art = copper.Artwork()
    graph, pins, edges = copper.plot_graph(
        folder, art, select=lambda n: n if n in NAMES else ""
    )
    check(all(len(adj) <= 2 for adj in graph.values()), "Branched SDIO signal")
    check(len(pins) == 20, "Check terminals")
    read = set()
    rows = []
    for name, (pin, ball, shunt, module) in CHANNEL.items():
        net = PREFIX + name

        def terminal(ref, number, expected):
            key = (ref, number)
            check(key in pins, f"Missing {ref}.{number}")
            q = pins[key]
            check(
                q[2:] == (0 if ref == "U701" else 7, expected),
                f"Check {ref}.{number} signal",
            )
            return q

        a = terminal("U701", pin, net)
        pull = terminal(shunt, "2", net)
        b = terminal("U201", ball, SOURCE if name == "CLK" else net)
        first = terminal("R208", "1", net) if name == "CLK" else b
        path = copper.walk(graph, a, first)
        check(
            pull in {v for _, v, k in path[:-1]} and len(graph[pull]) == 2,
            f"{shunt} is off path",
        )
        sections = [path]
        resistor = 0.0
        if name == "CLK":
            start = terminal("R208", "2", SOURCE)
            sections.append(copper.walk(graph, start, b))
            resistor = dist(mm(start), mm(first))
            check(abs(resistor - 0.64) < 1e-5, "R208 pad span")
        lengths = {0: 0.0, 2: 0.0, 7: 0.0}
        narrow = via = time = cap = 0.0
        changes = []
        mid = []
        for path in sections:
            points = [v for v, _, _ in path] + [path[-1][1]]
            check(
                max(
                    (bend(i, j, k) for i, j, k in zip(points, points[1:], points[2:])),
                    default=0,
                )
                < 45.01,
                f"Sharp turn on {name}",
            )
            for u, v, key in path:
                check(key not in read, "Repeated SDIO path")
                read.add(key)
                kind, length = edges[key]
                if kind == "via_mm":
                    changes.append((u[2], v[2]))
                    via += length
                    continue
                w = art.width[key]
                layer = u[2]
                check(
                    layer in lengths and (w == 0.11 or layer == 7 and w == 0.0762),
                    f"Check {name} width or layer",
                )
                if layer == 2:
                    mid.append((mm(u), mm(v)))
                if w == 0.0762:
                    narrow += length
                lengths[layer] += length
                ohm, ps = delay(layer == 2, w)
                time += length * ps
                cap += length * ps / ohm
        check(changes == [(0, 2), (2, 7)], f"Check {name} signal vias")
        center = LineString([pair[0] for pair in mid] + [mid[-1][1]])
        check(
            center.is_simple and abs(center.length - lengths[2]) < 1e-6,
            f"Check inner path {name}",
        )
        check(narrow < 2.5, f"Long BGA neck on {name}")
        pcb = sum(lengths.values()) + resistor + via
        check(pcb < 52.5 and pcb + module < 63.5, f"Long {name} route")
        time += (
            via * delay(True, 0.11)[1] + resistor * delay(False, 0.11)[1] + module * 6.3
        )
        rows.append(
            dict(
                signal=name,
                module_pin=pin,
                ball=ball,
                shunt=shunt,
                front_mm=lengths[0],
                in2_mm=lengths[2],
                rear_mm=lengths[7],
                neck_in_rear_mm=narrow,
                vias=len(changes),
                via_mm=via,
                resistor_mm=resistor,
                pcb_mm=pcb,
                module_mm=module,
                total_mm=pcb + module,
                flight_est_ps=time,
                carrier_tracks_pf=cap,
                inner=center,
            )
        )
    check(read == edges.keys(), "Untraced or disconnected SDIO copper")
    gaps = separation(art, edges, pins, pads(files[7].read_text(), pins))
    planes, returns = references(folder, files)
    for row in rows:
        name = row["signal"]
        row["radio_gnd_mm"], row["soc_gnd_mm"] = check_reference(
            planes, returns, row.pop("inner"), name
        )
        for k in ("front", "inner", "rear", "resistor", "ball"):
            row[k + "_gap_mm"] = gaps[name][k]
    for field in ("pcb_mm", "total_mm"):
        values = [r[field] for r in rows]
        check(max(values) - min(values) < 2.5, "SDIO spread")
    return [
        {k: round(v, 6) if isinstance(v, float) else v for k, v in r.items()}
        for r in rows
    ]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    rows = inspect(parser.parse_args().folder)
    writer = csv.DictWriter(sys.stdout, list(rows[0]), lineterminator="\n")
    writer.writeheader()
    writer.writerows(rows)


if __name__ == "__main__":
    main()
