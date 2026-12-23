"""Set GERBER_JOB_DIR, POSITION_CSV and IPC_2581 to test a real set of exports."""

from collections import Counter
import os
import re
import tempfile
import unittest
from pathlib import Path

import build
import processor
import stencil


def references(rows):
    return {key: r["Population"] for r in rows for key in r["References"].split()}


class Population(unittest.TestCase):
    def setUp(self):
        self.bom = build.rows(build.HERE / "bom.csv")

    def test_link_pair(self):
        expected = build.parts(self.bom)
        for kind, skip in build.BUILDS.items():
            result = build.variant_bom(self.bom, build.DEFAULT_DNP | skip)
            self.assertEqual(sum(int(row["Quantity"]) for row in result), len(expected))
            self.assertEqual(
                references(result),
                {
                    k: (
                        "DNP"
                        if kind == "1r-bench" and k in {"L304", "L305"}
                        else row["Population"]
                    )
                    for k, row in expected.items()
                },
            )

    def test_clock_parts(self):
        for ref in (
            "C338",
            "C339",
            "C340",
            "L302",
            "L303",
            "L304",
            "L305",
            "L306",
            "L307",
        ):
            rows = [row.copy() for row in self.bom]
            build.parts(rows)[ref]["MPN"] = "0402WGF0000TCE"
            with self.assertRaisesRegex(ValueError, "Check clock"):
                build.parts(rows)

    def test_missing_order_code(self):
        self.bom[0]["MPN"] = ""
        with self.assertRaises(ValueError):
            build.parts(self.bom)

    def test_duplicate(self):
        with self.assertRaises(ValueError):
            build.parts(self.bom + self.bom[:1])


@unittest.skipUnless(
    all(os.environ.get(v) for v in ("GERBER_JOB_DIR", "POSITION_CSV", "IPC_2581")),
    "Supply original KiCad exports",
)
class Exports(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.root = Path(os.environ["GERBER_JOB_DIR"])
        cls.pos = Path(os.environ["POSITION_CSV"])
        cls.ipc = Path(os.environ["IPC_2581"])
        cls.back = (cls.root / "blackpants-B_Paste.gbp").read_text()
        cls.drills = stencil.read_drills(cls.root)
        cls.placed = {s["Ref"] for s in build.rows(cls.pos) if s["Side"] == "bottom"}

    def test_end_to_end(self):
        with tempfile.TemporaryDirectory() as tmp:
            for label, count in (("2r", 521), ("1r-bench", 519)):
                out = Path(tmp) / label
                result = build.build(self.root, self.pos, self.ipc, label, out)
                self.assertEqual(result["smt"], count)
                self.assertEqual(result["U201"]["balls"], 522)
                self.assertEqual(result["U201"]["closest_drill_ball"], "C26")
                self.assertGreaterEqual(
                    result["U201"]["min_drill_to_opening_mm"], 0.072
                )
                self.assertEqual(
                    result["bottom"]["removed"],
                    dict(coincident=4, shell=8, holder=4, DNP=8),
                )
                self.assertEqual(result["bottom"]["openings"], 1527)
                self.assertEqual(
                    result["top"]["openings"], 720 if label == "2r" else 716
                )
                # The rotated CKE shunt contributes two more apertures in both builds.
                (front,) = out.glob("*-F_Paste.gtp")
                self.assertIn(
                    "%TO.C,C340*%\nX76159081Y-51740919D03*\nX76540919Y-51359081D03*",
                    front.read_text(),
                )
                (rear,) = out.glob("*-B_Paste.gbp")
                # A component attribute alone draws no paste. Check the flashes
                # and regions, including parts dropped for each population.
                top = Counter(o.ref for o in stencil.parse(front.read_text(), "top"))
                bottom = Counter(
                    o.ref for o in stencil.parse(rear.read_text(), "bottom")
                )
                self.assertFalse(set(top) & set(bottom))
                self.assertEqual(top["U701"], 44)
                self.assertEqual(top["U802"], 5)
                self.assertEqual(top["J801"], 32)
                self.assertEqual(top["C501"], 2)
                self.assertEqual(top["C553"], 2)
                self.assertEqual(bottom["D801"], 2)
                self.assertEqual(bottom["U801"], 6)
                self.assertFalse(top["DS801"] or bottom["DS801"])
                # Contact 1 is on the high board-Y end of the top contact socket.
                pads = [
                    obj.polygon for obj in stencil.parse(front.read_text(), "top")
                    if obj.ref == "J801"
                ]
                contacts = [
                    (round(p.centroid.x, 4), round(p.centroid.y, 4)) for p in pads
                    if abs((p.bounds[3] - p.bounds[1]) - 0.30) < 1e-6
                ]
                self.assertEqual(
                    sorted(contacts), [(91.905, -78.75 + 0.5 * i) for i in range(30)]
                )
                self.assertEqual(top["Q905"], 3)
                self.assertEqual(top["Q301"], 3)
                self.assertEqual(top["U305"], 6)

                # The two wide USON contacts require independent paste
                # apertures, each 90% of the copper width across the pitch.
                def apertures(ref, side="top"):
                    result = Counter()
                    image = front if side == "top" else rear
                    for obj in stencil.parse(image.read_text(), side):
                        if obj.ref == ref:
                            x0, y0, x1, y1 = obj.polygon.bounds
                            result[round(x1 - x0, 5), round(y1 - y0, 5)] += 1
                    return result

                self.assertEqual(apertures("U306"), {(0.565, 0.2): 8, (0.565, 0.36): 2})
                for shunt in ("R336", "R337"):
                    self.assertEqual(apertures(shunt), {(1.01, 1.01): 2})
                for shunt in ("R346", "R347"):
                    self.assertEqual(apertures(shunt), {(1.02, 1.27): 2})
                for coil in ("L501", "L502", "L503"):
                    self.assertEqual(apertures(coil, "bottom"), {(0.95, 2.1): 2})
                # LQFP-48 has no QFN thermal pad or central window panes.
                self.assertEqual(
                    apertures("U1", "bottom"), {(1.475, 0.3): 24, (0.3, 1.475): 24}
                )
                self.assertEqual(apertures("U102", "bottom"), {(1.025, 0.35): 5})
                self.assertEqual(apertures("U922"), {(1.325, 0.6): 6})
                self.assertEqual(apertures("U923"), {(0.35, 1.025): 5})
                self.assertEqual(apertures("C925"), {(0.56, 0.62): 2})
                # Cjiang FTC201610S, HoLLR1206 and TI DBZ0003A land patterns.
                for side, source, ref, targets in (
                    (
                        "top",
                        front,
                        "L301",
                        [(94.60, -50.26, 0.8, 1.7), (95.90, -50.26, 0.8, 1.7)],
                    ),
                    (
                        "bottom",
                        rear,
                        "L902",
                        [(89.45, -85.13, 1.7, 0.8), (89.45, -83.83, 1.7, 0.8)],
                    ),
                    (
                        "top", front, "R940",
                        [(47.2, -173.425, 1.8, 1.0), (47.2, -170.125, 1.8, 1.0)],
                    ),
                    (
                        "bottom", rear, "R960",
                        [(32.87, -125.0575, 1.8, 1.0), (32.87, -121.7575, 1.8, 1.0)],
                    ),
                    (
                        "bottom", rear, "U8",
                        [(74.45, -94.59, 0.6, 1.3), (75.4, -92.49, 0.6, 1.3),
                         (76.35, -94.59, 0.6, 1.3)],
                    ),
                ):
                    lands = []
                    for obj in stencil.parse(source.read_text(), side):
                        if obj.ref == ref:
                            x0, y0, x1, y1 = obj.polygon.bounds
                            lands.append(
                                tuple(
                                    round(x, 5)
                                    for x in (
                                        (x0 + x1) / 2,
                                        (y0 + y1) / 2,
                                        x1 - x0,
                                        y1 - y0,
                                    )
                                )
                            )
                    self.assertEqual(sorted(lands), targets)
                self.assertEqual(bottom["Q906"], 3)
                self.assertEqual(
                    result["top"]["removed"], {"DNP": 6 if label == "2r" else 10}
                )
                for key in ("R210", "D702", "C708", "R720", "R996", "D909"):
                    self.assertEqual(top[key], 2, key)
                for key in ("R721", "C705", "C706", "R204", "R205", "R997", "D910"):
                    self.assertEqual(bottom[key], 2, key)
                self.assertIn(
                    "%TO.C,R210*%\nX61055000Y-58225000D03*\nX60035000Y-58225000D03*",
                    front.read_text(),
                )
                actual = references(build.rows(out / "bom.csv"))
                placed = {p["Ref"] for p in build.rows(out / "place.csv")}
                self.assertEqual(
                    placed | stencil.POST_REFLOW,
                    {k for k, v in actual.items() if v == "Fit"},
                )
                self.assertFalse(placed & stencil.POST_REFLOW)
                self.assertEqual(placed, set(top) | set(bottom))
                self.assertTrue(
                    {
                        "U919",
                        "U920",
                        "U921",
                        "R986",
                        "R987",
                        "C993",
                        "U802",
                        "C803",
                        "C804",
                        "R803",
                        "R804",
                        "C534",
                    }
                    <= (placed - self.placed)
                )
                self.assertTrue(
                    {"C338", "C339", "C340", "L302", "L303", "L306", "L307"} <= placed
                )
                self.assertEqual(
                    placed & build.LINKS, build.LINKS if label == "2r" else set()
                )
                self.assertEqual(len(placed), count)
                cpl = build.rows(out / "jlc-cpl.csv")
                self.assertEqual(len(cpl), count)
                self.assertEqual({p["Designator"] for p in cpl}, placed)
                raw = {p["Ref"]: p for p in build.rows(self.pos)}
                for part in cpl:
                    pos = raw[part["Designator"]]
                    self.assertEqual(
                        [part[c] for c in ("Mid X", "Mid Y", "Rotation", "Layer")],
                        [pos[c] for c in ("PosX", "PosY", "Rot", "Side")],
                    )
                bill = build.parts(build.rows(build.HERE / "bom.csv"))
                matched = {}
                for part in build.rows(out / "jlc-bom.csv"):
                    refs = part["Designator"].split(",")
                    self.assertEqual(int(part["Quantity"]), len(refs))
                    for ref in refs:
                        self.assertNotIn(ref, matched)
                        self.assertEqual(part["LCSC Part #"], bill[ref]["LCSC"])
                        matched[ref] = part["MPN"]
                self.assertEqual(matched, {k: bill[k]["MPN"] for k in placed})
                self.assertEqual(
                    result["smt_without_lcsc"],
                    sorted(k for k in placed if not bill[k]["LCSC"]),
                )
                self.assertEqual(matched["J801"], "AFC07-S30ECA-00")
                self.assertNotIn("DS801", matched)
                display = next(p for p in build.rows(out / "secondary.csv") if p["Ref"] == "DS801")
                self.assertEqual(display["MPN"], "W395HDC001-A")
                self.assertEqual(display["Side"], "top")
                self.assertEqual((float(display["PosX"]), float(display["PosY"])), (75.0, -71.5))
                self.assertEqual(matched["U201"], "A523H00X0000")
                self.assertEqual(result["smt_without_lcsc"], ["U201"])
                self.assertEqual(
                    {p["Ref"] for p in build.rows(out / "secondary.csv")},
                    stencil.POST_REFLOW | build.TAB_JOINTS.keys(),
                )
                self.assertEqual(len(build.rows(out / "fiducials.csv")), 8)
                # These are the review files a purchaser sees. Verify every
                # field against a build from this variant's current exports.
                for name in ("jlc-bom.csv", "jlc-cpl.csv", "secondary.csv"):
                    saved = build.HERE / "jlcpcb" / label / name
                    self.assertEqual(
                        (out / name).read_bytes(),
                        saved.read_bytes(),
                        f"Stale assembly data in {saved}",
                    )
                # The build must refuse a second run over an existing directory.
                with self.assertRaises(ValueError):
                    build.build(self.root, self.pos, self.ipc, label, out)

    def reject(self, src, message):
        self.assertNotEqual(src, self.back)
        with self.assertRaisesRegex(ValueError, message):
            stencil.prepare(src, "bottom", self.placed, build.DEFAULT_DNP, self.drills)

    def test_processor_frame(self):
        balls = processor.ball_positions()
        self.assertEqual(balls["A1"], ("GND_A1", (55100505, -54000000)))
        self.assertEqual(balls["AJ1"][1], (65000000, -44100505))
        text = (self.root / "blackpants-B_Cu.gbl").read_text()
        for old, new in (
            ("A1,GND_A1", "A2,GND_A2"),
            ("F14,NC_F14", "F14,GND_F14"),
            ("X55100505Y-54000000D03*", "X74899495Y-54000000D03*"),
        ):
            self.assertTrue(old in text, old)
            with self.assertRaisesRegex(ValueError, "U201"):
                processor.inspect(text.replace(old, new), processor.COPPER, balls)

    def test_processor_openings(self):
        balls = processor.ball_positions()
        mask = (self.root / "blackpants-B_Mask.gbs").read_text()
        for text, layer, old, new in [
            (self.back, processor.PASTE, "C,0.320000", "C,0.270000"),
            (mask, processor.MASK, "C,0.350000", "C,0.370000"),
            (
                mask,
                processor.MASK,
                "X55100505Y-54000000D03*",
                "X55100500Y-54000000D03*",
            ),
            (mask, processor.MASK, "X55100505Y-54000000D03*\n", ""),
        ]:
            self.assertTrue(old in text, old)
            with self.assertRaisesRegex(ValueError, "U201"):
                processor.inspect(text.replace(old, new), layer, balls)

    def test_bad_header(self):
        self.reject(self.back.replace("%MOMM*%", "%MOIN*%"), "missing|Missing")
        self.reject(self.back.replace("%LPD*%", "%LPD*%\n%LPC*%"), "transform")

    def test_new_command(self):
        self.reject(self.back.replace("M02*", "G03*\nM02*"), "instruction")

    def test_missing_socket_pin(self):
        src, n = re.subn(
            r"(%TO.C,J301\*%[^%]+?)X\d+Y-?\d+D03\*\n", r"\1", self.back, count=1
        )
        self.assertEqual(n, 1)
        self.reject(src, "J301")

    def test_missing_shell_drill(self):
        trimmed = [d for d in self.drills if d[3] != 0.60]
        with self.assertRaisesRegex(ValueError, "USB"):
            stencil.prepare(
                self.back, "bottom", self.placed, build.DEFAULT_DNP, trimmed
            )

    def test_shifted_processor(self):
        src, n = re.subn(
            r"(%TO.C,U201\*%[^%]*?)X\d+Y-?\d+D03\*",
            r"\1X111050000Y-91900000D03*",
            self.back,
            count=1,
        )
        self.assertEqual(n, 1)
        self.reject(src, "hole under U201")

    def test_positions(self):
        bill = build.parts(build.rows(build.HERE / "bom.csv"))
        for field, value in [("Rot", "45"), ("Side", "top"), ("PosY", "-53.99")]:
            positions = build.rows(self.pos)
            next(row for row in positions if row["Ref"] == "U201")[field] = value
            with self.assertRaisesRegex(ValueError, "U201"):
                build.check_positions(bill, positions, self.ipc)

    def test_display_not_in_smt(self):
        bill = build.parts(build.rows(build.HERE / "bom.csv"))
        with self.assertRaisesRegex(ValueError, "DS801"):
            build.check_positions(bill, build.rows(self.pos) + [build.lcd_position()], self.ipc)

    def test_wrong_supplier_code(self):
        bill = build.parts(build.rows(build.HERE / "bom.csv"))
        bill["J801"]["LCSC"] = "C262569"
        with self.assertRaisesRegex(ValueError, "J801"):
            build.check_positions(bill, build.rows(self.pos), self.ipc)

    def test_wrong_order_code(self):
        bill = build.parts(build.rows(build.HERE / "bom.csv"))
        bill["J301"]["MPN"] = "2013289-2"
        with self.assertRaisesRegex(ValueError, "J301"):
            build.check_positions(bill, build.rows(self.pos), self.ipc)

    def test_wrong_paste_origin(self):
        positions = {p["Ref"]: p for p in build.rows(self.pos)}
        positions["J301"]["PosX"] = "75.3"
        with self.assertRaisesRegex(ValueError, "J301"):
            build.check_origins(self.back, "bottom", positions)


if __name__ == "__main__":
    unittest.main()
