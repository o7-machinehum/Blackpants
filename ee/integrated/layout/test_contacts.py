"""Check the 71 KeebDeck contacts in a D3-02 Gerber and drill job.

KiCad flags shared mask openings. Intersect the complete top mask with
top copper and compare the exposed nets to the key map for every switch.
"""

from collections import defaultdict
import csv
import math
import os
from pathlib import Path
import re
import unittest

import shapely as sh
from shapely.affinity import translate

from ground_access import check, contours, copper, features, read_drills

GAP = "Nearest non-contact copper gap mm"
MATRIX = Path(__file__).with_name("key-matrix.csv")
PATH = re.compile(r"X(-?\d+)Y(-?\d+)(?:I(-?\d+)J(-?\d+))?D0([123])\*")


def clockwise(a, b, ij):
    """Sample the KiCad G75 clockwise arc to within 0.1 µm of its circle."""
    centre = complex(*a) + complex(*ij)
    start, end = complex(*a) - centre, complex(*b) - centre
    r = abs(start)
    check(r and abs(abs(end) - r) < 0.00001 and a != b, "Unexpected mask arc")
    ratio = start / end
    sweep = math.atan2(ratio.imag, ratio.real) % math.tau
    count = max(1, math.ceil(sweep * math.sqrt(r / 0.0008)))
    for i in range(1, count):
        angle = -i * sweep / count
        z = centre + start * complex(math.cos(angle), math.sin(angle))
        yield z.real, z.imag


def mask_artwork(source):
    """Yield openings on this negative mask film. Only dark objects are used."""
    header, body = source.split("G04 APERTURE END LIST*")
    for token in ("%TF.FileFunction,Soldermask,Top*%", "%TF.FilePolarity,Negative*%",
                  "%MOMM*%", "%FSLAX46Y46*%", "%LPD*%"):
        check(header.count(token) == 1, f"Check mask header for {token}")
    check(
        not re.search(r"%(?:LPC|LR|LS|LM|OF|SR|IP|MI|SF|AS|IR|AB|MOIN)", source)
        and source.count("%LPD*%") == 1,
        "Unsupported change to mask rendering",
    )
    check(body.rstrip().endswith("M02*"), "Truncated mask")
    tools = contours(header)
    previous = ring = tool = ref = None
    arc = False
    for line in body.splitlines():
        if not line or line in ("G75*", "M02*"):
            continue
        if line.startswith("%TO.C,"):
            ref = line[6:-2]
        elif line == "%TD*%":
            ref = None
        elif m := re.fullmatch(r"D(\d+)\*", line):
            tool = tools[m[1]]
        elif line in ("G01*", "G02*"):
            arc = line == "G02*"
        elif line == "G36*":
            check(ring is None, "Nested mask region")
            ring = []
        elif line == "G37*":
            check(ring and len(ring) > 3 and ring[0] == ring[-1], "Open region")
            shape = sh.Polygon(ring)
            check(shape.is_valid, "Invalid mask region")
            yield ref, shape
            ring = None
        elif m := PATH.fullmatch(line):
            pt = int(m[1]) / 1e6, int(m[2]) / 1e6
            is_arc = arc and m[5] == "1"
            check(is_arc == bool(m[3]), f"Check interpolation at {line}")
            if ring is not None:
                check(not is_arc and m[5] == ("1" if ring else "2"), line)
                ring.append(pt)
            elif m[5] == "3":
                yield ref, translate(tool[0], *pt)
            elif m[5] == "1":
                check(previous and tool[1], f"Missing mask stroke data at {line}")
                path = [previous]
                if is_arc:
                    offset = int(m[3]) / 1e6, int(m[4]) / 1e6
                    path.extend(clockwise(previous, pt, offset))
                path.append(pt)
                yield ref, sh.LineString(path).buffer(tool[1], quad_segs=64)
            previous = pt
        else:
            raise ValueError(f"Unsupported D3-02 mask instruction {line}")
    check(ring is None, "Missing G37")


def via_lands(source):
    """Include vias on the correct switch nets in the clearance check."""
    header, body = source.split("G04 APERTURE END LIST*")
    tools = re.findall(r"%TA.AperFunction,ViaPad\*%\s*%ADD(\d+)C,([\d.]+)\*%", header)
    check(len(tools) == header.count("%TA.AperFunction,ViaPad*%") > 0,
          "Check via shapes")
    radii = {t: float(d) / 2 for t, d in tools}
    tool = None
    for line in body.splitlines():
        if m := re.fullmatch(r"D(\d+)\*", line):
            tool = m[1]
        elif tool in radii and (m := copper.XY.fullmatch(line)):
            check(m[3] == "3", "Expected round via flash")
            centre = sh.Point(int(m[1]) / 1e6, int(m[2]) / 1e6)
            yield centre.buffer(radii[tool], quad_segs=64)


class Contacts(unittest.TestCase):
    def test_clockwise_arc(self):
        arc = list(clockwise((1, 0), (0, -1), (-1, 0)))
        self.assertTrue(arc)
        self.assertTrue(all(x > 0 and y < 0 for x, y in arc))
        self.assertTrue(all(math.isclose(math.hypot(x, y), 1) for x, y in arc))
        with self.assertRaisesRegex(ValueError, "Unexpected mask arc"):
            list(clockwise((1, 0), (0, -2), (-1, 0)))

    def test_via_classification(self):
        data = """%TA.AperFunction,ViaPad*%
%ADD61C,0.350000*%
%TA.AperFunction,ComponentPad*%
%ADD62C,0.350000*%
G04 APERTURE END LIST*
D61*
X3000000Y-4000000D03*
D62*
X9000000Y-9000000D03*
"""
        (via,) = via_lands(data)
        self.assertEqual(via.bounds, (2.825, -4.175, 3.175, -3.825))

    @unittest.skipUnless(os.getenv("GERBER_JOB_DIR"), "Requires D3-02 X2 and drills")
    def test_contact_map(self):
        folder = Path(os.environ["GERBER_JOB_DIR"])
        with MATRIX.open(newline="") as stream:
            keys = list(csv.DictReader(stream))
        self.assertEqual(len(keys), 71)
        source = (folder / "blackpants-F_Cu.gtl").read_text()
        cu = list(features(source, 1))
        metal = sh.STRtree([g for _, g, _ in cu])
        via = sh.STRtree(list(via_lands(source)))
        drills = read_drills(folder)
        holes = sh.STRtree([g for g, *_ in drills])
        mask = (folder / "blackpants-F_Mask.gts").read_text()
        plots = list(mask_artwork(mask))
        domes = sh.union_all([g for ref, g in plots if ref == "U14"])
        self.assertEqual(len(sh.get_parts(domes)), 71)
        openings = sh.STRtree(sh.get_parts(sh.union_all([g for _, g in plots])))
        seen, solid_centres = set(), set()
        for row in keys:
            pin = int(row["U14 centre pad"])
            with self.subTest(pin=pin, key=row["Key"]):
                centre = sh.Point(float(row["X mm"]), -float(row["Y mm"]))
                (idx,) = openings.query(centre, predicate="intersects")
                self.assertNotIn(idx, seen)
                seen.add(idx)
                aperture = openings.geometries[idx]
                self.assertLess(aperture.difference(domes).area, 1e-6)
                ids = holes.query(aperture, predicate="intersects")
                self.assertEqual(len(ids), int(row["Hole in key"] == "True"))
                if len(ids):
                    drill, plated, slot, size = drills[ids[0]]
                    self.assertEqual((plated, slot, size), (True, False, 0.6))
                    self.assertTrue(aperture.contains(drill))
                else:
                    solid_centres.add(pin)
                r, c = row["Row net"], row["Column net"]
                visible = defaultdict(list)
                gap = aperture.distance(via.geometries[via.nearest(aperture)])
                for i in metal.query(aperture, predicate="dwithin", distance=1.0):
                    net, g, _ = cu[i]
                    if net not in (r, c):
                        gap = min(gap, aperture.distance(g))
                    if g.intersects(aperture):
                        visible[net].append(aperture.intersection(g))
                self.assertEqual(set(visible), {r, c})
                disc, arcs = (sh.union_all(visible[net]) for net in (r, c))
                self.assertTrue(disc.covers(centre))
                self.assertEqual(len(sh.get_parts(disc)), 1)
                self.assertEqual(len(sh.get_parts(arcs)), 2)
                self.assertGreater(disc.area, 4.90)
                self.assertGreater(arcs.area, 8.50)
                self.assertGreater(disc.distance(arcs), 0.79)
                self.assertGreater(gap, 0.15)
                self.assertAlmostEqual(gap, float(row[GAP]), delta=0.001)
        self.assertEqual(solid_centres, {44, 68, 70, 94})
        self.assertEqual(len(seen), 71)


if __name__ == "__main__":
    unittest.main()
