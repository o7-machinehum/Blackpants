"""Prepare one D3-01 assembly from independent, unmodified KiCad exports."""

import argparse
import csv
import hashlib
import json
import math
import tempfile
from pathlib import Path
from xml.etree import ElementTree as ET

import processor
from stencil import PASTE, POST_REFLOW, STAKES, parse, prepare, read_drills, require

TAB_JOINTS = {**STAKES, "PWR_BUTTON1": 2}
HERE = Path(__file__).resolve().parent
LINKS = {"L304", "L305"}
DEFAULT_DNP = {"C701", "C702", "D701", "R206", "R207", "R504", "R5"}
BUILDS = {"2r": set(), "1r-bench": LINKS}
LAYER = {"top": "F.Cu", "bottom": "B.Cu"}
BODY_OFFSET = {
    "J4": (-5.425, 0),
    "J5": (5.425, 0),
    "J101": (1.14, 0),
    "PWR_BUTTON1": (-1.25, 0),
    "J301": (0, -4.60),
}
for led in range(15, 23):
    BODY_OFFSET[f"D{led}"] = (0, -0.085 if led <= 18 else 0.085)


def rows(path):
    with path.open(newline="", encoding="utf-8-sig") as stream:
        return list(csv.DictReader(stream))


def emit(path, items):
    with path.open("w", newline="", encoding="utf-8") as stream:
        out = csv.DictWriter(stream, fieldnames=list(items[0]), lineterminator="\n")
        out.writeheader()
        out.writerows(items)


def parts(bom):
    by_ref = {}
    for row in bom:
        keys = row["References"].split()
        require(
            row["MPN"].strip()
            and row["Manufacturer"].strip()
            and len(keys) == int(row["Quantity"]) > 0,
            f"Check BOM at {keys}",
        )
        require(row["Population"] in {"Fit", "DNP"}, f"Invalid population at {keys}")
        for k in keys:
            require(k not in by_ref, f"Duplicate BOM reference {k}")
            by_ref[k] = row
    require(
        {k for k, r in by_ref.items() if r["Population"] == "DNP"} == DEFAULT_DNP,
        "Review DNP list",
    )
    expected_clock = {
        **{ref: "LQG15HS6N8G02D" for ref in {"L302", "L303"}},
        **{ref: "LQG15HS7N5G02D" for ref in LINKS},
        "L306": "LQG15HS5N6B02D",
        "L307": "LQG15HS5N6B02D",
        "C338": "GRM0335C1H4R0BA01D",
        "C339": "GRM0335C1H2R7BA01D",
        "C340": "GRM0335C1H3R9BA01D",
    }
    for ref, part in expected_clock.items():
        require(
            by_ref.get(ref, {}).get("MPN") == part,
            f"Check clock part {ref}",
        )
    return by_ref


def variant_bom(bom, omitted):
    result = []
    for row in bom:
        keys = row["References"].split()
        for skip in (False, True):
            subset = [k for k in keys if (k in omitted) == skip]
            if subset:
                result.append(
                    dict(
                        row,
                        References=" ".join(subset),
                        Quantity=len(subset),
                        Population="DNP" if skip else "Fit",
                    )
                )
    return sorted(result, key=lambda r: r["Population"] == "DNP")


def check_positions(bill, positions, ipc):
    pos = {p["Ref"]: p for p in positions}
    require(
        len(positions) == len(pos) and pos.keys() == bill.keys(),
        "Position CSV needs every BOM reference exactly once, including DNP",
    )
    data = ET.parse(ipc)
    refs = set()
    for item in data.findall(".//{*}BomItem"):
        chars = {
            n.get("textualCharacteristicName"): n.get("textualCharacteristicValue")
            for n in item.findall(".//{*}Textual")
        }
        for node in item.findall("{*}RefDes"):
            k = node.get("name")
            if k not in bill:
                require(
                    "MPN" not in chars and node.get("populate") == "false",
                    f"Missing BOM entry {k}",
                )
                continue
            row = bill[k]
            p = pos[k]
            require(
                k not in refs
                and node.get("populate")
                == ("true" if row["Population"] == "Fit" else "false"),
                f"Population mismatch {k}",
            )
            refs.add(k)
            require(
                p["Package"]
                == row["Footprint"].split(":")[-1]
                == node.get("packageRef"),
                f"Package mismatch {k}",
            )
            require(
                p["Val"] == chars.get("Value")
                and all(
                    chars.get(field) == row[field] for field in ("MPN", "Manufacturer")
                ),
                f"Value or order code mismatch {k}",
            )
    require(refs == bill.keys(), "IPC BOM missing components")
    visited = set()
    marks = []
    for node in data.findall(".//{*}Component"):
        k = node.get("refDes")
        loc = node.find("{*}Location")
        point = (float(loc.get("x")), float(loc.get("y")))
        if k.startswith("FID"):
            marks.append(
                dict(
                    Ref=k,
                    Layer=node.get("layerRef"),
                    X_mm=point[0],
                    Y_mm=point[1],
                    Use="U201" if k in {"FID7", "FID8"} else "Global",
                )
            )
        if k not in pos:
            continue
        p = pos[k]
        require(
            k not in visited and node.get("layerRef") == LAYER[p["Side"]],
            f"Component layer mismatch {k}",
        )
        visited.add(k)
        require(
            math.dist(point, (float(p["PosX"]), float(p["PosY"]))) < 1e-5,
            f"Position mismatch {k}",
        )
        xf = node.find("{*}Xform")
        back = p["Side"] == "bottom"
        rot = float(p["Rot"])
        actual = float(xf.get("rotation", "0")) if xf is not None else 0
        mirror = xf is not None and xf.get("mirror") == "true"
        wanted = 180 - rot if back else rot
        require(
            mirror == back and abs(math.remainder(wanted - actual, 360)) < 0.00001,
            f"Rotation mismatch {k}",
        )
    require(visited == pos.keys(), "Missing components in IPC positions")
    require(
        len(marks) == 8
        and {m["Ref"] for m in marks} == {f"FID{i}" for i in range(1, 9)},
        "Review fiducials",
    )
    return sorted(marks, key=lambda row: row["Ref"])


def check_origins(source, side, positions):
    """Compare footprint origins to the full, unfiltered stencil bounds."""
    boxes = {}
    for obj in parse(source, side):
        boxes.setdefault(obj.ref, []).append(obj.polygon.bounds)
    for k, bb in boxes.items():
        pos = positions[k]
        points = zip(*bb)
        lowx, lowy, highx, highy = points
        centre = ((min(lowx) + max(highx)) / 2, (min(lowy) + max(highy)) / 2)
        offset = BODY_OFFSET.get(k, (0, 0))
        expected = (float(pos["PosX"]) + offset[0], float(pos["PosY"]) + offset[1])
        require(math.dist(centre, expected) < 0.001, f"Wrong paste origin at {k}")


def build(root, csv_path, ipc_path, build_name, output):
    require(
        not output.exists(), f"Choose a fresh output folder, {output} already exists"
    )
    bom = rows(HERE / "bom.csv")
    byref = parts(bom)
    positions = rows(csv_path)
    marks = check_positions(byref, positions, ipc_path)
    omitted = DEFAULT_DNP | BUILDS[build_name]
    placed = []
    secondary = []
    for p in positions:
        k = p["Ref"]
        if k in omitted:
            continue
        record = dict(p, MPN=byref[k]["MPN"])
        if k not in POST_REFLOW:
            placed.append(record)
        if k in POST_REFLOW or k in TAB_JOINTS:
            secondary.append(
                dict(
                    record,
                    Operation=f"Solder {TAB_JOINTS[k]} shield tabs"
                    if k in TAB_JOINTS
                    else "Fit after reflow",
                )
            )
    require(
        {r["Ref"] for r in secondary} == POST_REFLOW | TAB_JOINTS.keys(),
        "Secondary operations incomplete",
    )
    drills = read_drills(root)
    artwork = {}
    inputs = [
        csv_path,
        ipc_path,
        HERE / "bom.csv",
        root / "blackpants-PTH.drl",
        root / "blackpants-NPTH.drl",
    ]
    report = {
        "build": build_name,
        "status": "Engineering evaluation. Hardware qualification pending.",
        "dnp": sorted(omitted),
        "smt": len(placed),
        "after_reflow": sorted(POST_REFLOW),
        "shield_tabs": TAB_JOINTS,
    }
    for side, (name, _) in PASTE.items():
        path = root / ("blackpants-" + name)
        inputs.append(path)
        source = path.read_text()
        refs = {r["Ref"]: r for r in positions if r["Side"] == side}
        check_origins(source, side, refs)
        artwork[name], report[side] = prepare(source, side, set(refs), omitted, drills)
        require(
            report[side]["placements"] == sum(p["Side"] == side for p in placed),
            f"Placement total mismatch on {side}",
        )
    copper = root / "blackpants-B_Cu.gbl"
    mask = root / "blackpants-B_Mask.gbs"
    inputs.extend([processor.PINOUT, copper, mask])
    report["U201"] = processor.check(
        copper.read_text(), mask.read_text(), artwork[PASTE["bottom"][0]], drills
    )
    report["input_sha256"] = {
        p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in inputs
    }
    output.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=output.parent) as tmp:
        dest = Path(tmp) / build_name
        dest.mkdir()
        emit(dest / "bom.csv", variant_bom(bom, omitted))
        emit(dest / "place.csv", placed)
        emit(dest / "secondary.csv", secondary)
        emit(dest / "fiducials.csv", marks)
        for name, contents in artwork.items():
            (dest / f"blackpants-{build_name}-{name}").write_text(contents)
        report["output_sha256"] = {
            p.name: hashlib.sha256(p.read_bytes()).hexdigest()
            for p in sorted(dest.iterdir())
        }
        (dest / "checks.json").write_text(json.dumps(report, indent=2) + "\n")
        dest.rename(output)
    return report


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("plots", type=Path)
    ap.add_argument("positions", type=Path)
    ap.add_argument("ipc", type=Path)
    ap.add_argument("output", type=Path)
    ap.add_argument("--build", choices=BUILDS, default="2r")
    a = ap.parse_args()
    rpt = build(a.plots, a.positions, a.ipc, a.build, a.output)
    for s in PASTE:
        print(s, rpt[s])
    print(f"Saved {a.build} engineering set for {rpt['smt']} placements in {a.output}")
