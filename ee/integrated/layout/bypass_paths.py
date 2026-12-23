"""Measure bypass land access on the D3-02 front and rear X2 artwork.

Coordinates are mm in board view. Measure pad centre to first supply
barrel or same-layer destination land, and ground pad centre to a barrel.
The result checks surface access only. It does not give the loop length
or electromagnetic impedance. See decoupling-review.md.
"""

import argparse
from collections import defaultdict
import csv
import heapq
import math
from pathlib import Path
import sys

import numpy as np
import shapely as sh
from ground_access import copper, features, read_drills

check = copper.require

# Reference groups taken from the schematic. Include the regulators'
# local inductors where the capacitors sit on a switching stage output.
GROUPS = {
    "U1": [7, 8, 9, 10, 11],
    "U102": [123],
    "U922": [921],
    "U923": [925],
    "U201": [
        *range(201, 213),
        *range(220, 227),
        *range(230, 236),
        *range(240, 246),
        *range(254, 258),
        *range(262, 282),
        283,
        284,
        303,
        304,
        309,
        319,
        320,
        321,
    ],
    "J301": [301, 302, *range(305, 309), *range(311, 319), 334, 335],
    "U302": [323],
    "L301": [310, 324, 325],
    "U303": [*range(326, 331), 332, 333],
    "R346": [331],
    "R347": [336],
    "U304": [337],
    "U305": [345],
    "U306": [346],
    "U501": [
        501,
        502,
        *range(506, 510),
        *range(511, 514),
        520,
        521,
        522,
        525,
        526,
        528,
        531,
        532,
        533,
        534,
        535,
        553,
    ],
    "U502": [540, 541, 542, 549, 550, 551, 552],
    "L501": [514],
    "L502": [515, 517],
    "L503": [516],
    "L504": [503, 504, 505],
    "L505": [544],
    "L506": [543],
    "L507": [545],
    "J801": [401, 402, 804],
    "U802": [803],
    "U801": [801],
    "D801": [802],  # Rectifier cathode carries LED current. U801.5 senses OVP.
    "U15": [32],
    "D13": [44],
}


def pins(text, layer):
    pin = net = None
    for line in text.split("G04 APERTURE END LIST*", 1)[1].splitlines():
        line = line.strip()
        if line.startswith("%TD*"):
            net = pin = None
        elif line.startswith("%TO.N,"):
            net = line[6:-2]
        elif m := copper.PINS.match(line):
            pin = m.groups()
        elif line.startswith("%TO.C,"):
            pin = None
        elif (m := copper.XY.fullmatch(line)) and pin and m[3] == "3" and net:
            yield pin, (net, layer, (int(m[1]) * 1e-6, int(m[2]) * 1e-6))


def walk(area, origin, targets):
    """Find a short centre path within a nominal copper patch.

    Exclude a 35 µm border. For bends, use corners of a 42 µm inset
    with 4 µm simplification. Recheck every straight segment against
    the first inset. Dijkstra finds the shortest path on this finite
    visibility graph. Terminate at the first accessible plated centre
    or an allowed land. Drilling takes place after this measurement.
    """
    p = sh.Point(origin)
    for radius in [1.5, 3.0, 6.0, 12.0]:
        window = sh.box(
            origin[0] - radius - 0.1,
            origin[1] - radius - 0.1,
            origin[0] + radius + 0.1,
            origin[1] + radius + 0.1,
        )
        local = area.intersection(window)
        inset = local.buffer(-0.035, quad_segs=12)
        choices = [g for g in sh.get_parts(inset) if g.contains(p)]
        check(len(choices) == 1, f"Missing land at {origin}")
        region = choices[0]
        sh.prepare(region)
        goals = [
            q
            for q in targets
            if math.dist(q, origin) <= radius and region.covers(sh.Point(q))
        ]
        if not goals:
            continue
        q = min(goals, key=lambda a: math.dist(a, origin))
        if region.covers(sh.LineString([origin, q])):
            return math.dist(origin, q), q
        corners = sh.get_coordinates(local.buffer(-0.042, quad_segs=4).simplify(0.004))
        vertices = np.unique(corners[sh.contains_xy(region, *corners.T)], axis=0)
        pts = np.concatenate(([origin], goals, vertices))
        best = np.full(len(pts), np.inf)
        best[0] = 0.0
        queue = [(0.0, 0)]
        while queue:
            cost, i = heapq.heappop(queue)
            if cost > best[i]:
                continue
            if 1 <= i <= len(goals):
                return cost, goals[i - 1]
            delta = pts - pts[i]
            new = cost + np.hypot(*delta.T)
            candidates = np.flatnonzero((new < best - 1.0e-10) & (new <= radius))
            if not candidates.size:
                continue
            lines = np.empty((len(candidates), 2, 2))
            lines[:, 0] = pts[i]
            lines[:, 1] = pts[candidates]
            for k in candidates[sh.covers(region, sh.linestrings(lines))]:
                best[k] = new[k]
                heapq.heappush(queue, (new[k], k))
    raise ValueError(f"No surface copper path from {origin}")


def path(area, origin, targets):
    length, end = walk(area, origin, targets)
    return targets[end], round(end[0], 5), round(-end[1], 5), round(float(length), 4)


def measure(folder):
    files, _ = copper.read_job(folder)
    plots = {i: files[i].read_text() for i in (0, 7)}
    pads = defaultdict(dict)
    for i, text in plots.items():
        for (r, k), value in pins(text, i):
            if r in GROUPS or r.startswith("C"):
                if k in pads[r] and pads[r][k] != value:
                    check(
                        not r.startswith("C"), f"Duplicate capacitor terminal {r}.{k}"
                    )
                    continue
                pads[r][k] = value
    mapping = {f"C{n}": dev for dev, group in GROUPS.items() for n in group}
    check(len(mapping) == sum(map(len, GROUPS.values())), "Duplicate capacitor group")
    nets = {pads[r]["1"][0] for r in mapping} | {"GND"}
    drills = sh.points(
        [tuple(g.centroid.coords[0]) for g, h, *_ in read_drills(folder) if h]
    )
    areas = {}
    barrels = {}
    for i, text in plots.items():
        copper_by_net = defaultdict(list)
        for n, g, _ in features(text, i + 1, lambda n: n in nets):
            copper_by_net[n].append(g)
        for n, geoms in copper_by_net.items():
            merged = sh.union_all(geoms)
            sh.prepare(merged)
            areas[i, n] = merged
            barrels[i, n] = {
                tuple(d.coords[0]): "via" for d in drills[sh.contains(merged, drills)]
            }
    for ref, dev in sorted(mapping.items()):
        n, layer, plus = pads[ref]["1"]
        gn, gl, minus = pads[ref]["2"]
        check(n and n != "GND" and gn == "GND" and layer == gl, f"{ref} shunt changed")
        matches = [
            (math.dist(q, plus), k, q, face)
            for k, (net, face, q) in pads[dev].items()
            if net == n
        ]
        check(matches, f"{ref} no shared supply with {dev}")
        separation, pin, _, _ = min(matches)
        ends = dict(barrels[layer, n])
        ends.update({q: dev + "." + k for _, k, q, face in matches if face == layer})
        entry, x, y, positive = path(areas[layer, n], plus, ends)
        _, gx, gy, negative = path(areas[layer, gn], minus, barrels[layer, gn])
        yield dict(
            capacitor=ref,
            rail=n,
            face="B" if layer else "F",
            nearest=dev + "." + pin,
            projected_mm=round(separation, 4),
            feed=entry,
            feed_x=x,
            feed_y=y,
            feed_mm=positive,
            ground_x=gx,
            ground_y=gy,
            ground_mm=negative,
        )


def write(folder, stream):
    rows = list(measure(folder))
    out = csv.DictWriter(stream, fieldnames=list(rows[0]), lineterminator="\n")
    out.writeheader()
    out.writerows(rows)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("artwork", type=Path)
    write(p.parse_args().artwork, sys.stdout)
