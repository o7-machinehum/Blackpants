"""Check the allocations used to reduce the D3-02 copper and compare exports."""

import csv
import json
import os
from pathlib import Path
from types import SimpleNamespace
import unittest

import numpy as np

import carrier_drop as carrier
import cell_drop
import core_drop
import core_extract
import input_drop
import ldo_drop

HERE = Path(__file__).resolve().parent


def table(name):
    with (HERE / name).open(newline="") as f:
        return list(csv.DictReader(f))


class Distribution(unittest.TestCase):
    def test_socket_port_reduction(self):
        # The contacts come from the plotted-land matrices. Keep the 10 mA
        # SPD return even as the variable module current moves to the ports.
        def contacts(name):
            row = table(f"socket/18um/{name}_mohm.csv")[0]
            return [p for p in row if p.startswith("J301.")]

        vdd, gnd = contacts("vcc_dram"), contacts("gnd")
        groups = [["U201.1", "U201.2"], gnd, ["panel"], ["U701.3"], ["U1.1"]]
        art = SimpleNamespace(pads={carrier.VDD: [*vdd, *groups[0]]})
        for net, pads in [(carrier.VDD, vdd), ("GND", gnd)]:
            anchor, taps = carrier.RAILS[net]
            pins, ports, cases, amps = carrier.port_cases(art, groups, net)
            self.assertEqual(pins, pads)
            self.assertTrue(set(taps) <= set(ports))
            self.assertEqual(len(cases), len(pads) + 24)
            for case in cases:
                self.assertAlmostEqual(sum(case.values()), 0.0)
                self.assertTrue(set(case) <= set(ports))
            for p, currents in zip(pads, cases[: len(pads)], strict=True):
                self.assertEqual(currents, {p: 1.0, anchor: -1.0})
            for s, fixed, current in zip(
                carrier.CASES, cases[len(pads) :], amps, strict=True
            ):
                vtt, _, end, _ = s
                if net == carrier.VDD:
                    self.assertAlmostEqual(current, 2.4)
                    self.assertAlmostEqual(current - fixed[anchor], 2.983053 + abs(vtt))
                    self.assertAlmostEqual(fixed["U303.2"], max(0.0, vtt))
                else:
                    self.assertAlmostEqual(
                        current, 2.4212 + (vtt if end == "J301" else 0.0)
                    )
                    self.assertAlmostEqual(sum(fixed[p] for p in pads), 0.010)
                    restored = fixed.copy()
                    restored[anchor] -= current
                    ldo_drop.share(restored, pads, current)
                    full = ldo_drop.returns(groups, s)
                    for p in set(full) | set(restored):
                        self.assertAlmostEqual(full.get(p, 0.0), restored.get(p, 0.0))

    def test_input_currents(self):
        expected = {
            "VBUS": 1.898256,
            input_drop.CHARGER: 0.898256,
            "+5V": 0.715,
            "VCC_3V3": 1.0,
            "VSYS": 4.69,
            "VBAT": 4.69,
        }
        self.assertEqual(expected.keys(), input_drop.CASES.keys())
        for net, (sources, loads, _) in input_drop.CASES.items():
            self.assertTrue(set(sources).isdisjoint(loads))
            self.assertAlmostEqual(sum(loads.values()), expected[net])
        self.assertAlmostEqual(
            input_drop.CASES["VBUS"][1]["U910.5"], sum(input_drop.FEED.values())
        )

    def test_core_banks(self):
        seen = set()
        for r in core_drop.read():
            _, count, amps, _, _ = core_extract.RAILS[r.rail]
            self.assertEqual((len(r.lands), r.amps, r.pitch_um), (count, amps, 55))
            for pin in r.lands:
                self.assertNotIn((pin, r.barrel_um), seen)
                seen.add((pin, r.barrel_um))
        self.assertEqual(len(seen), 54)

    def test_simultaneous_loads(self):
        def case(row):
            return (
                float(row["vtt_A"]),
                int(row.get("other_loads", 1)),
                row["termination_return"],
                row["source_return"],
            )

        rails = table("rail_offsets.csv")
        self.assertEqual(
            [(int(r["copper_C"]), case(r)) for r in rails],
            [(t, s) for t in (70, 85, 105) for s in carrier.CASES],
        )
        self.assertEqual(
            [case(r) for r in table("radio_offsets.csv")],
            [s for s in carrier.CASES if s[1]],
        )
        nominal = {case(r): r for r in rails if r["copper_C"] == "85"}
        for r in rails:
            t = int(r["copper_C"])
            s = case(r)
            self.assertAlmostEqual(float(r["dram_A"]), 2.983053 + abs(s[0]))
            for end in ("min", "max"):
                self.assertAlmostEqual(
                    float(r[f"load_{end}_mV"]) - float(r[f"trip_{end}_mV"]),
                    float(r["monitor_mV"]),
                    delta=2e-6,
                )
            for column, v in r.items():
                if column.endswith("_mV"):
                    factor = (1 + 0.00393 * (t - 20)) / (1 + 0.00393 * 65)
                    self.assertAlmostEqual(
                        float(v), float(nominal[s][column]) * factor, delta=2e-6
                    )


@unittest.skipUnless(
    os.getenv("DC_RESULTS"), "Set DC_RESULTS to the fresh extraction folder"
)
class Reproduction(unittest.TestCase):
    def setUp(self):
        self.folder = Path(os.environ["DC_RESULTS"])

    def test_bay_copper(self):
        values = json.loads((self.folder / "cells.json").read_text())
        self.assertEqual(set(values), {"BRANCH", "FEED", "RETURN", "GROUND", "LOAD"})
        for key, value in values.items():
            np.testing.assert_allclose(
                value, getattr(cell_drop, key), rtol=0, atol=0.001, err_msg=key
            )

    def test_core_copper(self):
        measured = core_drop.read(self.folder / "core_paths.csv")
        for previous, fresh in zip(core_drop.read(), measured, strict=True):
            for field in ("rail", "barrel_um", "lands", "amps", "pitch_um"):
                self.assertEqual(getattr(previous, field), getattr(fresh, field))
            for field in ("ground", "local", "resistance"):
                np.testing.assert_allclose(
                    getattr(previous, field),
                    getattr(fresh, field),
                    atol=0.001,
                    rtol=0,
                    err_msg=f"{fresh.rail} {field}",
                )

    def test_module_and_peripherals(self):
        names = ["radio_offsets.csv", "rail_offsets.csv"]
        for size in (18, 25):
            for prefix in ("vcc_dram", "gnd"):
                names.extend(
                    f"socket/{size}um/{prefix}_{suffix}.csv"
                    for suffix in ("mohm", "mv")
                )
        for name in names:
            previous, fresh = table(name), table(self.folder.resolve() / name)
            self.assertEqual(len(previous), len(fresh))
            self.assertEqual(list(previous[0]), list(fresh[0]))
            for before, after in zip(previous, fresh, strict=True):
                for k, v in before.items():
                    if k.endswith("_mV") or "." in k:
                        tolerance = 0.001 if name.endswith("_mohm.csv") else 0.005
                        self.assertAlmostEqual(
                            float(v),
                            float(after[k]),
                            delta=tolerance,
                            msg=f"{name} {k}",
                        )
                    else:
                        self.assertEqual(v, after[k], name)


if __name__ == "__main__":
    unittest.main()
