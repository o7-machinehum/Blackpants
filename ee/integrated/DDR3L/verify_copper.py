"""Independently measure the D3-01 memory routes in a KiCad 10 X2 Gerber job.

Read-only. Run with Python 3.10 or newer. This tool checks this project's
plotted paths and endpoint map. It is intentionally not a general RS-274X
interpreter or a timing, crosstalk, impedance or fabrication sign-off.
"""

import argparse
import csv
import json
import math
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
# Copper and dielectric thickness in micrometres, from the design stack.
# The Gerber job rounds these to 0.1 um. Use full precision for via spans.
LAYERS = ("F.Cu", *(f"In{i}.Cu" for i in range(1, 7)), "B.Cu")
THICKNESS = (
    40.64,
    73.66,
    15.24,
    101.60,
    15.24,
    177.80,
    30.48,
    665.28,
    30.48,
    177.80,
    15.24,
    101.60,
    15.24,
    73.66,
    40.64,
)
TRACE_LAYERS = {0: "front_mm", 2: "inner2_mm", 5: "inner5_mm", 7: "back_mm"}
PINS = re.compile(r"%TO\.P,([^,]+),([^,*]*)")
XY = re.compile(r"X(-?\d+)Y(-?\d+)D0([123])\*")
MILLION = 1_000_000
PAIR_NAMES = ("CK0", "CK1", "DQS0", "DQS1", "DQS2", "DQS3")
EXPECTED = (
    {f"A{i}" for i in range(16)}
    | {f"BA{i}" for i in range(3)}
    | {f"DQ{i}" for i in range(32)}
    | {f"DM{i}" for i in range(4)}
    | {n + p for n in PAIR_NAMES for p in "PN"}
    | set(
        "WE_N RAS_N CAS_N CS0_N CS1_N CKE0 CKE1 ODT0 ODT1 SPD_SCL SPD_SDA RESET_N".split()
    )
)


def require(condition, msg):
    if not condition:
        raise ValueError(msg)


def read_job(folder):
    jobs = list(folder.glob("*.gbrjob"))
    require(len(jobs) == 1, "Expected exactly one .gbrjob")
    job = json.loads(jobs[0].read_text())
    copper = {}
    for entry in job["FilesAttributes"]:
        function = entry["FileFunction"].split(",")
        if function[0] == "Copper":
            idx = int(function[1][1:]) - 1
            require(
                idx not in copper and entry["FilePolarity"] == "Positive",
                "Ambiguous copper layer",
            )
            path = folder / entry["Path"]
            require(
                path.resolve().parent == folder.resolve(),
                "Copper file outside job directory",
            )
            copper[idx] = path
    require(set(copper) == set(range(8)), "Expected all eight layers")
    z = {}
    actual = [
        s for s in job["MaterialStackup"] if s["Type"] in {"Copper", "Dielectric"}
    ]
    require(len(actual) == len(THICKNESS), "Stackup changed")
    height = 0.0
    for i, (row, t) in enumerate(zip(actual, THICKNESS)):
        require(
            abs(row["Thickness"] * 1000 - t) < 0.050001,
            f"Check stack thickness at {row['Name']}",
        )
        if i % 2 == 0:
            require(
                row["Type"] == "Copper" and row["Name"] == LAYERS[i // 2],
                "Copper order changed",
            )
            z[i // 2] = (height + t / 2) / 1000
        height += t
    return copper, z


def read_drills(folder, size=0.15):
    files = list(folder.glob("*-PTH.drl"))
    require(len(files) == 1, "Expected one metric PTH drill file")
    source = files[0].read_text()
    require(
        "\nMETRIC" in source and "FileFunction,Plated,1,8" in source,
        "Drill format changed",
    )
    tools = dict(
        re.findall(
            r"^; #@! TA.AperFunction,Plated,PTH,ViaDrill\n(T\d+)C([\d.]+)$",
            source,
            re.M,
        )
    )
    holes = set()
    tool = None
    for line in source.splitlines():
        if re.fullmatch(r"T\d+", line):
            tool = line
        elif m := re.fullmatch(r"X(-?[\d.]+)Y(-?[\d.]+)", line):
            if float(tools.get(tool, 0)) == size:
                holes.add((round(float(m[1]) * MILLION), round(float(m[2]) * MILLION)))
    return holes


def check_drill(pt, holes, size=0.15):
    # KiCad's NC drill file uses 1 um precision.
    rounded = tuple(round(x / 1000) * 1000 for x in pt)
    require(
        any(
            (rounded[0] + u, rounded[1] + v) in holes
            for u in (-1000, 0, 1000)
            for v in (-1000, 0, 1000)
            if abs(rounded[0] + u - pt[0]) <= 500 and abs(rounded[1] + v - pt[1]) <= 500
        ),
        f"Missing {size:g} mm via drill at {pt}",
    )


def signal(raw):
    if raw.startswith("/DDR3L SO-DIMM/") and "/DDR_" in raw:
        short = raw.rsplit("/DDR_", 1)[1]
        if short in EXPECTED | {"CKP", "CKN", "CKFP", "CKFN", "CKE"}:
            return short
    if raw in ("SPD_SCL", "SPD_SDA"):
        return raw
    return ""


class Artwork:
    def __init__(self):
        self.pads = {}
        self.width = {}


def memory_drill(net):
    return 0.15


def read_layer(layer, source, artwork=None, *, select=signal, drill_size=memory_drill):
    """Yield centerline strokes, aperture flashes and annotated pads."""
    require(
        f"%TF.FileFunction,Copper,L{layer + 1}," in source
        and "%TF.FilePolarity,Positive*%" in source,
        f"Wrong artwork for {LAYERS[layer]}",
    )
    require(
        "%FSLAX46Y46*%" in source and "%MOMM*%" in source and "%LPC" not in source,
        "Unsupported units, precision or polarity",
    )
    net, pin, point = "", None, None
    region = False
    tools = dict(re.findall(r"%ADD(\d+)C,([\d.]+)\*%", source))
    tool = None
    for line in source.split("G04 APERTURE END LIST*", 1)[1].splitlines():
        line = line.strip()
        if line.startswith("%TD*"):
            net, pin = "", None
        elif line.startswith("%TO.N,"):
            net = select(line[6:-2])
        elif m := PINS.match(line):
            pin = m.groups()
        elif line.startswith("%TO.C,"):
            pin = None
        elif line == "G36*":
            region = True
        elif line == "G37*":
            region = False
        elif m := re.fullmatch(r"D(\d+)\*", line):
            tool = m[1]
        elif m := XY.fullmatch(line):
            pos = (int(m[1]), int(m[2]), layer)
            if (
                artwork is not None
                and pin
                and pin[0] in {"U201", "J301"}
                and m[3] == "3"
            ):
                artwork.pads[pin] = pos
            if net:
                require(not region, f"Check zone on signal {net}")
                if m[3] == "1":
                    require(point and point != pos, f"Bad stroke on {net}")
                    require(
                        tool in tools and 0.0762 <= float(tools[tool]) <= 0.16,
                        f"Check width of {net}",
                    )
                    if artwork is not None:
                        artwork.width[frozenset(((*point, net), (*pos, net)))] = float(
                            tools[tool]
                        )
                    yield net, "trace", point, pos
                elif m[3] == "3":
                    if not pin:
                        require(
                            math.isclose(
                                float(tools.get(tool, 0)), drill_size(net) + 0.20
                            ),
                            f"Check via diameter on {net}",
                        )
                    yield net, "pad" if pin else "via", pos, pin
            point = pos
        elif (
            net
            and line
            and not re.fullmatch(r"(?:D\d+|G01|M02)\*", line)
            and not line.startswith("%")
        ):
            raise ValueError(f"Unsupported X2 command on {net}: {line}")


def add(graph, edges, a, b, kind, length):
    key = frozenset((a, b))
    require(
        a != b and key not in edges,
        f"Duplicate or zero-length connection {a} to {b}",
    )
    edges[key] = (kind, length)
    graph[a][b] = graph[b][a] = key


def plot_graph(folder, artwork=None, *, select=signal, drill_size=memory_drill):
    """Build the copper graph before adding any component connections."""
    copper, z = read_job(folder)
    drills = {}
    pins = {}
    vias = defaultdict(set)
    graph = defaultdict(dict)
    edges = {}

    for layer, path in copper.items():
        for net, kind, point, other in read_layer(
            layer, path.read_text(), artwork, select=select, drill_size=drill_size
        ):
            cur = (*point, net)
            if kind == "pad":
                require(other not in pins, f"Repeated terminal {other}")
                pins[other] = cur
            elif kind == "via":
                via = vias[(point[0], point[1], net)]
                require(layer not in via, f"Duplicate via land on {net} at {point}")
                via.add(layer)
            else:
                require(layer in TRACE_LAYERS, f"Trace on unexpected layer for {net}")
                add(
                    graph,
                    edges,
                    cur,
                    (*other, net),
                    TRACE_LAYERS[layer],
                    math.dist(point[:2], other[:2]) / MILLION,
                )
    for (x, y, net), layers in vias.items():
        require(layers == set(copper), f"Missing through-via land on {net} at {x},{y}")
        size = drill_size(net)
        if size not in drills:
            drills[size] = read_drills(folder, size)
        check_drill((x, y), drills[size], size)
        connected = [(x, y, i, net) for i in sorted(layers) if (x, y, i, net) in graph]
        require(
            len(connected) in (2, 3),
            f"Check via on {net} at {x},{y} with {len(connected)} active layers",
        )
        for a, b in zip(connected, connected[1:]):
            add(graph, edges, a, b, "via_mm", abs(z[a[2]] - z[b[2]]))
    return graph, pins, edges


def graph(folder, artwork=None):
    graph, pins, edges = plot_graph(folder, artwork)
    links = {
        "L306": ("CKP", "CKFP"),
        "L307": ("CKN", "CKFN"),
        "L302": ("CKFP", "CK0P"),
        "L303": ("CKFN", "CK0N"),
        "L304": ("CKFP", "CK1P"),
        "L305": ("CKFN", "CK1N"),
        "R307": ("CKE", "CKE0"),
        "R308": ("CKE", "CKE1"),
    }
    for ref, nets in links.items():
        require(all((ref, str(i)) in pins for i in (1, 2)), f"Missing link {ref}")
        a, b = pins[ref, "1"], pins[ref, "2"]
        require(a[2] == b[2] == 0, f"Check {ref} layer")
        require((a[3], b[3]) == nets, f"Check {ref} terminals")
        # The CKE pull-down leaves from R307.1.
        require(
            len(graph[a]) == (2 if ref == "R307" else 1) and len(graph[b]) == 1,
            f"Check traces at {ref}",
        )
        add(graph, edges, a, b, ref, math.dist(a[:2], b[:2]) / MILLION)
    # The CKE shunt uses the unused via barrel above In5.Cu. Keep the
    # short front connection out of the path to the socket.
    pad = pins.get(("C340", "1"))
    require(
        pad and pad[2:] == (0, "CKE") and len(graph[pad]) == 1, "Check C340.1 on CKE"
    )
    spur = walk(graph, pad, pins["U201", "AH27"])
    require(
        len(spur) >= 4
        and [edges[k][0] for _, _, k in spur[:3]] == ["front_mm", "via_mm", "via_mm"]
        and spur[1][1][2] == 5
        and spur[2][1][2] == 7
        and len(graph[spur[1][1]]) == 3
        and math.isclose(edges[spur[0][2]][1], 0.578528, abs_tol=1e-6),
        "Check C340 branch to the AH27 via",
    )
    if artwork is not None:
        require(artwork.width[spur[0][2]] == 0.1143, "Check C340 branch width")
    # Each clock shunt lands directly on the pair. There is no DC path through it.
    for ref, prefix in (("C339", "CK"), ("C338", "CKF")):
        for pin, polarity in (("1", "P"), ("2", "N")):
            net = prefix + polarity
            node = pins.get((ref, pin))
            require(
                node and node[2:] == (0, net) and len(graph.get(node, {})) == 2,
                f"Check {ref}.{pin} on {net}",
            )
    return graph, pins, edges


def walk(graph, start, end):
    seen = {start}
    stack = [(start, None, [])]
    solution = None
    while stack:
        a, last, path = stack.pop()
        if a == end:
            solution = path
        for b, key in graph[a].items():
            if b == last:
                continue
            require(b not in seen, f"Loop or parallel route on {a[-1]}")
            seen.add(b)
            stack.append((b, a, path + [(a, b, key)]))
    require(solution, f"No complete route from {start} to {end}")
    return solution


def measure(folder, reference, geometry=None):
    g, pins, edges = graph(folder) if geometry is None else geometry
    with reference.open(newline="") as f:
        rows = list(csv.DictReader(f))
    require(
        {r["net"] for r in rows} == EXPECTED and len(rows) == len(EXPECTED),
        "Incomplete route table",
    )
    used = set()
    values = {}
    for r in rows:
        name = r["net"]
        a = pins["U201", r["ball"]]
        b = pins["J301", r["contact"]]
        host_net = re.sub(r"^CK[01]([PN])$", r"CK\1", name)
        if name in ("CKE0", "CKE1"):
            host_net = "CKE"
        require(
            a[2] == 7 and b[2] == 7 and a[3] == host_net and b[3] == name,
            f"Check {name} endpoints",
        )
        stats = Counter()
        via_count = 0
        links = []
        last = None
        layers = []
        for start, end, key in walk(g, a, b):
            used.add(key)
            kind, length = edges[key]
            if kind == "via_mm":
                via_count += 1
            if kind.startswith(("R", "L")):
                links.append(kind)
                kind = "link_span_mm"
            if kind in TRACE_LAYERS.values():
                if not layers or layers[-1] != LAYERS[start[2]]:
                    layers.append(LAYERS[start[2]])
                dx, dy = end[0] - start[0], end[1] - start[1]
                require(
                    min(abs(dx), abs(dy), abs(abs(dx) - abs(dy))) <= 2,
                    f"Off-grid turn on {name}",
                )
                if last:
                    cos = (
                        (last[0] * dx + last[1] * dy)
                        / math.hypot(*last)
                        / math.hypot(dx, dy)
                    )
                    require(
                        cos >= math.sqrt(0.5) - 0.0001,
                        f"Sharp turn on {name} at {start[:2]}",
                    )
                last = (dx, dy)
            else:
                last = None
            stats[kind] += length
        require(
            via_count == int(r["via_count"])
            and links == r["links"].split()
            and layers == r["wire_layers"].split(),
            f"Layer sequence or links changed on {name}",
        )
        stats["copper_mm"] = sum(stats[k] for k in TRACE_LAYERS.values())
        stats["routed_mm_with_vertical_via_span"] = stats["copper_mm"] + stats["via_mm"]
        for key in [
            *TRACE_LAYERS.values(),
            "via_mm",
            "link_span_mm",
            "copper_mm",
            "routed_mm_with_vertical_via_span",
        ]:
            require(
                abs(stats[key] - float(r[key])) <= 0.000011,
                f"{name} {key} differs from reference ({stats[key]:.6f} vs {r[key]})",
            )
        values[name] = stats["routed_mm_with_vertical_via_span"]
    # The SPD pull-ups, CKE and reset resistors deliberately tap the nets.
    # Verify each spur independently. Keep the spur out of the through path.
    for name, term in [
        ("SPD_SCL", ("R319", "2")),
        ("SPD_SDA", ("R320", "2")),
        ("CKE0", ("R309", "1")),
        ("CKE0", ("C340", "1")),
        ("RESET_N", ("R302", "1")),
    ]:
        ball = next(r["ball"] for r in rows if r["net"] == name)
        used.update(key for _, _, key in walk(g, pins["U201", ball], pins[term]))
    other = set(edges) - used
    require(
        not other,
        f"{len(other)} unused segments or vias, first: {next(iter(other), None)}",
    )
    return values


def channel_paths(reference, geometry, artwork):
    """Convert plotted copper to the topology used by channel/network.py.

    Store each trunk once. A tee in two paths must be in the same physical
    place, including the layer. Adjacent equal-width strokes are a single
    line in the electrical model. Do not combine across the tee.
    """
    g, pins, edges = geometry
    grouped = defaultdict(list)
    with reference.open(newline="") as f:
        for row in csv.DictReader(f):
            if row["net"] not in {"RESET_N", "SPD_SCL", "SPD_SDA"}:
                grouped[row["ball"]].append(row)

    def sections(path):
        seq = []
        for a, b, k in path:
            kind, length = edges[k]
            if kind == "via_mm":
                seq.append(["via", round(length, 6), 0.35, 0.15])
            elif kind.startswith(("R", "L")):
                seq.append(["L" if kind.startswith("L") else "res", kind])
            else:
                key = ["trace", LAYERS[a[2]], artwork.width[k]]
                if seq and seq[-1][:3] == key:
                    seq[-1][3] += length
                else:
                    seq.append([*key, length])
        for section in seq:
            if section[0] == "trace":
                section[3] = round(section[3], 6)
        return seq

    model = {}
    for ball, rows in grouped.items():
        a = pins["U201", ball]
        source = a[3]
        paths = [walk(g, a, pins["J301", row["contact"]]) for row in rows]
        tee = next(
            (
                i
                for i, edges_at_i in enumerate(zip(*paths))
                if len(set(edges_at_i)) != 1
            ),
            len(paths[0]),
        )
        if len(rows) > 1:
            require(
                len(rows) == 2 and 0 < tee < min(map(len, paths)),
                f"Check tee on {ball}",
            )
        if source == "CKE":
            split = paths[0][tee - 1][1]
            require(split[2] == 5 and len(g[split]) == 3, "Check CKE split on In5.Cu")
            require(
                any(a == pins["R307", "1"] for path in paths for a, _, _ in path[tee:]),
                "Check R309 at CKE0 input",
            )
        if source in ("CKP", "CKN"):
            pin = "1" if source == "CKP" else "2"
            pad = pins["C338", pin]
            upstream = pins["C339", pin]
            common = paths[0][:tee]
            series = "L306" if pin == "1" else "L307"
            i = next((j for j, (a, _, _) in enumerate(common) if a == upstream), -1)
            require(
                i > 0
                and i + 2 < tee
                and common[i + 1][1] == pins[series, "1"]
                and edges[common[i + 2][2]][0] == series
                and edges[common[i - 1][2]][0] == "front_mm"
                and math.isclose(
                    edges[common[i - 1][2]][1], math.sqrt(2) * 0.12, abs_tol=1e-6
                ),
                f"Check C339 to {series} on {source}",
            )
            # The last F.Cu section in the common trunk is the short
            # transmission line from the capacitor pad to the fork.
            lead = paths[0][tee - 1]
            require(
                tee > 1
                and lead[0] == pad
                and edges[lead[2]][0] == "front_mm"
                and math.isclose(edges[lead[2]][1], 0.320, abs_tol=0.000001)
                and len(g[lead[1]]) == 3,
                f"Check C338 to tee on {source}",
            )
        s = rows[0]
        model[source] = {
            "ball": ball,
            "r": float(s["pkg_r_ohm"]),
            "l": float(s["pkg_l_nh"]),
            "c": float(s["pkg_c_pf"]),
            "trunk": sections(paths[0][:tee]),
            "out": {
                r["net"]: {"pin": int(r["contact"]), "branch": sections(path[tee:])}
                for r, path in zip(rows, paths)
            },
        }
    require(len(model) == 73, "Unexpected number of high speed memory pins")
    return model


def verify_model(reference, geometry, artwork):
    model = channel_paths(reference, geometry, artwork)
    expected = json.loads((HERE / "channel" / "routes.json").read_text())
    require(model.keys() == expected.keys(), "Check model pins")
    for key, actual in model.items():
        old = expected[key].copy()
        for name in ("r", "l", "c"):
            old[name] = round(old[name], 5)
        require(actual == old, f"Plotted {key} no longer matches channel/routes.json")


def bounds(values):
    """Board-only length comparisons per Allwinner A523 DRAM guide table 5.2."""
    addr = [f"A{i}" for i in range(16)]
    commands = ["RAS_N", "CAS_N", "WE_N", "BA0", "BA1", "BA2"]
    controls = ["CKE0", "CKE1", "ODT0", "ODT1", "CS0_N", "CS1_N"]

    def check(title, signals, refs, mil):
        err, k, r = max(
            (abs(values[a] - values[b]), a, b) for a in signals for b in refs
        )
        return title, k, r, err, mil * 0.0254

    for tag in PAIR_NAMES:
        yield check(tag, [tag + "P"], [tag + "N"], 5)
    for lane in range(4):
        data = [f"DQ{i}" for i in range(lane * 8, lane * 8 + 8)] + [f"DM{lane}"]
        yield check(f"Byte {lane}", data, [f"DQS{lane}{p}" for p in "PN"], 480)
    clocks = [s + p for s in PAIR_NAMES[:2] for p in "PN"]
    yield check("Address to CK", addr, clocks, 500)
    yield check("Control to CK", controls, clocks, 600)
    yield check(
        "Strobe to CK", [n + p for n in PAIR_NAMES[2:] for p in "PN"], clocks, 1200
    )
    yield check("Address spread", addr, addr, 500)
    yield check("Address to command", addr, commands, 600)
    for pair in ["CK{}P", "CK{}N", "CKE{}"]:
        yield check(
            "Tee " + pair.replace("{}", ""), [pair.format(0)], [pair.format(1)], 50
        )


def run():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("gerber_dir", type=Path)
    p.add_argument("--reference", type=Path, default=HERE / "routes.csv")
    args = p.parse_args()
    artwork = Artwork()
    geometry = graph(args.gerber_dir, artwork)
    values = measure(args.gerber_dir, args.reference, geometry)
    verify_model(args.reference, geometry, artwork)
    print(
        f"Checked {len(values)} carrier paths with via lengths. Excludes links, packages and the module."
    )
    for title, k, r, err, d in bounds(values):
        print(f"{title:19s}  {k:6s} vs {r:6s}   {err:9.5f} mm    target < {d:.3f} mm")
        require(err < d, f"Carrier length limit exceeded on {title}")


if __name__ == "__main__":
    try:
        run()
    except (ValueError, KeyError, IndexError, OSError) as e:
        sys.exit(f"Verification failed: {e}")
