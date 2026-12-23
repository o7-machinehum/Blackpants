"""D3-02 U201 grid and aperture checks on the exported X2 artwork.

All positions are integer nanometres in the plot coordinate system.
The board template has U201 on the rear at -45 degrees in KiCad CSV.
"""

import csv
import math
from pathlib import Path
import re

from shapely import Point, STRtree
from stencil import require

PINOUT = Path(__file__).resolve().parents[1] / "A523" / "pinout.csv"
COPPER = "Copper,L8,Bot"
MASK = "Soldermask,Bot"
PASTE = "Paste,Bot"
SIZES = {COPPER: 0.270, MASK: 0.350, PASTE: 0.320}
LETTERS = "ABCDEFGHJKLMNPRTUVWY"
ROWS = list(LETTERS) + ["A" + s for s in LETTERS[:9]]


def ball_positions():
    """Use the A523 library's populated subset of the 29 × 29 grid."""
    result = {}
    with PINOUT.open() as stream:
        for row in csv.DictReader(stream):
            pin = row["ball"]
            m = re.fullmatch(r"([A-Z]+)([1-9]|1\d|2[0-9])", pin)
            require(m and m[1] in ROWS and pin not in result, f"Invalid ball {pin}")
            i, j = ROWS.index(m[1]), int(m[2]) - 1
            result[pin] = (
                row["name"] + "_" + pin,
                (
                    round(65_000_000 + 500_000 * (i + j - 28) / math.sqrt(2)),
                    round(-54_000_000 + 500_000 * (i - j) / math.sqrt(2)),
                ),
            )
    require(len(result) == 522, "Expected 522 A523 balls")
    return result


def inspect(source, layer, balls):
    """Verify the dedicated U201 flash group in a KiCad 10 X2 plot."""
    header, sep, body = source.partition("G04 APERTURE END LIST*")
    polarity = "Negative" if layer == MASK else "Positive"
    required = (
        "%FSLAX46Y46*%",
        "%MOMM*%",
        "%TF.SameCoordinates,Original*%",
        "%TF.FileFunction," + layer + "*%",
        "%TF.FilePolarity," + polarity + "*%",
    )
    require(
        sep
        and all(header.splitlines().count(text) == 1 for text in required)
        and not re.search(r"%(?:LPC|LR|LS|LM|OF|SR|IP|MI|SF|AS|IR|AB|MOIN)", source),
        f"Check U201 units, polarity and transforms on {layer}",
    )
    kind = "%TO.P,U201," if layer == COPPER else "%TO.C,U201*%"
    require(
        body.count(kind) == (522 if layer == COPPER else 1),
        f"U201 attributes on {layer}",
    )
    prefix, _, section = body.partition(kind)
    section, sep, _ = (kind + section).partition("%TD*%")
    tool = re.fullmatch(r"D(\d+)\*", prefix.rstrip().splitlines()[-1])
    require(sep and tool, f"U201 aperture selection on {layer}")
    defs = re.findall(r"%ADD" + tool[1] + r"([^\d][^*]*)\*%", header)
    require(defs == [f"C,{SIZES[layer]:.6f}"], f"U201 diameter on {layer}")
    actual = set()
    pending = None
    for line in section.splitlines():
        if layer == COPPER:
            if m := re.fullmatch(r"%TO\.P,U201,(\w+),([^*]+)\*%", line):
                require(pending is None and m[1] in balls, "Unexpected U201 pin")
                name, pending = balls[m[1]]
                require(m[2] == name, f"U201.{m[1]} signal name")
                continue
            if line.startswith("%TO.N,") and line.endswith("*%"):
                continue
        elif line == kind:
            continue
        m = re.fullmatch(r"X(\d+)Y(-\d+)D03\*", line)
        require(m, f"Check U201 flash on {layer}")
        pt = (int(m[1]), int(m[2]))
        require(pt not in actual, f"Duplicated U201 flash on {layer}")
        if layer == COPPER:
            require(pt == pending, "U201 ball location or orientation")
            pending = None
        actual.add(pt)
    require(actual == {pt for _, pt in balls.values()}, f"U201 grid on {layer}")


def check(copper, mask, paste, drills):
    balls = ball_positions()
    for layer, text in ((COPPER, copper), (MASK, mask), (PASTE, paste)):
        inspect(text, layer, balls)
    holes = STRtree([entry[0] for entry in drills])

    def clearance(item):
        tag, (_, (x, y)) = item
        centre = Point(x / 1e6, y / 1e6)
        gap = centre.distance(holes.geometries[holes.nearest(centre)]) - SIZES[MASK] / 2
        return gap, tag

    gap, pin = min(map(clearance, balls.items()))
    # Flag a regression from the nominal D3-02 plots. No registration error here.
    require(gap >= 0.072, f"U201.{pin} drill to mask clearance changed")
    return {
        "balls": len(balls),
        "land_mm": SIZES[COPPER],
        "opening_mm": SIZES[MASK],
        "paste_mm": SIZES[PASTE],
        "closest_drill_ball": pin,
        "min_drill_to_opening_mm": round(gap, 5),
    }
