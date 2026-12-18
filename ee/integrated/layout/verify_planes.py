"""Check signal footprints against the two ground fills in D3-01 X2 artwork.

Trace width is included. Ignore a disk at each signal's own transition and
the inscribed circle of the SMA signal land. Checks geometry only. This
does not compute the high-frequency return current or insertion loss.
"""

import argparse
import csv
import re
from collections import defaultdict
from pathlib import Path
import sys
from shapely import Point, Polygon, prepare, union_all, MultiPoint
from pair_spacing import collect
from verify_pairs import copper, orientations

check = copper.require
REF = {0: 1, 2: 1, 5: 6, 7: 6}
SMA = "/Radio/ANT_FEED"
OTHERS = {
    "/A523 USB PHY/USB0_REXT",
    "/A523 USB PHY/USB1_REXT",
    "/Radio/RF_ANT",
    SMA,
    "/A523 Clocks/DXIN",
    "/A523 Clocks/DXOUT",
    "Net-(C251-Pad1)",
    "Net-(U201D-PF2)",
    "Net-(U201F-PG0)",
    "Net-(U3-XTALOUT)",
    "Net-(U3-XTALIN{slash}CLKIN)",
    "/A523 Analog straps/DDR_ADC",
    "/A523 Wifi and BT/DDR_ID0",
    "/A523 Wifi and BT/DDR_ID1",
}
PAIRED = {x[0] for _, legs in orientations() for row in legs for x in row}
SD = {
    prefix + "." + signal
    for prefix in ("/A523 SD and GPIO/SD0", "/A523 Wifi and BT/SD1")
    for signal in ("CLK", "CMD", "D0", "D1", "D2", "D3")
}
EXPECTED = PAIRED | OTHERS | SD


def chosen(net):
    return (
        net in EXPECTED
        or bool(copper.signal(net))
        and net not in ("SPD_SCL", "SPD_SDA")
    )


def plane(source, *, mixed=False):
    """Ground zones are positive, linearly interpolated, closed X2 regions."""
    check(
        "%LPC" not in source and "%MOMM*%" in source and "%FSLAX46Y46*%" in source,
        "Check units, precision and polarity",
    )
    net = None
    parts = []
    ring = None
    for line in source.splitlines():
        if line.startswith("%TO.N,"):
            net = line[6:-2]
        elif line.startswith("%TD*"):
            net = None
        elif line == "G36*":
            check(
                (net == "GND" or (mixed and net)) and ring is None,
                "Expected unsplit ground zone",
            )
            ring = []
        elif line == "G37*":
            check(ring and len(ring) >= 4 and ring[0] == ring[-1], "Open region")
            if net == "GND":
                parts.append(Polygon(ring).buffer(0))
            ring = None
        elif ring is not None and line != "G01*":
            m = copper.XY.fullmatch(line)
            check(m and m[3] == ("1" if ring else "2"), "Unexpected region command")
            ring.append((int(m[1]) * 1e-6, -int(m[2]) * 1e-6))
    check(parts and ring is None, "Ground region missing")
    ground = union_all(parts)
    check(ground.is_valid and not ground.is_empty, "Invalid ground region")
    prepare(ground)
    return ground


def sma_land(source):
    """Validate J701.1 and use only the inscribed disk in its 2.30 mm square."""
    m = re.search(
        r"D(\d+)\*\n%TO.P,J701,1,In_1\*%\n%TO.N,/Radio/ANT_FEED\*%\nX34450000Y-38850000D03\*",
        source,
    )
    check(
        m
        and f"%ADD{m[1]}RoundRect,0.200100X-0.949900X0.949900X-0.949900X-0.949900X0.949900X-0.949900X0.949900X0.949900X0*%"
        in source,
        "SMA signal land changed",
    )
    return Point(34.45, 38.85).buffer(1.15, quad_segs=64)


def uncovered(trace, plane, own):
    shape = trace.shape.buffer(trace.radius, quad_segs=32)
    if plane.covers(shape):
        return 0, 0
    raw = shape.difference(plane)
    rem = raw
    for land in own:
        if rem.intersects(land):
            rem = rem.difference(land)
    return raw.area, rem.area


def inspect(folder):
    layers, _ = copper.read_job(folder)
    zones = {}
    signals = defaultdict(list)
    transitions = defaultdict(dict)
    barrels = None
    for i, file in layers.items():
        src = file.read_text()
        if i in (1, 6):
            zones[i] = plane(src)
        if i == 0:
            sma = sma_land(src)
        locations = set()
        for item in collect(src, i, include_ground=True):
            if item.via:
                x, y = item.shape.coords[0]
                barrel = (
                    item.net,
                    round(x * 1e6),
                    -round(y * 1e6),
                    round(2 * item.radius - 0.2, 6),
                )
                check(barrel not in locations, "Duplicate via land")
                locations.add(barrel)
            if not chosen(item.net):
                continue
            if item.via:
                key = (item.shape.x, item.shape.y, item.radius)
                transitions[item.net].setdefault(key, set()).add(i)
            else:
                check(i in REF, f"Unexpected signal layer on {item.net}")
                signals[item.net].append((i, item))
        if barrels is None:
            barrels = locations
        check(locations == barrels, "Via lands differ across layers")
    holes = {d: copper.read_drills(folder, d) for d in (0.15, 0.2, 0.25, 0.3)}
    check(sum(map(len, holes.values())) == len(barrels), "Unmatched plated via drill")
    gnds = set()
    for n, x, y, d in barrels:
        check(d in holes, "Check via land and nominal 0.10 mm ring")
        copper.check_drill((x, y), holes[d], d)
        if n == "GND":
            gnds.add((x, y))
    check(gnds, "Missing ground vias")
    check(EXPECTED <= signals.keys() and len(signals) == 130, "Signal list changed")
    check(transitions.keys() <= signals.keys(), "Via without traces")
    gnd = MultiPoint([(x * 1e-6, -y * 1e-6) for x, y in gnds])
    result = []
    for n in sorted(signals):
        disks = []
        stitch = 0.0
        count = 0
        by_point = defaultdict(set)
        for i, item in signals[n]:
            for pt in item.shape.coords:
                by_point[pt].add(i)
        for (x, y, r), seen in transitions[n].items():
            check(seen == set(range(8)), f"Missing via land on {n}")
            p = Point(x, y)
            used = by_point[x, y]
            check(len(used) >= 2, f"Unused via on {n}")
            if len({REF[i] for i in used}) > 1:
                count += 1
                stitch = max(stitch, p.distance(gnd))
            # Allow up to 0.25 mm beyond a signal via land for its own clearance.
            disks.append(p.buffer(r + 0.25, quad_segs=64))
        if n == SMA:
            disks.append(sma)
        length = leak = 0.0
        for i, item in signals[n]:
            length += item.shape.length
            _, residue = uncovered(item, zones[REF[i]], disks)
            leak += residue
        check(leak <= 1e-6, f"Ground missing under {n} ({leak:.7g} mm²)")
        result.append(
            dict(
                net=n,
                trace_mm=round(length, 6),
                vias=len(transitions[n]),
                reference_changes=count,
                furthest_stitch_mm=round(stitch, 6) if stitch else None,
                unsupported_mm2=round(leak, 7),
            )
        )
    return result


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("folder", type=Path)
    rows = inspect(p.parse_args().folder)
    w = csv.DictWriter(sys.stdout, rows[0], lineterminator="\n")
    w.writeheader()
    w.writerows(rows)


if __name__ == "__main__":
    main()
