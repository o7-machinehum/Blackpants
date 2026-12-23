"""Geometric faults and real D3-02 artwork mutations on private copies."""

import os
from pathlib import Path
import shutil
import tempfile
import unittest
from shapely import box, LineString, Point
import verify_sdio as sd


class Coverage(unittest.TestCase):
    def test_local_planes(self):
        full = box(-1, -1, 21, 1)
        planes = {1: full, 2: full, 3: full}
        trace = LineString([(0, 0), (20, 0)])
        ground = [Point(0.6, 0.8), Point(20.0, 1.0)]
        self.assertEqual(sd.check_reference(planes, ground, trace, "CLK"), [1.0, 1.0])
        for layer, offset, why in (
            (1, 0.04, "Void"),
            (3, -0.05, "Void"),
            (2, 0.26, "guard"),
            (2, -0.26, "guard"),
        ):
            notch = box(8, offset - 0.004, 8.5, offset + 0.004)
            with (
                self.subTest(layer=layer, offset=offset),
                self.assertRaisesRegex(ValueError, why),
            ):
                sd.check_reference(planes | {layer: full - notch}, ground, trace, "CLK")
        with self.assertRaisesRegex(ValueError, "stitch"):
            sd.check_reference(planes, ground[:1], trace, "CMD")

    def test_mixed_planes_do_not_count_supply_as_ground(self):
        header = "%MOMM*%\n%FSLAX46Y46*%\n"

        def square(net, x):
            return (
                f"%TO.N,{net}*%\nG36*\nX{x}Y0D02*\nX{x}Y-1000000D01*\n"
                f"X{x + 1000000}Y-1000000D01*\nX{x + 1000000}Y0D01*\nX{x}Y0D01*\nG37*\n%TD*%\n"
            )

        src = header + square("GND", 0) + square("VBAT", 2000000)
        with self.assertRaisesRegex(ValueError, "unsplit"):
            sd.plane(src)
        self.assertAlmostEqual(sd.plane(src, mixed=True).area, 1.0)


@unittest.skipUnless(os.getenv("GERBER_JOB_DIR"), "Requires the D3-02 X2 and PTH job")
class Plots(unittest.TestCase):
    def setUp(self):
        self.src = Path(os.environ["GERBER_JOB_DIR"])
        self.files, _ = sd.copper.read_job(self.src)

    def mutate(self, file, before, after, message):
        with tempfile.TemporaryDirectory() as t:
            folder = Path(t)
            for src in [
                *self.files.values(),
                *self.src.glob("*.gbrjob"),
                *self.src.glob("*-PTH.drl"),
            ]:
                shutil.copyfile(src, folder / src.name)
            target = folder / file.name
            source = target.read_text()
            self.assertEqual(source.count(before), 1)
            target.write_text(source.replace(before, after))
            with self.assertRaisesRegex(ValueError, message):
                sd.inspect(folder)

    def test_actual(self):
        rows = sd.inspect(self.src)
        self.assertEqual(len(rows), 6)
        for field, limit in [("total_mm", 0.001), ("flight_est_ps", 3.5)]:
            data = [r[field] for r in rows]
            self.assertLess(max(data) - min(data), limit)
        for r in rows:
            self.assertAlmostEqual(r["total_mm"], 37.7528, places=4)
            self.assertAlmostEqual(r["via_mm"], 1.53396)
            self.assertEqual(r["vias"], 2)
            self.assertLess(r["carrier_tracks_pf"], 3.4)
            self.assertGreater(r["inner_gap_mm"], 0.225)
            self.assertGreater(r["rear_gap_mm"], 0.173)
            self.assertGreater(r["resistor_gap_mm"], 0.22)
            self.assertGreaterEqual(r["ball_gap_mm"], 0.0762)

    def test_detached_pullup(self):
        self.mutate(
            self.files[7],
            "X56924841Y-46900648D03*",
            "X55924841Y-46900648D03*",
            "R721 is off path",
        )

    def test_crossed_data(self):
        self.mutate(
            self.files[7],
            "%TO.P,U201,T2,PG5_T2*%",
            "%TO.P,U201,ZZ,PG5_T2*%",
            "Missing U201.T2",
        )

    def test_clock_branch(self):
        s = "X46800000Y-49790000D01*"
        self.mutate(self.files[2], s, s + "\nX46800000Y-49550000D01*", "Branched")

    def test_missing_drill(self):
        self.mutate(next(self.src.glob("*-PTH.drl")), "X46.8Y-53.25\n", "", "via drill")

    def test_gap_on_inner_clock(self):
        self.mutate(
            self.files[2],
            "X46800000Y-49790000D01*",
            "X46800000Y-49740000D01*",
            "No complete route",
        )


if __name__ == "__main__":
    unittest.main()
