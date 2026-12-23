"""Compare KiCad 10 schematic XML, IPC-2581 and outer-layer X2 pin attributes.

Only the exports are read. This checks pin assignment, not connectivity of
the copper between lands, physical package orientation or circuit function.
"""

import argparse
import csv
from collections import defaultdict
from pathlib import Path
from xml.etree import ElementTree as ET
from design_checks import check_design

ROOT = Path(__file__).resolve().parents[1]
ART = {"F": "gtl", "B": "gbl"}


def require(ok, message):
    if not ok:
        raise ValueError(message)


def refs(items):
    return ", ".join(str(x) for x in sorted(items)[:8])


def artwork(job):
    pads = defaultdict(set)
    for side, suffix in ART.items():
        path = job / f"blackpants-{side}_Cu.{suffix}"
        net, pin = "", None
        copper = False
        with path.open(encoding="utf-8") as src:
            for raw in src:
                line = raw.rstrip()
                if line.startswith("%TF.FileFunction,Copper,"):
                    copper = line.endswith(",Top*%" if side == "F" else ",Bot*%")
                elif line.startswith("%TD*"):
                    net, pin = "", None
                elif line.startswith("%TO.N,"):
                    net = line[6:-2]
                elif line.startswith("%TO.P,"):
                    pin = tuple(line[6:-2].split(",")[:2])
                    require(len(pin) == 2, f"Malformed X2 tag in {path.name}")
                elif line.startswith("%TO.C,"):
                    pin = None
                elif line.endswith("D03*") and pin:
                    pads[pin].add(net)
        require(copper, f"Unexpected copper type in {path.name}")
    return pads


def ipc(path):
    """Collect copper pad assignments directly from LayerFeature / Set."""
    pads = defaultdict(set)
    components = set()
    for event, elem in ET.iterparse(path, events=("end",)):
        tag = elem.tag.rsplit("}", 1)[-1]
        if tag == "Component":
            ref = elem.get("refDes")
            require(ref and ref not in components, f"Invalid IPC reference {ref}")
            components.add(ref)
        if tag != "LayerFeature":
            continue
        if elem.get("layerRef", "").endswith(".Cu"):
            for group in elem:
                net = group.get("net", "")
                for p in group.findall("./{*}Pad/{*}PinRef"):
                    pads[p.get("componentRef"), p.get("pin")].add(net)
        elem.clear()
    return components, pads


def check_pin_names(source, pins, expected):
    # Unnumbered fiducials, hold-downs and the two unconnected locator holes
    # use different names in these two exporters. They may never carry a net.
    mechanical = {(f"H{i}", "1") for i in (1, 2, 3, 4, 6, 7)}
    if source == "X2":
        extras = {(f"FID{i}", "") for i in range(1, 9)} | {("J301", "")}
        hole_tag = "N/C"
    elif source == "IPC-2581":
        extras = {(f"FID{i}", "PAD0") for i in range(1, 9)} | {
            ("J301", "PAD1"),
            ("J301", "PAD2"),
        }
        hole_tag = ""
    else:
        raise ValueError("Unknown pad export")
    for p in extras | mechanical:
        require(
            pins.get(p) == {hole_tag if p in mechanical else ""},
            f"{source} unexpected mechanical connection {p} {pins.get(p)}",
        )
    extra = pins.keys() - expected.keys() - extras - mechanical
    missing = expected.keys() - pins.keys()
    require(
        not extra and not missing,
        f"{source} extra {refs(extra)} or missing {refs(missing)}",
    )
    for pad, net in expected.items():
        actual = {n.replace("{slash}", "/") for n in pins[pad]}
        require(
            actual == {net}, f"{source} {pad[0]}.{pad[1]} expected {net}, got {actual}"
        )


class Circuit:
    def __init__(self, path):
        data = ET.parse(path)
        pages = data.findall("design/sheet")
        require(
            [p.get("number") for p in pages] == [str(i) for i in range(1, 29)],
            "Check hierarchy and page order",
        )
        for p in pages:
            require(
                p.findtext("title_block/rev") == "D3-02"
                and p.findtext("title_block/title", "").startswith("Blackpants / "),
                f"Check drawing revision for sheet {p.get('number')}",
            )
        self.parts = {}
        self.dnp = set()
        self.virtual = set()
        self.excluded = set()
        self.names = {}
        self.types = {}
        self.pins = {}
        self.nets = {}
        for part in data.findall("components/comp"):
            r = part.get("ref")
            require(r and r not in self.parts, f"Duplicate or missing {r}")
            codes = part.findall("fields/field[@name='LCSC']")
            require(len(codes) == 1, f"Missing or duplicate LCSC field at {r}")
            self.parts[r] = part
            for key, group in (
                ("dnp", self.dnp),
                ("exclude_from_board", self.virtual),
                ("exclude_from_bom", self.excluded),
            ):
                if part.find(f"property[@name='{key}']") is not None:
                    group.add(r)
        require(
            self.virtual == {f"SW{n}" for n in range(11, 20)},
            "Check extra keyboard symbols",
        )
        for net in data.findall("nets/net"):
            name = net.get("name")
            require(name and name not in self.nets, f"Duplicate or missing net {name}")
            self.nets[name] = set()
            for p in net.findall("node"):
                pin = (p.get("ref"), p.get("pin"))
                require(
                    pin[0] in self.parts and pin[1] and pin not in self.pins,
                    f"Check pin {pin}",
                )
                self.pins[pin] = name
                self.names[pin] = p.get("pinfunction", "")
                self.types[pin] = p.get("pintype", "")
                self.nets[name].add(pin)
        self.on_board = {k: v for k, v in self.pins.items() if k[0] not in self.virtual}

    def net(self, terminal):
        ref, pad = terminal.split(".")
        require((ref, pad) in self.pins, f"Missing {terminal}")
        return self.pins[ref, pad]

    def link(self, *terminals, only=False):
        net = self.net(terminals[0])
        for t in terminals[1:]:
            other = self.net(t)
            require(other == net, f"{t} on {other}, expected {net} with {terminals[0]}")
        if only:
            actual = {f"{r}.{p}" for r, p in self.nets[net]}
            require(
                actual == set(terminals),
                f"Unexpected pins on {net} {refs(actual - set(terminals))}",
            )
        return net

    def named(self, name, *terminals, only=False):
        net = self.link(*terminals, only=only)
        require(net == name, f"Expected {name} at {terminals[0]}, found {net}")

    def nc(self, *terminals):
        for t in terminals:
            net = self.link(t, only=True)
            require(
                net.startswith("unconnected-"), f"{t} should be explicitly marked NC"
            )

    def value(self, ref, expected):
        require(
            ref in self.parts and self.parts[ref].findtext("value") == expected,
            f"Expected {expected} at {ref}",
        )

    def check_bom(self, bom):
        bill = set()
        with bom.open(newline="", encoding="utf-8-sig") as f:
            for row in csv.DictReader(f):
                parts = row["References"].split()
                require(
                    len(parts) == int(row["Quantity"]), f"Quantity mismatch {parts[0]}"
                )
                for r in parts:
                    require(
                        r not in bill and r in self.parts, f"Check BOM reference {r}"
                    )
                    part = self.parts[r]
                    require(
                        bool(row["MPN"].strip())
                        and part.findtext("fields/field[@name='MPN']") == row["MPN"],
                        f"Check order code for {r}",
                    )
                    for name in ("Manufacturer", "LCSC", "Voltage", "Dielectric", "Tolerance"):
                        actual = part.findtext(f"fields/field[@name='{name}']") or ""
                        require(actual == row[name], f"Check {name} at {r}")
                    require(part.findtext("value") == row["Value"], f"Check value at {r}")
                    require(
                        part.findtext("footprint") == row["Footprint"],
                        f"Check package for {r}",
                    )
                    require(
                        row["Population"] == ("DNP" if r in self.dnp else "Fit"),
                        f"Check population of {r}",
                    )
                    bill.add(r)
        expected = self.parts.keys() - self.virtual - self.excluded
        require(bill == expected, f"Check BOM entries {refs(bill ^ expected)}")
        return len(bill - self.dnp), len(bill & self.dnp)


def verify(netlist, ipc_file, plots, bom):
    board = Circuit(netlist)
    check_design(board)
    installed, dnp = board.check_bom(bom)
    components, pads = ipc(ipc_file)
    expected = board.parts.keys() - board.virtual
    require(
        expected == components, f"Check PCB references {refs(expected ^ components)}"
    )
    check_pin_names("IPC-2581", pads, board.on_board)
    check_pin_names("X2", artwork(plots), board.on_board)
    print(
        f"{len(board.parts)} references, {len(expected)} on PCB, {installed} fitted and {dnp} DNP"
    )
    print(
        f"{len(board.nets)} nets, {len(board.pins)} logical pins, {len(board.on_board)} pin assignments agree across three exports"
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("netlist", type=Path, help="KiCad XML schematic netlist")
    p.add_argument("ipc", type=Path, help="Uncompressed IPC-2581 export")
    p.add_argument(
        "plots", type=Path, help="Directory containing the original KiCad X2 exports"
    )
    p.add_argument("--bom", type=Path, default=ROOT / "assembly/bom.csv")
    args = p.parse_args()
    try:
        verify(args.netlist, args.ipc, args.plots, args.bom)
    except (KeyError, OSError, ValueError, ET.ParseError) as exc:
        p.error(str(exc))
