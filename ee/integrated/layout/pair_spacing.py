"""Locate narrow spaces between routed USB or DSI pairs and other conductors.

KiCad 10 positive X2 copper only. This separate routing review considers round
traces and via lands on all eight layers. Exclude ground, poured regions,
component pads, and the partner trace. Report narrow intervals including
those at U201. No waiver is inferred from location. Requires Shapely 2.
"""

import argparse
import math
from collections import defaultdict
import csv
from dataclasses import dataclass
from pathlib import Path
import re
import sys
from shapely import Point, LineString, STRtree
from verify_pairs import copper, orientations


@dataclass
class Feature:
    net: str
    shape: Point | LineString
    radius: float
    via: bool = False


def collect(text, layer, *, include_ground=False):
    check = copper.require
    check(
        "%FSLAX46Y46*%" in text
        and "%MOMM*%" in text
        and "%LPC" not in text
        and f"%TF.FileFunction,Copper,L{layer + 1}," in text
        and "%TF.FilePolarity,Positive*%" in text,
        "Unsupported precision, units, layer or polarity",
    )
    tools = {
        k: (role, float(d) / 2)
        for role, k, d in re.findall(
            r"%TA.AperFunction,(ViaPad|Conductor)\*%\s*%ADD(\d+)C,([.\d]+)\*%", text
        )
    }
    check(
        tools and any(v[0] == "ViaPad" for v in tools.values()),
        "Expected annotated copper tools",
    )
    in_region = False
    last = tool = net = None
    for row in text.split("G04 APERTURE END LIST*", 1)[1].splitlines():
        s = row.strip()
        if s.startswith("%TO.N,"):
            net = s[6:-2]
        elif s.startswith("%TD*"):
            net = None
        elif s == "G36*":
            in_region = True
        elif s == "G37*":
            in_region = False
        elif m := re.fullmatch(r"D(\d+)\*", s):
            tool = m[1]
        elif m := copper.XY.fullmatch(s):
            pt = (int(m[1]) * 1e-6, -int(m[2]) * 1e-6)
            if not in_region and net and (include_ground or net != "GND"):
                if m[3] == "1":
                    check(
                        last and tool in tools and tools[tool][0] == "Conductor",
                        f"Unhandled stroke on {net}",
                    )
                    yield Feature(net, LineString((last, pt)), tools[tool][1])
                if m[3] == "3" and tool in tools and tools[tool][0] == "ViaPad":
                    yield Feature(net, Point(pt), tools[tool][1], True)
            last = pt
        elif s and not s.startswith(("%", "G04")) and s not in ("G01*", "M02*"):
            raise ValueError(f"Unsupported X2 command {s}")
    check(not in_region, "Unclosed copper region")


def clashes(items, partners):
    """Yield each feature on a reviewed net and its nearby conductors."""
    tree = STRtree([f.shape for f in items])
    max_r = max(f.radius for f in items)
    for a in items:
        if a.net not in partners:
            continue
        others = []
        for j in tree.query(
            a.shape, predicate="dwithin", distance=2.0 + a.radius + max_r
        ):
            b = items[j]
            if b.net in (a.net, partners[a.net]):
                continue
            gap = a.shape.distance(b.shape) - a.radius - b.radius
            others.append((gap, b))
        yield a, others


def intervals(line, other, radius):
    """Clip a trace to a disk or a round-ended trace. Return mm along line.

    Each round-ended trace is the union of two disks and a rectangle.
    The line is parameterized by distance from its start. Keeping these
    intervals in 1D avoids counting nearly coincident diagonal clips twice.
    """
    (x, y), (ex, ey) = line.coords
    length = math.hypot(ex - x, ey - y)
    if length <= 0 or radius <= 0:
        raise ValueError("Expected positive trace length and search radius")
    ux, uy = (ex - x) / length, (ey - y) / length

    for cx, cy in other.coords:
        dx, dy = cx - x, cy - y
        t = dx * ux + dy * uy
        r2 = radius**2 - (dx * uy - dy * ux) ** 2
        if r2 > 0:
            w = math.sqrt(r2)
            lo, hi = max(0, t - w), min(length, t + w)
            if hi > lo:
                yield lo, hi
    if isinstance(other, Point):
        return
    (ax, ay), (bx, by) = other.coords
    size = math.hypot(bx - ax, by - ay)
    if size == 0:
        return
    vx, vy = (bx - ax) / size, (by - ay) / size
    # Clip along the neighbour and perpendicular to it.
    lo, hi = 0, length
    for a, b, left, right in ((vx, vy, 0, size), (-vy, vx, -radius, radius)):
        offset = (x - ax) * a + (y - ay) * b
        speed = ux * a + uy * b
        if abs(speed) < 1e-12:
            if not left <= offset <= right:
                return
        else:
            t1, t2 = sorted(((left - offset) / speed, (right - offset) / speed))
            lo, hi = max(lo, t1), min(hi, t2)
    if hi > lo:
        yield lo, hi


def merged(spans):
    """Coalesce nested, overlapping and adjacent intervals on a stroke."""
    out = []
    for lo, hi in sorted(spans):
        if out and lo <= out[-1][1] + 1e-10:
            out[-1] = (out[-1][0], max(hi, out[-1][1]))
        else:
            out.append((lo, hi))
    return out


def measure(folder, locations=None):
    pairs = {
        a[0]: b[0] for _, (p, n) in orientations() for a, b in zip(p, n, strict=True)
    }
    pairs.update({b: a for a, b in pairs.items()})
    layers, _ = copper.read_job(folder)
    total = defaultdict(float)
    narrow = defaultdict(float)
    tight = defaultdict(set)
    closest = {}
    via = {}

    def limit(n):
        return 0.381 if n.startswith("/A523 Display DSI/") else 0.254

    for layer, source in layers.items():
        vec = list(collect(source.read_text(), layer))
        for a, others in clashes(vec, pairs):
            n = a.net
            total[n] += a.shape.length
            pieces = []
            for gap, b in others:
                kind = via if a.via or b.via else closest
                rec = (gap, b.net, layer)
                if n not in kind or rec < kind[n]:
                    kind[n] = rec
                if gap >= limit(n) - 1.0e-7:
                    continue
                tight[n].add(b.net)
                if not a.via:
                    # On a given stroke, count overlapping intervals only once.
                    radius = limit(n) + a.radius + b.radius
                    pieces.extend(intervals(a.shape, b.shape, radius))
            for lo, hi in merged(pieces):
                narrow[n] += hi - lo
                if locations is not None:
                    locations.append(
                        (n, layer, a.shape.interpolate(lo), a.shape.interpolate(hi))
                    )
    copper.require(
        set(total) == set(pairs) and min(total.values()) > 0,
        "Missing paired conductors",
    )

    def num(x):
        return round(x, 5)

    def field(d, n):
        return num(d[n][0]) if n in d and d[n][0] <= 2 else ">2"

    for n in sorted(pairs):
        yield dict(
            net=n,
            route_mm=num(total[n]),
            target_mm=limit(n),
            trace_min_mm=field(closest, n),
            via_min_mm=field(via, n),
            trace_below_target_mm=num(narrow[n]),
            neighbours_below_target=" | ".join(sorted(tight[n])),
        )


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("folder", type=Path)
    data = list(measure(p.parse_args().folder))
    w = csv.DictWriter(sys.stdout, data[0], lineterminator="\n")
    w.writeheader()
    w.writerows(data)


if __name__ == "__main__":
    main()
