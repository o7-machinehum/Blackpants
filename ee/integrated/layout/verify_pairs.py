"""Measure the D3-02 USB and display pairs from unedited X2 and PTH plots.

Lengths use pad centres. Count each signal via and include its copper
centre to centre span separately. Exclude the internal path through the
ESD devices. Both orientations of the USB-C connector are evaluated.
For J101, also report unused PCB branches from the active path to the
opposite data pads. Length inside the receptacle is excluded.
"""

import argparse
import csv
from dataclasses import dataclass
import math
from pathlib import Path
import re
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "DDR3L"))
import verify_copper as copper


# Each section has a net and the reference and pin at its two ends.
def orientations():
    for offset in "AB":
        pair = []
        for pin, ball, esd_in, esd_out, sign, suffix in [
            (6, "A18", 3, 4, "+", "P"),
            (7, "B18", 1, 6, "-", "M"),
        ]:
            pair.append(
                [
                    (
                        f"/A523 USB PHY/USB0.D{suffix}",
                        f"U201.{ball}",
                        f"U101.{esd_out}",
                    ),
                    (
                        f"Net-(J101-D{sign}-PadA{pin})",
                        f"U101.{esd_in}",
                        f"J101.{offset}{pin}",
                    ),
                ]
            )
        yield f"USB-C {offset}", pair
    yield (
        "USB host",
        [
            [("/A523 USB PHY/USB_HOST.DP", "U201.D20", "U3.31")],
            [("/A523 USB PHY/USB_HOST.DM", "U201.E20", "U3.30")],
        ],
    )
    for name, number, hub, esd in [("J4", 1, 2, "U6"), ("J5", 2, 7, "U5")]:
        yield (
            name,
            [
                [
                    (f"/USB Hub/USB{number}.D+", f"U3.{hub}", f"{esd}.1"),
                    (f"Net-({name}-D+)", f"{esd}.6", f"{name}.3"),
                ],
                [
                    (f"/USB Hub/USB{number}.D-", f"U3.{hub - 1}", f"{esd}.3"),
                    (f"Net-({name}-D-)", f"{esd}.4", f"{name}.2"),
                ],
            ],
        )
    yield "STM32", [[("/USB3.D+", "U3.4", "U1.33")], [("/USB3.D-", "U3.3", "U1.32")]]
    for signal, n, pin in [("CK", 26, 11), ("D0", 24, 17), ("D1", 25, 14)]:
        yield (
            f"DSI {signal}",
            [
                [(f"/A523 Display DSI/DSI.{signal}P", f"U201.A{n}", f"J801.{pin}")],
                [(f"/A523 Display DSI/DSI.{signal}N", f"U201.B{n}", f"J801.{pin + 1}")],
            ],
        )


def ground_vias(source):
    tools = set(re.findall(r"%TA\.AperFunction,ViaPad\*%\s+%ADD(\d+)C,", source))
    net = tool = ""
    points = set()
    for line in source.split("G04 APERTURE END LIST*", 1)[1].splitlines():
        if line.startswith("%TO.N,"):
            net = line[6:-2]
        elif line.startswith("%TD*"):
            net = ""
        elif m := re.fullmatch(r"D(\d+)\*", line):
            tool = m[1]
        elif (
            net == "GND"
            and tool in tools
            and (m := copper.XY.fullmatch(line))
            and m[3] == "3"
        ):
            points.add((int(m[1]), int(m[2])))
    copper.require(points, "No GND via lands found")
    return points


def bend(a, b, c):
    if any(q[2] != b[2] for q in (a, c)):
        return 0.0
    p, q = ((v[0] - b[0], v[1] - b[1]) for v in (a, c))
    dot = p[0] * q[0] + p[1] * q[1]
    cross = p[0] * q[1] - p[1] * q[0]
    return math.degrees(math.atan2(abs(cross), -dot))


@dataclass
class Length:
    planar: float = 0.0
    height: float = 0.0
    vias: int = 0
    return_mm: float = 0.0
    max_angle: float = 0.0


def inspect(folder):
    target = {n for _, pair in orientations() for path in pair for n, a, b in path}
    art = copper.Artwork()
    graph, pins, edges = copper.plot_graph(
        folder,
        art,
        select=lambda name: name if name in target else "",
        drill_size=lambda net: 0.20 if net.startswith("/A523 USB PHY/") else 0.15,
    )
    layers, _ = copper.read_job(folder)
    gnd = ground_vias(layers[1].read_text()) & ground_vias(layers[6].read_text())
    copper.require(gnd, "No GND stitch shared between the two reference layers")
    used = set()
    terminals = set()

    def pin(net, k):
        ref = tuple(k.split("."))
        p = pins.get(ref)
        copper.require(p and p[3] == net, f"Missing or swapped {k} on {net}")
        terminals.add(ref)
        return p

    def unused(steps):
        """Walk each J101 bridge, then subtract its part in the active path."""
        net, start, selected = steps[-1]
        number = selected[-1]
        a, b = (pin(net, f"J101.{letter}{number}") for letter in "AB")
        bridge = copper.walk(graph, a, b)
        path = copper.walk(graph, pin(net, start), pin(net, selected))
        active = {key for _, _, key in path}
        # TI TUSB322I section on USB Type-C layout. Use
        # the whole link for the 3.5 mm limit in either orientation.
        copper.require(
            all(u[2] == v[2] == 7 for u, v, _ in bridge),
            "Unexpected layer on a USB-C bridge",
        )
        distance = sum(edges[key][1] for _, _, key in bridge)
        copper.require(distance <= 3.5, f"J101 data link too long on {net}")
        return round(sum(edges[key][1] for _, _, key in bridge if key not in active), 6)

    def length(steps):
        t = Length()
        for net, first, last in steps:
            start = pin(net, first)
            end = pin(net, last)
            path = copper.walk(graph, start, end)
            nodes = [start] + [v for _, v, _ in path]
            for a, b, c in zip(nodes, nodes[1:], nodes[2:]):
                # Include the turns onto the shared leg of the USB-C Y.
                t.max_angle = max(t.max_angle, bend(a, b, c))
            for a, b, k in path:
                used.add(k)
                kind, d = edges[k]
                if kind == "via_mm":
                    copper.require(
                        {a[2], b[2]} == {0, 7}, f"Unexpected transition on {net}"
                    )
                    t.vias += 1
                    t.height += d
                    ret = min(math.dist(a[:2], loc) for loc in gnd) / copper.MILLION
                    t.return_mm = max(t.return_mm, ret)
                else:
                    copper.require(a[2] in (0, 7), f"Unexpected inner route on {net}")
                    t.planar += d
        return t

    rows = []
    group = []
    for name, legs in orientations():
        dp_unused, dm_unused = (
            map(unused, legs) if name.startswith("USB-C") else ("", "")
        )
        p, n = map(length, legs)
        delta = p.planar - n.planar
        dsi = name.startswith("DSI")
        skew_limit = (10 if dsi else 50) * 0.0254
        copper.require(
            p.vias == n.vias and p.vias <= 2 and math.isclose(p.height, n.height),
            f"Unequal or excessive layer changes on {name}",
        )
        copper.require(
            abs(delta) < skew_limit, f"Excess within-pair mismatch on {name}"
        )
        if dsi:
            group.extend([p.planar + p.height, n.planar + n.height])
        else:
            copper.require(
                max(p.planar, n.planar) + p.height <= 152.4,
                f"Excess USB trace length on {name}",
            )
        # Regression limits for this specific layout.
        angle = max(p.max_angle, n.max_angle)
        ground = max(p.return_mm, n.return_mm)
        copper.require(angle < 45.01, f"Check corner on {name}")
        copper.require(ground < 1.0, f"Check return transition on {name}")
        rows.append(
            dict(
                pair=name,
                positive_mm=round(p.planar, 6),
                negative_mm=round(n.planar, 6),
                difference_mm=round(delta, 6) or 0.0,
                via_count_per_leg=p.vias,
                via_travel_mm_per_leg=round(p.height, 6),
                furthest_ground_via_mm=round(ground, 5) if p.vias else "",
                max_turn_deg=round(angle, 3),
                unused_dp_mm=dp_unused,
                unused_dm_mm=dm_unused,
            )
        )
    copper.require(
        max(group) - min(group) < 160 * 0.0254, "DSI inter-pair span exceeds 160 mil"
    )
    copper.require(used == set(edges), "Extra trace or unused via on interface net")
    copper.require(terminals == set(pins), "Unexpected pad on interface net")
    return rows


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("folder", type=Path)
    args = p.parse_args()
    rows = inspect(args.folder)
    w = csv.DictWriter(sys.stdout, fieldnames=list(rows[0]), lineterminator="\n")
    w.writeheader()
    w.writerows(rows)


if __name__ == "__main__":
    main()
