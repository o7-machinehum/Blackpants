"""D3-02 static rail loss at the panel and reset monitors from unedited X2 plots.

This is a sensitivity study. Load allocations deliberately differ from
the individual core and memory tests. No assembly is powered by this tool.
"""

import argparse
import csv
import sys
from collections import defaultdict
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "layout"))
from dc_sheet import Artwork, require

CC = {
    "U917.14": "U917.7",
    "U918.6": "U918.2",
    "U919.3": "U919.12",
    "U920.5": "U920.2",
    "U102.5": "U102.3",
}
SUPPLIES = {
    "VCC_LCD": ("U501.27", {"J801.23": 0.100}),
    "VDDI_LCD": ("U501.24", {"J801.22": 0.020, "U802.5": 0.001}),
    "VCC_3V3": (
        "U501.26",
        {
            "U201": 0.080,
            "J105.4": 0.150,
            "J301.199": 0.010,
            "R334.1": 0.000110,
            **dict.fromkeys(CC, 0.005),
        },
    ),
    "VCC_PL": (
        "U501.16",
        {"U201": 0.100, "R501.1": 0.0015, "R502.1": 0.0015, "R925.1": 0.000127},
    ),
    "VCC_PM_1V8": (
        "U501.19",
        {"U201": 0.040, "U304.4": 0.005, "U922.1": 0.005, "U923.5": 0.0001},
    ),
    "VCC_AVCC": ("U501.17", {"U201": 0.050}),
    "VDD_CPUS": ("U501.28", {"U201": 0.030}),
    "VCC_1V8": ("U501.23", {"U201": 0.050}),
}


def share(load, terminals, current):
    """Split a fixed allocation equally at the chosen land contacts."""
    require(len(terminals) > 0, "Missing current contacts")
    for pin in terminals:
        load[pin] += current / len(terminals)


def pins(art, net, ref):
    return sorted(k for k in art.pads[net] if k.startswith(ref + "."))


def positive(art, pitch):
    """Return loss from the LDO outputs to each land in mV."""
    loss = {}
    for net, (source, loads) in SUPPLIES.items():
        case = defaultdict(float)
        for ref, amps in loads.items():
            ports = [ref] if "." in ref else pins(art, net, ref)
            share(case, ports, -amps)
        case[source] = -sum(case.values())
        circuit = art.build(net, case, pitch)
        drop = circuit.solve(source, [case])
        loss.update({k: float(-v[0]) for k, v in drop.items()})
        processor = pins(art, net, "U201")
        if processor:
            loss[net] = max(loss[pin] for pin in processor)
        print(
            net,
            circuit.count,
            f"{max(-v[0] for v in drop.values()):.5f} mV",
            flush=True,
        )
    return loss


def scenarios():
    """Cover both termination directions, two background loads and three sources."""
    for vtt in (0, 0.6, -0.6):
        for busy in (0, 1):
            for end in {0: ["-"], 0.6: ["U201", "J301"], -0.6: ["U303"]}[vtt]:
                for source in ("BT1.2", "BT2.2", "U501.53"):
                    yield vtt, busy, end, source


def terminals(art, netlist):
    from xml.etree import ElementTree as ET

    shorted = ET.parse(netlist).findall('./nets/net[@name="GND"]/node[@ref="U201"]')
    cpu = [
        "U201." + p.get("pin")
        for p in shorted
        if p.get("pinfunction", "").startswith("GND_")
    ]
    socket = [p for p in pins(art, "GND", "J301") if p not in ("J301.197", "J301.201")]
    screen = [p for p in pins(art, "GND", "J801") if p != "J801.MP"]
    module = pins(art, "GND", "U701")
    mcu = pins(art, "GND", "U1")
    require(
        tuple(map(len, (cpu, socket, screen, module))) == (124, 52, 12, 6)
        and set(mcu) == {"U1.8", "U1.23", "U1.35", "U1.47"},
        "Ground pin set changed",
    )
    return cpu, socket, screen, module, mcu


def converter(load, ground, output_a, output_v):
    """Current into GND equals input current less output current, steady state."""
    load[ground] += output_a * (output_v / (3.8 * 0.90) - 1)


def returns(groups, scenario):
    cpu, socket, screen, module, mcu = groups
    vtt, busy, end, source = scenario
    g = defaultdict(float)
    # DDR3L, two references, inactive bytes and feedback/sense networks.
    share(g, socket, 2.40 + 4 * 0.0053 + (vtt if end == "J301" else 0))
    share(g, cpu, 0.50 + (vtt if end == "U201" else 0))
    g["U303.4"] += max(0, -vtt)
    for pad in ("R318.2", "R322.2"):
        g[pad] += 0.007
    for pad in ("R324.1", "R326.1", "R328.1", "R330.1"):
        g[pad] += 0.01185
    g["R316.2"] += 0.000023
    g["R344.2"] += 0.000365
    g["R928.2"] += 0.000065
    converter(g, "U302.2", sum(g.values()), 1.391)

    # LDO loads. The reset buffer is now on VDDI_LCD.
    share(g, screen, 0.100 + 0.020)
    g["U802.3"] += 0.001
    share(g, cpu, 0.080 + 0.100 + 0.003 + 0.040 + 0.050 + 0.030 + 0.050)
    share(g, socket, 0.010)
    g["J105.6"] += 0.150
    g["R335.2"] += 0.000110
    g["R926.2"] += 0.000127
    g["U304.2"] += 0.005
    g["U922.5"] += 0.005
    g["U923.3"] += 0.0001
    for pad in CC.values():
        g[pad] += 0.005

    # Display and keyboard LEDs. Return the string current at the
    # sense resistor and the remaining input current at the switch IC.
    g["R802.2"] += 0.040
    g["U801.2"] += 0.100
    g["R23.2"] += 0.021
    g["U15.2"] += 0.054
    if busy:
        share(g, cpu, 1.0 + 1.0 + 0.8 + 0.4)
        converter(g, "U501.53", 1.0 + 0.8, 0.9)
        converter(g, "U502.21", 1.0 + 0.4, 0.9)
        share(g, module, 0.8)
        share(g, mcu, 0.05)
        g["U3.37"] += 0.16
        share(g, cpu, 0.10 + 0.01)
        g["R921.2"] += 0.000025
        converter(g, "U7.2", 1.120025, 3.3)
        g["J4.4"] += 0.25
        g["J5.4"] += 0.25
    converter(g, "U901.11", 0.215 + busy * 0.50, 5.0)
    g[source] -= sum(g.values())
    return g


def ground(art, groups, pitch):
    cases = [returns(groups, s) for s in scenarios()]
    ports = sorted({"U501.8"}.union(*cases))
    circuit = art.build("GND", ports, pitch)
    print(
        f"GND   {len(ports)} contacts, {circuit.count} nodes, {circuit.triangles} triangles",
        flush=True,
    )
    return circuit.solve("U501.8", cases)


def measures(drop, g, groups):
    """All positive losses include the local reference shift at the receiving device."""
    cpu, _, screen, _, _ = groups
    ground_cpu = np.maximum.reduce([g[p] for p in cpu])
    ground_panel = np.maximum.reduce([g[p] for p in screen])
    io = drop["VCC_3V3"] + ground_cpu
    pl = drop["VCC_PL"] + ground_cpu

    # Solve the divider relative to local comparator ground.
    def trip(top, sense, bottom, ratio):
        return drop[top] + g[sense] + ratio * (g[sense] - g[bottom])

    read = trip("R334.1", "U304.2", "R335.2", 19.6 / 11.8)
    check = trip("R925.1", "U922.5", "R926.2", 16.5 / 10)
    ldo = {
        "cldo3_load_mV": io,
        "cldo3_sense_mV": read,
        "cldo3_diff_mV": io - read,
        "aldo3_load_mV": pl,
        "aldo3_sense_mV": check,
        "aldo3_diff_mV": pl - check,
        "bldo2_U304_mV": drop["U304.4"] + g["U304.2"],
        "bldo2_U922_mV": drop["U922.1"] + g["U922.5"],
        "bldo2_U923_mV": drop["U923.5"] + g["U923.3"],
        "detector_gate_gnd_mV": g["U922.5"] - g["U923.3"],
        "gate_reset_gnd_mV": g["U923.3"] - g["U304.2"],
        "converter_reset_gnd_mV": g["U302.2"] - g["U304.2"],
        "sd_mV": drop["J105.4"] + g["J105.6"],
        "panel_mV": drop["J801.23"] + ground_panel,
        "logic_mV": drop["J801.22"] + ground_panel,
        "buffer_mV": drop["U802.5"] + g["U802.3"],
        "avcc_mV": drop["VCC_AVCC"] + ground_cpu,
        "cpus_mV": drop["VDD_CPUS"] + ground_cpu,
        "cldo1_mV": drop["VCC_1V8"] + ground_cpu,
    }
    cc = {pin + "_mV": drop[pin] + g[ret] for pin, ret in CC.items()}
    return ldo, cc


def report(folder, name, results):
    with (folder / name).open("w", newline="") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(
            ("vtt_A", "other_loads", "termination_return", "source_return", *results)
        )
        for i, row in enumerate(scenarios()):
            w.writerow((*row, *(f"{a[i]:.6f}" for a in results.values())))
    for key, v in results.items():
        print(f"{key:<18} {v.min():9.5f} to {v.max():9.5f}")


def sweep(plots, netlist, power_pitch=0.036, ground_pitch=0.36):
    """Solve the same simultaneous loads on eight supplies and shared ground."""
    art = Artwork.load(plots, {"GND", *SUPPLIES})
    groups = terminals(art, netlist)
    v = positive(art, power_pitch)
    g = ground(art, groups, ground_pitch)
    return measures(v, g, groups)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("plots", type=Path)
    parser.add_argument("netlist", type=Path)
    parser.add_argument("out", type=Path)
    parser.add_argument("--power-pitch", type=float, default=0.036)
    parser.add_argument("--ground-pitch", type=float, default=0.36)
    args = parser.parse_args()
    ldo, cc = sweep(args.plots, args.netlist, args.power_pitch, args.ground_pitch)
    args.out.mkdir(parents=True, exist_ok=True)
    report(args.out, "ldo_offsets.csv", ldo)
    report(args.out, "cc_rail.csv", cc)


if __name__ == "__main__":
    main()
