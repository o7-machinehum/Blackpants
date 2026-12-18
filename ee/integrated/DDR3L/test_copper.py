"""Copper checks. Set GERBER_JOB_DIR to include destructive tests on temporary copies."""

import os
import json
import shutil
import tempfile
import unittest
from collections import defaultdict
from pathlib import Path

import draw_routes
import verify_copper as v


class Carrier(unittest.TestCase):
    def test_thresholds(self):
        values = dict.fromkeys(v.EXPECTED, 25.0)
        self.assertEqual(len(values), 79)
        values.update(DQS3P=25.2, DM1=38.0, A15=40.5, CKE1=23.5)
        failing = {
            title for title, _, _, delta, limit in v.bounds(values) if delta >= limit
        }
        self.assertEqual(
            failing,
            {
                "DQS3",
                "Byte 1",
                "Address to CK",
                "Address spread",
                "Address to command",
                "Tee CKE",
            },
        )

    def test_via_drill_coordinates(self):
        holes = {(10_000, -20_000)}
        for dx, dy in [(-500, 500), (499, 499), (0, 0), (500, -500)]:
            v.check_drill((10_000 + dx, -20_000 + dy), holes)
        with self.assertRaises(ValueError):
            v.check_drill((10_501, -20_000), holes)

    def test_open_and_parallel(self):
        g = defaultdict(dict)
        for i, j in [("a", "b"), ("b", "c")]:
            g[i][j] = g[j][i] = i + j
        self.assertEqual(v.walk(g, "a", "c"), [("a", "b", "ab"), ("b", "c", "bc")])
        with self.assertRaisesRegex(ValueError, "No complete route"):
            v.walk(g, "a", "d")
        g["a"]["c"] = g["c"]["a"] = "ac"
        with self.assertRaisesRegex(ValueError, "parallel"):
            v.walk(g, "a", "c")

    def test_pin_labels(self):
        self.assertEqual(v.signal("/DDR3L SO-DIMM/Data bytes/DDR_DM2"), "DM2")
        self.assertEqual(v.signal("/DDR3L SO-DIMM/Command and supplies/DDR_CKE"), "CKE")
        self.assertEqual(v.signal("SPD_SCL"), "SPD_SCL")
        self.assertEqual(v.signal("VCC_DRAM"), "")
        self.assertEqual(v.signal("/Other/DDR_DM2"), "")
        self.assertEqual(draw_routes.group("DM2"), "Byte 2")
        self.assertEqual(draw_routes.companion("DQ17"), "DQS2P")
        self.assertEqual(draw_routes.companion("DQS2P"), "DQS2N")


@unittest.skipUnless(
    os.getenv("GERBER_JOB_DIR"), "Export the D3-01 Gerber job for integration tests"
)
class Gerber(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path = Path(tmp.name)
        source = Path(os.environ["GERBER_JOB_DIR"])
        layers, z = v.read_job(source)
        self.assertAlmostEqual(z[7] - z[0], 1.53396)
        self.assertAlmostEqual(z[7] - z[5], 0.21844)
        for p in [
            *layers.values(),
            *source.glob("*.gbrjob"),
            *source.glob("*-PTH.drl"),
        ]:
            shutil.copyfile(p, self.path / p.name)

    def test_current_plot(self):
        x = draw_routes.build(self.path)
        self.assertEqual(len(x["paths"]), 79)
        self.assertEqual(len(x["checks"]), 18)
        self.assertTrue(all(q[3] < q[4] for q in x["checks"]))
        for name, data in x["paths"].items():
            if data["compare"]:
                self.assertIn(data["compare"], x["paths"], name)

    def test_incorrect_drill(self):
        (p,) = self.path.glob("*-PTH.drl")
        p.write_text(p.read_text().replace("C0.150\n", "C0.200\n"))
        with self.assertRaisesRegex(ValueError, "via drill"):
            v.graph(self.path)

    def test_disconnected_capacitor(self):
        layers, _ = v.read_job(self.path)
        p = layers[0]
        p.write_text(
            p.read_text().replace("X76030000Y-32800000D03", "X75900000Y-32800000D03")
        )
        with self.assertRaisesRegex(ValueError, "C338.1"):
            draw_routes.build(self.path)

    def test_cke_shunt(self):
        layers, _ = v.read_job(self.path)
        p = layers[0]
        self.assertIn("%TO.P,C340,1", p.read_text())
        p.write_text(p.read_text().replace("%TO.P,C340,1", "%TO.P,X340,1"))
        with self.assertRaisesRegex(ValueError, "C340.1"):
            draw_routes.build(self.path)

    def test_reversed_clock_nets(self):
        layers, _ = v.read_job(self.path)
        p = layers[0]
        p.write_text(
            p.read_text()
            .replace("%TO.P,C338,1", "%TO.P,C338,x")
            .replace("%TO.P,C338,2", "%TO.P,C338,1")
            .replace("%TO.P,C338,x", "%TO.P,C338,2")
        )
        with self.assertRaisesRegex(ValueError, "C338"):
            draw_routes.build(self.path)

    def test_missing_upstream_capacitor(self):
        layers, _ = v.read_job(self.path)
        p = layers[0]
        p.write_text(p.read_text().replace("%TO.P,C339,2", "%TO.P,X339,2"))
        with self.assertRaisesRegex(ValueError, "C339.2"):
            draw_routes.build(self.path)

    def test_crossed_clock_links(self):
        layers, _ = v.read_job(self.path)
        p = layers[0]
        p.write_text(
            p.read_text()
            .replace("%TO.P,L306,2", "%TO.P,X306,2")
            .replace("%TO.P,L307,2", "%TO.P,L306,2")
            .replace("%TO.P,X306,2", "%TO.P,L307,2")
        )
        with self.assertRaisesRegex(ValueError, "Check L306 terminals"):
            draw_routes.build(self.path)

    def test_missing_link(self):
        layers, _ = v.read_job(self.path)
        p = layers[0]
        p.write_text(p.read_text().replace("%TO.P,L305,2", "%TO.P,X305,2"))
        with self.assertRaisesRegex(ValueError, "Missing link L305"):
            draw_routes.build(self.path)

    def test_wrong_dielectric(self):
        (p,) = self.path.glob("*.gbrjob")
        job = json.loads(p.read_text())
        row = next(r for r in job["MaterialStackup"] if r["Type"] == "Dielectric")
        row["Thickness"] += 0.020
        p.write_text(json.dumps(job))
        with self.assertRaisesRegex(ValueError, "stack thickness"):
            v.read_job(self.path)

    def test_wrong_width(self):
        layers, _ = v.read_job(self.path)
        p = layers[5]
        p.write_text(p.read_text().replace("C,0.127000*%", "C,0.120000*%"))
        with self.assertRaisesRegex(ValueError, "no longer matches"):
            draw_routes.build(self.path)

    def test_deleted_track(self):
        layers, _ = v.read_job(self.path)
        p = layers[5]
        lines = p.read_text().splitlines()
        active = False
        for i, s in enumerate(lines):
            if s.startswith("%TO.N,"):
                active = s.endswith("/DDR_DQS0P*%")
            if s.startswith("%TD"):
                active = False
            if active and s.endswith("D01*"):
                lines[i] = s.replace("D01*", "D02*")
                break
        else:
            self.fail("No strobe trace on In5.Cu")
        p.write_text("\n".join(lines))
        with self.assertRaisesRegex(ValueError, "No complete route|active layers"):
            v.measure(self.path, v.HERE / "routes.csv")


if __name__ == "__main__":
    unittest.main()
