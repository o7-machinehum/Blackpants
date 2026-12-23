"""Check this board's metric KiCad X2 paste and drill plots. Units are mm, Y up.

Recognises the formats used here. Refuses unfamiliar drawing commands. Each
retained object uses the original KiCad aperture definition and coordinates.
"""

from collections import Counter, defaultdict
from dataclasses import dataclass
import hashlib
import re

from shapely import LineString, Point, MultiPoint, Polygon, STRtree, box, union_all
from shapely.affinity import rotate, translate

# J4/J5 have two stakes each. USB-C has four plus coincident VBUS and GND pads.
STAKES = {"J101": 4, "J4": 2, "J5": 2}
HOLDERS = {"BT1", "BT2"}
POST_REFLOW = HOLDERS | {"TH901", "TH902", "TH903", "J701", "DS801"}
PASTE = {"top": ("F_Paste.gtp", "Top"), "bottom": ("B_Paste.gbp", "Bot")}
ROUND_RECT = "78ea2da1c831b912aac7b862a7a0c5b5244739715d6569e28b7c6f840d601a07"


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def read_drills(folder):
    drills = []
    for plated, kind, code in ((True, "PTH", "Plated"), (False, "NPTH", "NonPlated")):
        source = (folder / f"blackpants-{kind}.drl").read_text().splitlines()
        require(
            f"; #@! TF.FileFunction,{code},1,8,{kind}" in source
            and "METRIC" in source
            and "G90" in source
            and source[-1] == "M30",
            f"Unexpected {kind} drill header",
        )
        tools = {}
        size = None
        for line in source:
            if line.startswith(";") or line in {
                "M48",
                "FMAT,2",
                "METRIC",
                "%",
                "G90",
                "G05",
                "M30",
            }:
                continue
            if m := re.fullmatch(r"(T\d+)C(\d+\.\d+)", line):
                require(m[1] not in tools and float(m[2]) > 0, line)
                tools[m[1]] = float(m[2])
            elif line in tools:
                size = tools[line]
            elif size and re.fullmatch(
                r"X-?[\d.]+Y-?[\d.]+(?:G85X-?[\d.]+Y-?[\d.]+)?", line
            ):
                coords = [
                    (float(x), float(y))
                    for x, y in re.findall(r"X(-?[\d.]+)Y(-?[\d.]+)", line)
                ]
                profile = Point(coords[0]) if len(coords) == 1 else LineString(coords)
                drills.append(
                    (
                        profile.buffer(size / 2, quad_segs=64),
                        plated,
                        len(coords) == 2,
                        size,
                    )
                )
            else:
                raise ValueError(f"Unexpected drill instruction {line}")
    require(
        len(drills) > 1200 and sum(d[2] for d in drills) == 10, "Check drill inventory"
    )
    return drills


def aperture(kind, args):
    vals = [float(x) for x in args.split("X")]
    width = vals[0]
    if kind == "C" and len(vals) == 1:
        return Point(0, 0).buffer(width / 2, quad_segs=64)
    if kind == "RoundRect" and len(vals) == 10:
        corners = MultiPoint(list(zip(vals[1:9:2], vals[2:9:2])))
        return rotate(
            corners.convex_hull.buffer(width, quad_segs=64), vals[9], origin=(0, 0)
        )
    w, h = vals
    if kind == "R":
        return box(-w / 2, -h / 2, w / 2, h / 2)
    if kind == "O":
        r = min(w, h) / 2
        return LineString([(-w / 2 + r, -h / 2 + r), (w / 2 - r, h / 2 - r)]).buffer(
            r, quad_segs=64
        )
    raise ValueError(f"Unknown aperture {kind}")


@dataclass
class Object:
    ref: str
    polygon: Polygon
    start: int
    stop: int


def parse(source, side):
    """Identify minimal, independent line ranges for dropping flashes or regions."""
    lines = source.splitlines()
    require(
        lines[-1] == "M02*" and lines.count("M02*") == 1, "Missing or misplaced M02"
    )
    begin = lines.index("G04 APERTURE END LIST*") + 1
    header = "\n".join(lines[:begin])
    for item in (
        "%TF.FileFunction,Paste," + PASTE[side][1] + "*%",
        "%TF.FilePolarity,Positive*%",
        "%TF.SameCoordinates,Original*%",
        "%FSLAX46Y46*%",
        "%MOMM*%",
        "%LPD*%",
    ):
        require(
            lines[:begin].count(item) == 1, f"Missing or ambiguous paste setting {item}"
        )
    require(
        not re.search(r"%(?:LPC|LR|LS|LM|OF|SR|IP|MI|SF|AS|IR|AB|MOIN)", header),
        "Unsupported paste transform",
    )
    (macro,) = re.findall(r"%AMRoundRect\*.*?\*%", header, re.S)
    require(
        hashlib.sha256(macro.encode()).hexdigest() == ROUND_RECT,
        "Review the RoundRect macro",
    )
    aps = {}
    for line in lines[lines.index("G04 Aperture macros list end*") + 1 : begin - 1]:
        m = re.fullmatch(r"%ADD(\d+)(\w+),([^*]+)\*%", line)
        require(m and m[1] not in aps, f"Invalid aperture {line}")
        aps[m[1]] = aperture(m[2], m[3])
    ref = ap = region = start = None
    for i in range(begin, len(lines) - 1):
        line = lines[i]
        if region is not None:
            if line == "G01*":
                continue
            if line == "G37*":
                require(
                    len(region) >= 4 and region[0] == region[-1],
                    "Unclosed paste region",
                )
                p = Polygon(region)
                require(p.is_valid and p.area > 0, "Invalid paste region")
                yield Object(ref, p, start, i + 1)
                region = None
            else:
                m = re.fullmatch(r"X(-?\d+)Y(-?\d+)D0([12])\*", line)
                require(
                    m and m[3] == ("1" if region else "2"), f"Unexpected outline {line}"
                )
                region.append((int(m[1]) / 1e6, int(m[2]) / 1e6))
        elif m := re.fullmatch(r"D(\d+)\*", line):
            ap = aps[m[1]]
        elif m := re.fullmatch(r"%TO\.C,([A-Za-z0-9_]+)\*%", line):
            ref = m[1]
        elif line == "%TD*%":
            ref = None
        elif line == "G36*" and ref:
            start = i
            region = []
        elif ref and (m := re.fullmatch(r"X(-?\d+)Y(-?\d+)D03\*", line)):
            require(ap is not None and not ap.is_empty, f"Missing aperture for {ref}")
            yield Object(ref, translate(ap, int(m[1]) / 1e6, int(m[2]) / 1e6), i, i + 1)
        else:
            raise ValueError(f"Unexpected paste instruction {line}")
    require(region is None, "Unclosed paste outline")


def prepare(source, side, placed, omitted, drills):
    """Build the stencil and check the result by reading its drawn objects back."""
    objs = list(parse(source, side))
    require(
        {o.ref for o in objs} == placed - (POST_REFLOW - HOLDERS),
        f"Positions and paste disagree on {side}",
    )
    raw = Counter(o.ref for o in objs)
    require(
        all(raw[k] == 2 for k in placed & (omitted | HOLDERS)),
        "Expected two pads per omitted part",
    )
    tree = STRtree([d[0] for d in drills])
    aliases = set()
    skipped = set()
    shell = Counter()
    drops = Counter()
    kept = []
    for o in objs:
        why = None
        ref = o.ref
        if ref in omitted:
            why = "DNP"
        elif ref in HOLDERS:
            why = "holder"
        elif len(hits := tree.query(o.polygon, predicate="intersects")):
            require(ref in STAKES and len(hits) == 1, f"Paste hits a hole under {ref}")
            hole, plated, slot, size = drills[hits[0]]
            require(
                plated
                and slot
                and size == 0.60
                and hole.centroid.distance(o.polygon.centroid) < 0.001
                and o.polygon.covers(hole),
                f"Check shell slot of {ref}",
            )
            shell[ref] += 1
            why = "shell"
        elif ref == "J101":
            if o.polygon.wkb in aliases:
                why = "coincident"
            aliases.add(o.polygon.wkb)
        if why:
            skipped.update(range(o.start, o.stop))
            drops[why] += 1
        else:
            kept.append(o)
    if side == "bottom":
        require(
            shell == STAKES and drops["coincident"] == 4, "Check USB connector artwork"
        )
    out = (
        "\n".join(
            line for i, line in enumerate(source.splitlines()) if i not in skipped
        )
        + "\n"
    )
    checked = list(parse(out, side))
    require(
        [(o.ref, o.polygon.wkb) for o in checked]
        == [(o.ref, o.polygon.wkb) for o in kept],
        "Retained artwork changed",
    )
    counts = Counter(o.ref for o in checked)
    require(set(counts) == placed - omitted - POST_REFLOW, "Incomplete stencil")
    for k, n in {
        "J101": 12,
        "J4": 4,
        "J5": 4,
        "J301": 206,
        "U201": 522,
        "U303": 11,
        "U701": 44,
        "J801": 32,
        "D801": 2,
        "U801": 6,
        "U802": 5,
    }.items():
        if k in placed:
            require(counts[k] == n, f"Check stencil for {k}")
    return out, inspect(checked, tree, drops)


def inspect(objs, tree, drops):
    # Compound pads on RPW ICs print as one shape at each corner.
    groups = defaultdict(list)
    for o in objs:
        groups[o.ref].append(o.polygon)
    cuts = []
    for ref, polys in groups.items():
        geom = union_all(polys)
        parts = [geom] if geom.geom_type == "Polygon" else list(geom.geoms)
        require(
            len(polys) - len(parts) == (4 if ref in {"U910", "U911", "U912"} else 0),
            f"Unexpected paste overlap at {ref}",
        )
        cuts.extend((ref, g) for g in parts)
    by_shape = STRtree([g for k, g in cuts])
    for i, (k, g) in enumerate(cuts):
        for j in by_shape.query(g, predicate="dwithin", distance=0.0999):
            require(i == j, f"Paste web below 0.100 mm {k} to {cuts[j][0]}")
    drill_gap = min((g.distance(tree.geometries[tree.nearest(g)]), k) for k, g in cuts)
    require(drill_gap[0] >= 0.060, f"Paste within 0.06 mm of drill at {drill_gap[1]}")
    ratio = min((g.area / g.length / 0.100, k) for k, g in cuts)
    require(ratio[0] >= 0.66, f"Check paste release at {ratio[1]}")
    return {
        "placements": len(groups),
        "objects": len(objs),
        "openings": len(cuts),
        "removed": dict(drops),
        "min_hole_clearance_mm": round(drill_gap[0], 5),
        "nearest_hole_at": drill_gap[1],
        "min_area_ratio_100um": round(ratio[0], 5),
        "min_ratio_at": ratio[1],
    }
