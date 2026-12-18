"""Identify adjacent straight sections from the D3-01 X2 copper plots.

Drive each net from the A523 for extraction. Reverse the electrical
cascade for reads. This study takes only the longest uniform segment
of each preselected net and its neighbours, in their shared layer.
"""

from dataclasses import dataclass
from math import dist
from collections import defaultdict
import csv
import sys
from pathlib import Path
import network as net

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import verify_copper as vc  # noqa: E402


@dataclass(frozen=True)
class Run:
    sig: str
    start: tuple
    end: tuple
    width: float
    length: float
    offset: float
    layer: int

    @property
    def unit(self):
        return tuple((y - x) / self.length for x, y in zip(self.start, self.end))


def routes(folder, table):
    art = vc.Artwork()
    geometry = vc.graph(folder, art)
    vc.verify_model(table, geometry, art)
    g, p, e = geometry
    with table.open(newline="") as f:
        rows = list(csv.DictReader(f))
    seen = set()
    for row in rows:
        a = p["U201", row["ball"]]
        d = 0.0
        sig = a[3]
        for s, t, edge in vc.walk(g, a, p["J301", row["contact"]]):
            kind, mm = e[edge]
            if edge in art.width and edge not in seen:
                yield Run(
                    sig,
                    tuple(v * 1.0e-6 for v in s[:2]),
                    tuple(v * 1.0e-6 for v in t[:2]),
                    art.width[edge],
                    mm,
                    d,
                    s[2],
                )
                seen.add(edge)
            d += mm


@dataclass(frozen=True)
class Section:
    a: Run
    b: Run
    pa: float
    pb: float
    mm: float
    gap: float
    direction: int


def geo(a, b, limit):
    u, v = a.unit
    b1, b2 = b.unit
    d = u * b1 + v * b2
    if abs(d) < 0.99999999:
        return
    x0, y0 = a.start
    x1, y1 = b.start
    gap = abs((x1 - x0) * v - (y1 - y0) * u) - (a.width + b.width) / 2
    if gap > limit:
        return
    start = u * (x1 - x0) + v * (y1 - y0)
    end = start + d * b.length
    first = max(0, min(start, end))
    last = min(a.length, max(start, end))
    if last - first <= 0.000005:
        return
    return Section(a, b, first, (first - start) * d, last - first, gap, round(d))


@dataclass(frozen=True)
class Span:
    lengths: tuple
    ports: tuple = ()
    gaps: tuple = ()


@dataclass(frozen=True)
class Bundle:
    nets: tuple
    index: tuple
    layer: str
    width: float
    spans: tuple

    def parallel(self):
        t = defaultdict(float)
        for s in self.spans:
            if not s.gaps:
                continue
            for i, g in enumerate(s.gaps):
                a, b = s.ports[i : i + 2]
                t[self.nets[a], self.nets[b], g] += s.lengths[a]
        return t


def bundle(lines, nets, cap=0.6):
    """Find shared straight runs using the first signal as the longitudinal axis."""
    # Pick the longest uniform section. Keep bends as uncoupled microstrip/
    # stripline. Every conductor retains its own total propagation length.
    paths = [net.paths()[k]["trunk"] for k in nets]
    index = tuple(
        max([j for j, seg in enumerate(t) if seg[0] == "trace"], key=lambda j: t[j][-1])
        for t in paths
    )
    trunk = [t[i] for t, i in zip(paths, index)]
    _, layer, width, _ = trunk[0]
    if not all(t[:3] == trunk[0][:3] for t in trunk):
        raise ValueError("Layer or width mismatch")
    start = [
        sum(e[1] if e[0] == "via" else e[-1] for e in t[:i])
        for t, i in zip(paths, index)
    ]
    end = [v + e[-1] for v, e in zip(start, trunk)]
    sections = [
        [
            a
            for a in lines
            if a.sig == net
            and vc.LAYERS[a.layer] == layer
            and a.width == width
            and a.offset > u - 0.00001
            and a.offset + a.length < v + 0.00001
        ]
        for net, u, v in zip(nets, start, end)
    ]
    for r, t, u, v in zip(sections, trunk, start, end):
        r.sort(key=lambda item: item.offset)
        if not r or abs(sum(q.length for q in r) - t[-1]) > 1.0e-5:
            raise ValueError("Trace length mismatch")
        if abs(r[0].offset - u) > 1e-5 or abs(r[-1].offset + r[-1].length - v) > 1e-5:
            raise ValueError("Wrong limits for parallel run")
        for a, b in zip(r, r[1:]):
            if (
                dist(a.end, b.start) > 1e-5
                or abs(a.offset + a.length - b.offset) > 1e-5
            ):
                raise ValueError("Discontinuous path through parallel run")
    cursor = start.copy()
    dims = []

    def track(a, b):
        lengths = tuple(max(0.0, y - x) for x, y in zip(a, b))
        if not all(y - x >= -0.00002 for x, y in zip(a, b)):
            raise ValueError("Nonmonotonic offset")
        if max(lengths) > 0.0000001:
            dims.append(Span(lengths))

    for a in sections[0]:
        sels = []
        for i, side in enumerate(sections[1:], 1):
            for b in side:
                ov = geo(a, b, cap)
                if not ov or ov.mm < 0.25 or ov.direction < 0:
                    continue
                vx, vy = a.unit
                cross = vx * (b.start[1] - a.start[1]) - vy * (b.start[0] - a.start[0])
                sels.append((ov.pa, ov.pa + ov.mm, i, b.offset + ov.pb - ov.pa, cross))
        bounds = sorted(set(v for s in sels for v in s[:2]))
        for lo, hi in zip(bounds, bounds[1:]):
            data = [(i, p, d) for x, y, i, p, d in sels if x <= lo and y >= hi]
            if not data:
                continue
            select = [(0, a.offset, 0), *data]
            select.sort(key=lambda x: x[2])
            ports = tuple(i for i, _, _ in select)
            if len(set(ports)) != len(ports):
                raise ValueError("Check meander overlap")
            gaps = tuple(
                round(b[2] - a[2] - width, 6) for a, b in zip(select, select[1:])
            )
            lo = max(lo, max(cursor[i] - p for i, p, d in select))
            if hi - lo < 0.00001:
                continue
            to = cursor.copy()
            for i, p, d in select:
                to[i] = lo + p
            track(cursor, to)
            dims.append(
                Span(
                    tuple(hi - lo if i in ports else 0.0 for i in range(len(nets))),
                    ports,
                    gaps,
                )
            )
            for i, p, d in select:
                cursor[i] = hi + p
    track(cursor, end)
    return Bundle(tuple(nets), index, layer, width, tuple(dims))


GROUPS = (
    ("CKE", "A13", "A4"),
    ("DQ11", "DQ3", "DQ10"),
    ("DQ10", "DQ8", "DQ11"),
    ("DQ9", "DQ2", "DQ6"),
    ("DQ13", "DQ12", "DM1"),
    ("DQ6", "DQ4", "DQ9"),
    ("DQ26", "DQ29", "DQ31"),
)
