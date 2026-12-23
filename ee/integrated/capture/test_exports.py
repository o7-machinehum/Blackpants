"""Negative checks operate only on temporary data or parsed export objects."""

import os
import unittest
from pathlib import Path

from verify_exports import (
    Circuit,
    ROOT,
    check_design,
    check_pin_names,
    artwork,
    ipc,
    verify,
)

SCHEMATIC = os.environ.get("SCHEMATIC_XML")
PLOTS = os.environ.get("GERBER_JOB_DIR")
IPC = os.environ.get("IPC_2581")


@unittest.skipUnless(SCHEMATIC, "Set SCHEMATIC_XML to a fresh KiCad XML netlist")
class Pinout(unittest.TestCase):
    def setUp(self):
        self.b = Circuit(Path(SCHEMATIC))
        check_design(self.b)

    def swap(self, left, right):
        # Preserve the overall number of pins on each net.
        a, b = tuple(left.split(".")), tuple(right.split("."))
        x, y = self.b.pins[a], self.b.pins[b]
        self.assertNotEqual(x, y)
        self.b.nets[x].remove(a)
        self.b.nets[y].remove(b)
        self.b.nets[x].add(b)
        self.b.nets[y].add(a)
        self.b.pins[a], self.b.pins[b] = y, x

    def test_swapped_pairs(self):
        for a, b in [
            ("U304.1", "U304.6"),
            ("U304.3", "U304.4"),
            ("U304.4", "U304.5"),
            ("R334.1", "R335.2"),
            ("C341.1", "C341.2"),
            ("C340.1", "C340.2"),
            ("C331.1", "C326.1"),
            ("C501.1", "C502.1"),
            ("C553.1", "C505.1"),
            ("J301.203", "J301.204"),
            ("R336.2", "R337.2"),
            ("R338.1", "R339.1"),
            ("R341.1", "R342.1"),
            ("C342.1", "C342.2"),
            ("U305.3", "U305.4"),
            ("U306.2", "U306.9"),
            ("U306.6", "U306.10"),
            ("U306.4", "U306.7"),
            ("Q301.3", "Q301.2"),
            ("U302.3", "U302.8"),
            ("U303.7", "U303.6"),
            ("C347.1", "C347.2"),
            ("C333.1", "C551.1"),
            ("C545.1", "C515.1"),
            ("C533.1", "C525.1"),
            ("U802.1", "U802.4"),
            ("U802.2", "U802.5"),
            ("U802.5", "U802.3"),
            ("U501.24", "U501.27"),
            ("U501.24", "U501.23"),
            ("C532.1", "C534.1"),
            ("U801.4", "U801.6"),
            ("U801.1", "U801.5"),
            ("D801.2", "D801.1"),
            ("L801.1", "L801.2"),
            ("J801.1", "J801.3"),
            ("J801.2", "J801.4"),
            ("J801.20", "J801.21"),
            ("J801.22", "J801.23"),
            ("J801.25", "J801.30"),
            ("U201.J29", "U201.K27"),
            ("R803.1", "R804.1"),
            ("U501.27", "U501.26"),
            ("J801.15", "J105.4"),
            ("J801.11", "J801.12"),
            ("J801.14", "J801.15"),
            ("J801.17", "J801.18"),
            ("C339.2", "C338.2"),
            ("L306.2", "L307.2"),
            ("L306.1", "L307.1"),
            ("J301.101", "J301.102"),
            ("J301.101", "J301.103"),
            ("J301.97", "J301.91"),
            ("J301.119", "J301.107"),
            ("J301.64", "J301.62"),
            ("J301.200", "J301.202"),
            ("J301.1", "J301.126"),
            ("J301.114", "J301.121"),
            ("J301.45", "J301.47"),
            ("J301.4", "J301.129"),
            ("U201.A24", "U201.B24"),
            ("J101.A6", "J101.A7"),
            ("J101.A5", "J101.B5"),
            ("U501.4", "U501.5"),
            ("U501.28", "U501.19"),
            ("U501.33", "U501.30"),
            ("U502.1", "U502.4"),
            ("U502.18", "U502.19"),
            ("U502.7", "U502.8"),
            ("U502.11", "U502.10"),
            ("U502.11", "U501.37"),
            ("R506.1", "R503.1"),
            ("U502.14", "U502.13"),
            ("L504.2", "L502.2"),
            ("U201.H15", "U201.H14"),
            ("U201.B14", "U201.E16"),
            ("U201.T16", "U201.N19"),
            ("U201.AH7", "U201.AJ7"),
            ("U201.W10", "U201.M19"),
            ("U201.Y14", "U201.AA21"),
            ("U917.3", "U917.1"),
            ("U201.A28", "U201.G29"),
            ("U918.1", "U918.3"),
            ("U918.3", "U918.6"),
            ("U919.2", "U919.1"),
            ("U919.13", "U919.14"),
            ("U919.4", "U919.5"),
            ("U919.6", "U919.7"),
            ("U919.8", "U919.9"),
            ("U919.10", "U919.11"),
            ("U920.3", "U920.2"),
            ("U920.4", "U920.6"),
            ("U921.1", "U921.2"),
            ("R986.1", "R987.1"),
            ("R991.2", "R992.2"),
            ("R121.1", "R121.2"),
            ("R935.1", "R937.1"),
            ("U910.1", "U910.2"),
            ("U102.4", "U102.2"),
            ("U102.1", "U102.3"),
            ("C123.1", "C122.1"),
            ("R123.1", "R124.2"),
            ("R125.2", "R125.1"),
            ("U701.42", "U701.43"),
            ("U701.41", "U701.44"),
            ("U701.24", "U701.20"),
            ("U701.9", "U701.22"),
            ("D701.1", "C701.1"),
            ("C708.1", "C706.1"),
            ("R720.1", "R720.2"),
            ("R721.2", "R710.2"),
            ("R712.2", "R711.2"),
            ("R713.2", "R714.2"),
            ("R718.1", "R715.1"),
            ("U901.9", "U901.10"),
            ("U901.6", "U901.7"),
            ("R6.1", "R922.1"),
            ("U7.1", "L902.2"),
            ("U7.4", "U7.3"),
            ("U7.2", "U7.5"),
            ("R924.2", "R920.2"),
            ("R924.1", "R924.2"),
            ("R928.1", "R928.2"),
            ("R315.1", "R315.2"),
            ("R314.1", "R314.2"),
            ("R925.1", "R925.2"),
            ("R926.1", "R926.2"),
            ("R927.1", "R927.2"),
            ("U7.1", "U901.3"),
            ("U7.8", "U7.3"),
            ("U922.1", "U922.5"),
            ("U922.2", "U922.3"),
            ("U923.4", "U923.1"),
            ("U923.3", "U923.5"),
            ("C925.1", "C925.2"),
            ("U1.7", "U1.8"),
            ("R33.1", "R33.2"),
            ("U1.44", "J3.1"),
            ("J3.2", "J3.4"),
            ("U501.38", "U501.37"),
            ("U922.3", "U922.4"),
            ("U922.4", "U922.6"),
            ("U3.26", "U3.27"),
            ("U3.22", "U3.24"),
            ("U3.8", "U3.11"),
            ("U3.17", "U3.21"),
            ("U4.1", "U4.4"),
            ("R35.1", "R36.1"),
            ("J4.1", "J5.1"),
            ("U1.32", "U1.33"),
            ("U6.4", "U6.6"),
            ("U5.4", "U5.6"),
            ("U3.33", "U3.32"),
            ("U913.4", "U914.4"),
            ("U911.6", "U911.5"),
            ("U912.1", "U912.2"),
            ("U911.3", "U911.7"),
            ("R943.1", "R963.1"),
            ("Q901.2", "Q901.3"),
            ("Q904.2", "Q904.3"),
            ("Q905.1", "Q905.3"),
            ("Q906.2", "Q906.3"),
            ("D909.1", "D909.2"),
            ("D910.1", "D910.2"),
            ("R950.1", "U913.10"),
            ("R970.1", "U914.10"),
            ("R996.1", "R997.1"),
            ("R980.1", "R983.1"),
            ("D906.1", "D906.2"),
            ("D901.2", "D901.1"),
            ("U915.1", "U915.6"),
            ("U916.4", "U916.5"),
            ("U914.7", "U914.8"),
            ("U913.6", "U913.9"),
            ("F1.2", "F2.2"),
        ]:
            with self.subTest(a=a, b=b):
                self.swap(a, b)
                with self.assertRaises(ValueError):
                    check_design(self.b)
                self.swap(a, b)

    def test_every_socket_contact(self):
        for n in range(1, 205):
            with self.subTest(n=n):
                key = ("J301", str(n))
                name = self.b.pins.pop(key)
                with self.assertRaises(ValueError):
                    check_design(self.b)
                self.b.pins[key] = name

    def test_cell_crossfeed(self):
        self.b.nets[self.b.net("F1.2")].add(("BT2", "1"))
        with self.assertRaises(ValueError):
            check_design(self.b)

    def test_aux_irq_pullup(self):
        for path in ("value", "fields/field[@name='MPN']"):
            with self.subTest(path=path):
                entry = self.b.parts["R506"].find(path)
                saved = entry.text
                try:
                    entry.text = "0"
                    with self.assertRaises(ValueError):
                        check_design(self.b)
                finally:
                    entry.text = saved

    def test_cc_interlock_limits(self):
        for r in "R121 R122 R986 R987 R988 R989 R990 R991 R992 R993 R994 R995 C990 C991 C993 U919 U920 U921".split():
            for path in ("value", "fields/field[@name='MPN']"):
                with self.subTest(ref=r, field=path):
                    entry = self.b.parts[r].find(path)
                    saved = entry.text
                    try:
                        entry.text = "0"
                        with self.assertRaises(ValueError):
                            check_design(self.b)
                    finally:
                        entry.text = saved

    def test_charge_detection_parts(self):
        for r in ("Q905", "D910", "R996", "R970", "R980", "R983"):
            with self.subTest(ref=r):
                entry = self.b.parts[r].find("fields/field[@name='MPN']")
                saved = entry.text
                try:
                    entry.text = "substitution"
                    with self.assertRaises(ValueError):
                        check_design(self.b)
                finally:
                    entry.text = saved

    def test_battery_values(self):
        for ref in (
            "R941",
            "R942",
            "R943",
            "R944",
            "R961",
            "R962",
            "R963",
            "R964",
            "R946",
            "R967",
            "R948",
            "R969",
            "R950",
            "R974",
            "R955",
            "C946",
            "C963",
            "F2",
            "R980",
            "R983",
            "D909",
            "R997",
            "Q906",
            "R984",
        ):
            with self.subTest(ref=ref):
                value = self.b.parts[ref].find("value")
                saved = value.text
                value.text = "0"
                with self.assertRaises(ValueError):
                    check_design(self.b)
                value.text = saved

    def test_removed_order_code(self):
        bill = ROOT / "assembly/bom.csv"
        self.b.check_bom(bill)
        self.b.parts["U303"].find("fields/field[@name='MPN']").text = ""
        with self.assertRaises(ValueError):
            self.b.check_bom(bill)

    def test_wrong_assembly(self):
        self.b.dnp.add("L304")
        with self.assertRaises(ValueError):
            check_design(self.b)

    def test_unused_byte_bias(self):
        for number in (*range(310, 314), *range(323, 331)):
            r = f"R{number}"
            value = self.b.parts[r].find("value")
            self.assertEqual(value.text, "100")
            with self.subTest(ref=r):
                value.text = "240"
                with self.assertRaises(ValueError):
                    check_design(self.b)
                value.text = "100"

    def test_voltage_monitor_tolerance(self):
        for ref in [
            "R314",
            "R315",
            "R316",
            "U304",
            "R334",
            "R335",
            "R920",
            "R921",
            "R922",
            "R924",
            "R925",
            "R926",
            "R928",
        ]:
            node = self.b.parts[ref].find("fields/field[@name='MPN']")
            order_code = node.text
            with self.subTest(ref=ref):
                node.text = "different tolerance"
                with self.assertRaises(ValueError):
                    check_design(self.b)
                node.text = order_code

    def test_high_impedance_vbus_divider(self):
        self.b.parts["R123"].find("value").text = "100k"
        self.b.parts["R124"].find("value").text = "150k"
        with self.assertRaises(ValueError):
            check_design(self.b)

    def test_enable_polarity(self):
        self.b.names["U305", "5"] = "~{EN}_5"
        with self.assertRaises(ValueError):
            check_design(self.b)

    def test_termination_substitution(self):
        for ref in ["U305", "U306", "Q301", *(f"R{i}" for i in range(336, 352))]:
            with self.subTest(ref=ref):
                field = self.b.parts[ref].find("fields/field[@name='MPN']")
                saved = field.text
                field.text = "unqualified"
                with self.assertRaises(ValueError):
                    check_design(self.b)
                field.text = saved

    def test_capacitor_substitution(self):
        for r in [
            "C341",
            "C525",
            "C920",
            "C543",
            "C310",
            "C329",
            "C331",
            "C336",
            "C28",
            "C29",
            "C250",
            "C251",
            "C342",
            "C343",
            "C344",
            "C345",
            "C346",
            "C347",
            "C333",
            "C532",
            "C706",
            "C802",
            "C44",
            "C32",
            "D22",
            "R802",
            "DS801",
            "J801",
            "J701",
            "U801",
            "U802",
            "L3",
            "C304",
            "C319",
            "C321",
            "C316",
            "C121",
            "C501",
            "C553",
            "C930",
        ]:
            with self.subTest(r=r):
                field = self.b.parts[r].find("fields/field[@name='MPN']")
                saved = field.text
                field.text = "unqualified"
                with self.assertRaises(ValueError):
                    check_design(self.b)
                field.text = saved

    def test_wrong_id(self):
        self.b.parts["R214"].find("value").text = "2.7k / 1%"
        with self.assertRaises(ValueError):
            check_design(self.b)

    def test_bom_and_components(self):
        del self.b.parts["F1"]
        with self.assertRaises(ValueError):
            self.b.check_bom(ROOT / "assembly/bom.csv")


@unittest.skipUnless(
    SCHEMATIC and PLOTS and IPC, "Set SCHEMATIC_XML, GERBER_JOB_DIR and IPC_2581"
)
class Artwork(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.board = Circuit(Path(SCHEMATIC))
        cls.plots = artwork(Path(PLOTS))
        cls.parts, cls.pads = ipc(Path(IPC))

    def test_match(self):
        verify(Path(SCHEMATIC), Path(IPC), Path(PLOTS), ROOT / "assembly/bom.csv")

    def test_lost_contact(self):
        for name, source in [("X2", self.plots), ("IPC-2581", self.pads)]:
            bad = dict(source)
            del bad["J301", "101"]
            with self.assertRaises(ValueError):
                check_pin_names(name, bad, self.board.on_board)

    def test_multiple_nets(self):
        for name, source in [("X2", self.plots), ("IPC-2581", self.pads)]:
            key = ("R319", "1")
            with self.assertRaises(ValueError):
                check_pin_names(
                    name, source | {key: source[key] | {"GND"}}, self.board.on_board
                )

    def test_mechanical_copper(self):
        for name, source, key in [
            ("X2", self.plots, ("H1", "1")),
            ("IPC-2581", self.pads, ("J301", "PAD1")),
        ]:
            with self.assertRaises(ValueError):
                check_pin_names(name, source | {key: {"VBUS"}}, self.board.on_board)


if __name__ == "__main__":
    unittest.main()
