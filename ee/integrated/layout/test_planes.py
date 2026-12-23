"""Ground-plane coverage and return geometry, with altered export tests."""

import os
from pathlib import Path
import tempfile
import shutil
import unittest
from shapely import box, LineString, Point
import verify_planes as v
from pair_spacing import Feature


class Projected(unittest.TestCase):
    def test_own_launch(self):
        zone = box(0, 0, 5, 5)
        a = Feature("test", LineString([(1, 1), (3, 1)]), 0.05)
        own = Point(1, 1).buffer(0.4)
        self.assertEqual(v.uncovered(a, zone, []), (0, 0))
        gap = zone - own
        raw, leak = v.uncovered(a, gap, [own])
        self.assertGreater(raw, 0.038)
        self.assertLess(leak, 1e-7)
        # The centreline clears this cut, the full trace does not.
        gap = gap - box(1.42, 1.03, 2.75, 1.5)
        _, leak = v.uncovered(a, gap, [own])
        self.assertAlmostEqual(leak, 1.33 * 0.02)

    def test_bad_zones(self):
        header = "%MOMM*%\n%FSLAX46Y46*%\n%TO.N,GND*%\n"
        region = "G36*\nX0Y0D02*\nX0Y111D01*\nX106Y0D01*\nX0Y0D01*\nG37*\n"
        self.assertTrue(v.plane(header + region).is_valid)
        for s in (
            header,
            header + region.replace("G37*", ""),
            header + region.replace("X0Y0D01*", ""),
            header + region + "%LPC*%",
            header.replace("GND", "VBUS") + region,
        ):
            with self.assertRaises(ValueError):
                v.plane(s)


@unittest.skipUnless(os.getenv("GERBER_JOB_DIR"), "Requires the D3-02 X2 and drill job")
class Plots(unittest.TestCase):
    def test_actual(self):
        rows = v.inspect(Path(os.environ["GERBER_JOB_DIR"]))
        self.assertEqual(len(rows), 130)
        self.assertEqual(sum(row["vias"] for row in rows), 182)
        self.assertEqual(sum(row["reference_changes"] for row in rows), 121)
        straps = {r["net"].split("/")[-1]: r for r in rows}
        for n in ("DDR_ID0", "DDR_ID1"):
            self.assertEqual(straps[n]["vias"], 0)
        for n in ("CMD", "CLK", "D0", "D1", "D2", "D3"):
            self.assertEqual(straps["SD1." + n]["reference_changes"], 1)
        change = {row["net"].split("/")[-1]: row["furthest_stitch_mm"] for row in rows}
        self.assertLessEqual(max(v or 0 for v in change.values()), 1.45)
        self.assertAlmostEqual(change["DDR_DQ8"], 0.791076)
        self.assertAlmostEqual(change["DDR_A9"], 1.118034)
        self.assertIsNone(change["DDR_DQS3N"])
        for n in ("DSI.D0N", "DSI.D0P"):
            self.assertLessEqual(change[n], 0.64)
        self.assertLessEqual(change["USB0_REXT"], 1.03)
        self.assertLessEqual(change["USB1_REXT"], 0.51)

    def test_antenna(self):
        """Follow the top-side feed through the tuning and protection lands."""
        from collections import defaultdict
        import math
        import ground_access
        from shapely.affinity import scale

        layers, _ = v.copper.read_job(Path(os.environ["GERBER_JOB_DIR"]))
        top = layers[0].read_text()
        rf = {v.SMA, "/Radio/RF_ANT"}
        pads = {}
        graph = defaultdict(dict)
        edges = {}
        rear = []
        for layer, source in layers.items():
            for net, kind, p, q in v.copper.read_layer(
                layer, source.read_text(), select=lambda n: n if n in rf else ""
            ):
                if kind == "pad":
                    if layer:
                        rear.append((layer, net, q, p[:2]))
                    else:
                        self.assertNotIn(q, pads)
                        pads[q] = (*p, net)
                    continue
                self.assertEqual((kind, layer), ("trace", 0))
                v.copper.add(
                    graph,
                    edges,
                    (*p, net),
                    (*q, net),
                    kind,
                    math.dist(p[:2], q[:2]) / 1e6,
                )

        module, sma = ("U701", "2"), ("J701", "1")
        self.assertEqual(rear, [(7, v.SMA, sma, pads[sma][:2])])
        a, b = pads["R720", "1"], pads["R720", "2"]
        v.copper.add(graph, edges, a, b, "link", math.dist(a[:2], b[:2]) / 1e6)
        route = v.copper.walk(graph, pads[module], pads[sma])
        self.assertEqual(len(route), len(edges))
        at = {node: ref for ref, node in pads.items()}
        self.assertEqual(len(at), len(pads))
        self.assertEqual(
            [at[p] for p, _, _ in route if p in at],
            [
                module,
                ("C701", "1"),
                ("R720", "1"),
                ("R720", "2"),
                ("C702", "1"),
                ("D701", "1"),
            ],
        )
        self.assertEqual(len(at), 7)
        steps = [complex(q[0] - p[0], q[1] - p[1]) for p, q, _ in route]
        for u, w in zip(steps, steps[1:]):
            self.assertGreaterEqual((w / u).real / abs(w / u), math.sqrt(0.5) - 1e-7)
        self.assertAlmostEqual(edges[frozenset((a, b))][1], 1.02)
        self.assertAlmostEqual(
            sum(d for kind, d in edges.values() if kind == "trace"), 11.160587, places=5
        )

        features = list(v.collect(top, 0, include_ground=True))
        lines = [f for f in features if f.net in rf]
        self.assertEqual(len(lines), len(route) - 1)
        ground = ground_access.ground(top, 1)
        vias = [f for f in features if f.net == "GND" and f.via]
        for trace in lines:
            self.assertAlmostEqual(trace.radius, 0.0525)
            gap = min(
                trace.shape.distance(f.shape) - trace.radius - f.radius for f in vias
            )
            self.assertGreaterEqual(gap, 4 * trace.radius)
            centre = scale(trace.shape, yfact=-1, origin=(0, 0))
            self.assertGreaterEqual(ground.distance(centre) - trace.radius, 0.15)
        # Ground pours occupy the full width of both RF ground lands
        # and reach the local stitch without thermal spokes.
        for y in (44.3, 46.1):
            self.assertTrue(ground.covers(box(39.49, -y - 0.4, 41.675, -y + 0.4)))
            self.assertTrue(any(f.shape.distance(Point(39.49, y)) < 1e-6 for f in vias))
        for i in (1, 6):
            plane = v.plane(layers[i].read_text())
            centre = Point(pads[sma][0] / 1e6, -pads[sma][1] / 1e6)
            self.assertAlmostEqual(centre.distance(plane), 0.7 + 0.1505, places=4)

    def test_j701_holes(self):
        """Check the BAT Wireless jack's plated holes separately from via drills."""
        import re

        folder = Path(os.environ["GERBER_JOB_DIR"])
        (pth,) = folder.glob("*-PTH.drl")
        text = pth.read_text()
        self.assertIn("\nMETRIC", text)
        tools = dict(re.findall(
            r"^; #@! TA.AperFunction,Plated,PTH,ComponentDrill\n(T\d+)C([\d.]+)$",
            text, re.M,
        ))
        actual = {}
        selected = None
        for line in text.splitlines():
            if re.fullmatch(r"T\d+", line):
                selected = tools.get(line)
            elif selected and (op := re.fullmatch(r"X(-?[\d.]+)Y(-?[\d.]+)", line)):
                key = (float(op[1]), -float(op[2]))
                if abs(key[0] - 34.45) < 3.8 and abs(key[1] - 38.85) < 3.8:
                    self.assertNotIn(key, actual)
                    actual[key] = float(selected)
        holes = {(x, y): 1.6 for x in (31.9, 37.0) for y in (36.3, 41.4)}
        holes[34.45, 38.85] = 1.4
        self.assertEqual(actual, holes)


    def test_missing_return_drill(self):
        src = Path(os.environ["GERBER_JOB_DIR"])
        with tempfile.TemporaryDirectory() as d:
            job = Path(d)
            layers, _ = v.copper.read_job(src)
            for p in [*layers.values(), *src.glob("*.gbrjob")]:
                shutil.copyfile(p, job / p.name)
            (drill,) = src.glob("*-PTH.drl")
            entry = "X68.892Y-55.211\n"
            s = drill.read_text()
            self.assertEqual(s.count(entry), 1)
            (job / drill.name).write_text(s.replace(entry, ""))
            with self.assertRaisesRegex(ValueError, "via drill"):
                v.inspect(job)
