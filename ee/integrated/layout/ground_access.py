"""Measure access to ground barrels along the two outer copper layers.

For D3-01 KiCad 10 positive X2 and plated drills. This is a geometry screen
for narrow, single-ended fingers of ground and for large areas between keys.
It cannot predict the impedance or the path taken by a signal's return.
"""

import argparse
import csv
from pathlib import Path
import re
import sys

import numpy as np
from PIL import Image, ImageDraw
import shapely as sh
from shapely.affinity import rotate, translate

from verify_pairs import copper

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "assembly"))
from stencil import read_drills, aperture

check = copper.require
# Raster includes a clear border. PCB coordinates are right and down.
PPM = 50
LEFT, TOP, RIGHT, BOTTOM = 27, 24, 124, 183
NO_PATH = 65535


def contours(header):
    shapes = {}
    for name, count, coords in re.findall(
        r"%AM(FreePoly\d+)\*\s*4,1,(\d+),([^*]+),\$1\*%", header, re.S
    ):
        xy = [float(x) for x in coords.split(",")]
        check(
            len(xy) == (int(count) + 1) * 2 and xy[:2] == xy[-2:],
            "Unexpected polygon macro",
        )
        shapes[name] = sh.Polygon(zip(xy[::2], xy[1::2])).buffer(0)
    result = {}
    for tool, kind, args in re.findall(r"%ADD(\d+)(\w+),([^*]+)\*%", header):
        if kind in shapes:
            outline = rotate(shapes[kind], float(args), origin=(0, 0))
        else:
            outline = aperture(kind, args)
        result[tool] = (outline, float(args) / 2 if kind == "C" else None)
    return result


def features(text, side, select=lambda net: True):
    """Yield net, geometry and flash status before drilling. Gerber uses Y up."""
    check(
        "%MOMM*%" in text
        and "%FSLAX46Y46*%" in text
        and "%LPC" not in text
        and "%TF.FilePolarity,Positive*%" in text
        and f"%TF.FileFunction,Copper,L{side}," in text,
        "Unexpected polarity, format, units or layer",
    )
    header, body = text.split("G04 APERTURE END LIST*")
    shapes = contours(header)
    ring = old = net = tool = None
    for line in body.splitlines():
        cmd = line.strip()
        if cmd.startswith("%TO.N,"):
            net = cmd[6:-2]
        elif cmd.startswith("%TD*"):
            net = None
        elif m := re.fullmatch(r"D(\d+)\*", cmd):
            tool = m[1]
        elif cmd == "G36*":
            check(ring is None, "Nested region")
            ring = []
        elif cmd == "G37*":
            check(ring and len(ring) >= 4 and ring[0] == ring[-1], "Unclosed region")
            if select(net):
                # KiCad joins holes to the boundary with overlapping cuts.
                yield net, sh.Polygon(ring).buffer(0), False
            ring = None
        elif m := copper.XY.fullmatch(cmd):
            pt = (int(m[1]) * 1e-6, int(m[2]) * 1e-6)
            if ring is not None:
                check(m[3] == ("1" if ring else "2"), "Unexpected region interpolation")
                ring.append(pt)
            elif m[3] != "2" and select(net):
                shape, r = shapes[tool]
                if m[3] == "3":
                    check(not shape.is_empty, "Zero-width copper aperture")
                    yield net, translate(shape, *pt), True
                else:
                    check(r and old, "Unsupported stroke")
                    yield net, sh.LineString((old, pt)).buffer(r, quad_segs=32), False
            old = pt
        elif cmd and not cmd.startswith(("%", "G04")) and cmd not in ("G01*", "M02*"):
            raise ValueError(f"Unexpected plot command {cmd}")
    check(ring is None, "Unclosed region")


def ground(text, side):
    """Return all continuous ground copper before drilling."""
    polys = [p for _, p, _ in features(text, side, lambda net: net == "GND")]
    check(polys, "Missing ground layer")
    return sh.union_all(polys)


def connections(area, drills):
    """Find plated barrels through the ground polygon on this face."""
    lands = list(sh.get_parts(area))
    # Take the centroid of the slot as well as of the circular drills.
    holes = [g for g, plated, _, _ in drills if plated]
    tree = sh.STRtree([g.centroid for g in holes])
    hits = set()
    for part in lands:
        ids = tree.query(part, predicate="contains")
        check(len(ids) > 0, f"No ground barrel in copper with bounds {part.bounds}")
        hits.update(ids)
    return len(lands), [holes[i] for i in sorted(hits)]


def raster(area, drills, barrels):
    im = Image.new("L", ((RIGHT - LEFT) * PPM, (BOTTOM - TOP) * PPM))

    def points(ring):
        return [
            (round((x - LEFT) * PPM), round((-y - TOP) * PPM)) for x, y in ring.coords
        ]

    def draw(g, value):
        for poly in sh.get_parts(g):
            pen.polygon(points(poly.exterior), fill=value)
            for interior in poly.interiors:
                pen.polygon(points(interior), fill=0)

    check(
        sh.box(LEFT + 0.1, -BOTTOM + 0.1, RIGHT - 0.1, -TOP - 0.1).covers(area),
        "Copper outside the raster",
    )
    pen = ImageDraw.Draw(im)
    for p in sorted(sh.get_parts(area), key=lambda g: -g.envelope.area):
        draw(p, 1)
    for g, *_ in drills:
        draw(g, 0)
    plane = np.array(im)
    # Two raster steps enclose each wall to allow for digitisation of the hole.
    im = Image.new("L", im.size)
    pen = ImageDraw.Draw(im)
    for p in barrels:
        draw(p.buffer(1.9 / PPM), 1)
    plane[(plane > 0) & (np.asarray(im) > 0)] = 2
    return plane


def shortest(plane):
    """Multi-source relaxation on a 16-neighbour grid in 1/10-pixel units.

    Axial, diagonal and 2:1 steps cost 10, 14 and 22 respectively.
    Diagonal jumps across a slot are blocked. Cost 1 marks the source.
    Zero is outside ground. Leave a three-pixel clear border.
    """
    check(plane.ndim == 2 and np.all(plane <= 2), "Invalid ground raster")
    width = plane.shape[1]
    check(
        not (
            plane[:3].any()
            or plane[-3:].any()
            or plane[:, :3].any()
            or plane[:, -3:].any()
        ),
        "Missing clear border",
    )
    q = np.where(plane.ravel() > 0, np.uint16(NO_PATH), np.uint16(0))
    active = np.flatnonzero(plane.ravel() == 2).astype(np.int32)
    check(active.size > 0, "Missing ground sources")
    q[active] = 1
    # Settle one distance band at a time. Its width is the cheapest step,
    # so a move from this band cannot improve a point inside it.
    bands = {0: [active]}
    while bands:
        band = min(bands)
        active = np.unique(np.concatenate(bands.pop(band)))
        active = active[q[active] >= band * 10]
        if not active.size:
            continue
        cost = q[active].astype(np.int32)

        def step(offset, weight, allow=True):
            dst = active + offset
            new_cost = cost + weight
            take = (q[dst] > new_cost) & allow
            if not take.any():
                return
            idx = dst[take]
            amounts = new_cost[take]
            q[idx] = amounts
            # A step touches at most two adjacent bands.
            lo = band + weight // 10
            first = amounts < 10 * (lo + 1)
            if first.any():
                bands.setdefault(lo, []).append(idx[first])
            if not first.all():
                bands.setdefault(lo + 1, []).append(idx[~first])

        for dx in (-1, 1):
            step(dx, 10)
            step(dx * width, 10)
            a = q[active + dx] > 0
            for dy in (-width, width):
                b = q[active + dy] > 0
                c = q[active + dx + dy] > 0
                step(dx + dy, 14, a | b)
                step(2 * dx + dy, 22, a & c)
                step(dx + 2 * dy, 22, b & c)
    check(
        not np.any(q == NO_PATH),
        "Ground raster has isolated or unreachable cells. Review resolution and copper.",
    )
    return q.reshape(plane.shape)


def inspect(folder):
    files, _ = copper.read_job(folder)
    drills = read_drills(folder)
    for i in (0, 7):
        area = ground(files[i].read_text(), i + 1)
        regions, holes = connections(area, drills)
        yield i, regions, len(holes), shortest(raster(area, drills, holes))


def measurements(fields):
    for idx, regions, holes, w in fields:
        areas = [
            ("Full face", (LEFT, TOP, RIGHT, BOTTOM)),
            ("Keyboard end", (30, 112, 120, 180)),
        ]
        if idx == 0:
            areas.append(("Near DQ8", (79.9, 39, 83.5, 49.9)))
        else:
            areas.append(("Near DSI", (61, 61.8, 72, 70.2)))
        for label, (x, y, u, v) in areas:
            a, b, c, d = [
                round(m * PPM) for m in (x - LEFT, y - TOP, u - LEFT, v - TOP)
            ]
            crop = w[b:d, a:c]
            j, i = np.unravel_index(crop.argmax(), crop.shape)
            yield dict(
                layer="F.Cu" if idx == 0 else "B.Cu",
                area=label,
                face_regions=regions,
                face_barrels=holes,
                longest_mm=round((int(crop[j, i]) - 1) / (10 * PPM), 2),
                x_mm=round(LEFT + (a + int(i)) / PPM, 2),
                y_mm=round(TOP + (b + int(j)) / PPM, 2),
            )


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("folder", type=Path)
    rows = list(measurements(inspect(cli.parse_args().folder)))
    writer = csv.DictWriter(sys.stdout, rows[0], lineterminator="\n")
    writer.writeheader()
    writer.writerows(rows)


if __name__ == "__main__":
    main()
