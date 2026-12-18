"""Create a local interactive memory route view from the checked X2 files."""

import argparse
import csv
import json
import re
from pathlib import Path

import verify_copper as copper


def group(name):
    if name.startswith(("CK0", "CK1")):
        return "Clock"
    if name.startswith(("DQS", "DM")):
        return f"Byte {int(re.search('[0-9]', name)[0])}"
    if name.startswith("DQ"):
        return f"Byte {int(name[2:]) // 8}"
    if name.startswith(("BA", "A")):
        return "Address"
    if name.startswith("SPD"):
        return "SPD"
    return "Control"


def companion(name):
    if name[:-1] in copper.PAIR_NAMES:
        return name[:-1] + ("N" if name[-1] == "P" else "P")
    if name.startswith(("DQ", "DM")):
        return f"DQS{group(name)[-1]}P"
    if name.startswith("CKE"):
        return "CKE1" if name == "CKE0" else "CKE0"
    if name.startswith(("SPD_", "RESET")):
        return None
    return "CK0P"


def point(row):
    return [row[0] / copper.MILLION, -row[1] / copper.MILLION]


def build(folder):
    reference = copper.HERE / "routes.csv"
    art = copper.Artwork()
    geometry = copper.graph(folder, art)
    values = copper.measure(folder, reference, geometry)
    copper.verify_model(reference, geometry, art)
    checks = list(copper.bounds(values))
    for label, left, right, delta, target in checks:
        copper.require(delta < target, f"Check {label} between {left} and {right}")
    graph, pins, edges = geometry
    with reference.open(newline="") as f:
        source = {r["net"]: r for r in csv.DictReader(f)}
    paths = {}
    for key, r in source.items():
        start, stop = pins["U201", r["ball"]], pins["J301", r["contact"]]
        chain = copper.walk(graph, start, stop)
        segments = []
        for a, b, edge in chain:
            kind, length = edges[edge]
            side = (
                a[2]
                if kind in copper.TRACE_LAYERS.values()
                else -1
                if kind == "via_mm"
                else -2
            )
            segments.append(
                [side, *point(a), *point(b), art.width.get(edge, 0), round(length, 7)]
            )
        paths[key] = {
            "ball": r["ball"],
            "pin": r["contact"],
            "segments": segments,
            "wire": float(r["copper_mm"]),
            "vertical": float(r["via_mm"]),
            "length": round(values[key], 6),
            "links": r["links"],
            "viaCount": int(r["via_count"]),
            "group": group(key),
            "compare": companion(key),
        }
    pads = {
        ref: {pin: point(pos) for (r, pin), pos in art.pads.items() if r == ref and pin}
        for ref in ("U201", "J301")
    }
    for ref, n in (("U201", 522), ("J301", 204)):
        copper.require(
            len(pads[ref]) == n, f"{ref} has {len(pads[ref])} of {n} terminals"
        )
    return {"paths": paths, "pads": pads, "checks": checks}


def render(folder):
    template = (copper.HERE / "route_view.html.in").read_text()
    data = json.dumps(build(folder), separators=(",", ":"), allow_nan=False)
    return template.replace("@@GERBER@@", data.replace("<", r"\u003c"))


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("gerber_dir", type=Path)
    p.add_argument("output_html", type=Path)
    a = p.parse_args()
    copper.require(a.output_html.suffix == ".html", "Set an .html output path")
    a.output_html.write_text(render(a.gerber_dir), encoding="utf-8")
