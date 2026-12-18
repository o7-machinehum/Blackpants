"""Review all U201 mask openings on the complete etched B.Cu image.

Input is the unmodified KiCad D3-01 X2 and metric drill job. Geometry uses
millimetres in Gerber coordinates. Areas include same-net pad exits, via
lands and fills. A registration and process screen still requires shop data.
"""

import argparse
import csv
from pathlib import Path
import sys
import shapely as sh
from ground_access import copper, features, read_drills
import processor

check = copper.require
RADIUS = processor.SIZES[processor.MASK] / 2
WINDOW = sh.box(53.2, -65.8, 76.8, -42.2)


def check_ground(area, points, barrels, erosion=0.0335):
    """Find plated holes connected to each centre within the local rear window.

    Erode boundaries before testing connectivity. The distance is Euclidean
    and cannot be used to estimate current path length or inductance.
    """
    pieces = sh.get_parts(area.buffer(-erosion, quad_segs=16))
    index = sh.STRtree(pieces)
    holes = sh.STRtree(barrels)
    lookup = {}
    for pin, p in points.items():
        matches = index.query(p, predicate="intersects")
        check(len(matches) == 1, f"U201.{pin} lost its ground path")
        connected = holes.query(pieces[matches[0]], predicate="intersects")
        check(len(connected), f"U201.{pin} has no local ground barrel")
        lookup[pin] = min(p.distance(barrels[i]) for i in connected)
    return lookup


def opening(pin, point, same, others):
    mask = point.buffer(RADIUS, quad_segs=128)
    gap = min(point.distance(u) for u in others) - RADIUS
    check(gap >= 0.036, f"U201.{pin} opening near unrelated copper, gap {gap:g} mm")
    wet = sh.union_all(same).intersection(mask)
    land = point.buffer(processor.SIZES[processor.COPPER] / 2, quad_segs=64)
    check(land.difference(wet).area < 1e-9, f"U201.{pin} land changed")
    gain = wet.area / land.area - 1
    check(gain <= 0.40, f"U201.{pin} excess exposed copper {100 * gain:.2f}%")
    return gap, gain


def inspect(folder):
    layers, _ = copper.read_job(folder)
    rear = layers[7].read_text()
    pins = processor.ball_positions()
    processor.inspect(rear, processor.COPPER, pins)
    processor.inspect(
        (folder / "blackpants-B_Mask.gbs").read_text(), processor.MASK, pins
    )
    drills = read_drills(folder)
    holes = sh.STRtree([g for g, *_ in drills])
    plated_centres = sh.STRtree(
        [g.centroid for g, plated, slot, _ in drills if plated and not slot]
    )
    local = [
        (net, p.intersection(WINDOW), flash)
        for net, p, flash in features(rear, 8)
        if WINDOW.intersects(p)
    ]
    tree = sh.STRtree([p for _, p, _ in local])
    lands = {}
    for net, q, flash in local:
        if not flash or q.is_empty:
            continue
        if abs(q.bounds[2] - q.bounds[0] - 0.27) > 1e-6:
            continue
        x, y = q.centroid.coords[0]
        key = round(x * 1e6), round(y * 1e6)
        check(key not in lands, "Repeated U201 land")
        lands[key] = net
    ground = sh.union_all([g for n, g, _ in local if n == "GND"])
    barrels = [
        q.centroid
        for q, plated, slot, size in drills
        if plated and not slot and ground.contains(q.centroid)
    ]
    gnd_balls = {}
    rows = []
    for pin, (_, xy) in pins.items():
        check(xy in lands, f"U201.{pin} missing")
        p = sh.Point(*[u / 1e6 for u in xy])
        n = lands[xy]
        check(n, f"U201.{pin} missing net")
        for radius in (0.75, min(3.5, p.distance(WINDOW.boundary))):
            near = tree.query(p, predicate="dwithin", distance=radius)
            other = [i for i in near if local[i][0] != n]
            if other:
                break
        check(other, f"U201.{pin} neighbourhood missing")
        same = []
        rings = 0
        for i in near:
            net, shape, flash = local[i]
            if net != n or p.distance(shape) > RADIUS:
                continue
            same.append(shape)
            if flash and not shape.contains(p):
                hits = plated_centres.query(
                    shape.centroid, predicate="dwithin", distance=0.001
                )
                check(len(hits) == 1, f"U201.{pin} overlaps another pad")
                rings += 1
        closest = min(other, key=lambda i: (p.distance(local[i][1]), local[i][0] or ""))
        nearest_net, nearest_shape, _ = local[closest]
        check(nearest_net, f"U201.{pin} unidentified nearby copper")
        gap, gain = opening(pin, p, same, [nearest_shape])
        g, _, slot, diameter = drills[holes.nearest(p)]
        check(not slot, f"U201.{pin} lies near a slot")
        drill = p.distance(g.centroid) - diameter / 2 - RADIUS
        check(drill >= 0.072, f"Drill clearance at U201.{pin}")
        if n == "GND":
            gnd_balls[pin] = p
        rows.append(
            dict(
                ball=pin,
                net=n,
                nearest_net=nearest_net,
                via_rings=rings,
                unrelated_um=round(gap * 1e3, 2),
                drill_um=round(drill * 1e3, 2),
                excess_pct=round(gain * 100, 2),
            )
        )
    check(len(gnd_balls) == 146, "U201 ground count")
    access = check_ground(ground, gnd_balls, barrels)
    for row in rows:
        dist = access.get(row["ball"])
        row["ground_barrel_mm"] = "" if dist is None else round(dist, 4)
    return rows


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("job", type=Path)
    rows = inspect(parser.parse_args().job)
    out = csv.DictWriter(sys.stdout, list(rows[0]), lineterminator="\n")
    out.writeheader()
    out.writerows(rows)


if __name__ == "__main__":
    main()
