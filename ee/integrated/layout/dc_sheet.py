"""DC sheet resistance from positive KiCad X2 copper and plated drill files.

Lengths are mm except the copper and plating thicknesses in micrometres.
A linear triangular element represents in-plane conduction. All points
on one electrode are equipotential. Via resistors connect barrel rims at
the copper midplanes. This is a uniform-temperature DC model only.
"""

from collections import defaultdict
from dataclasses import dataclass
from itertools import pairwise
from math import sqrt
from pathlib import Path

import numpy as np
import shapely as sh
from ground_access import copper, features, read_drills
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components
from scipy.sparse.linalg import splu
from scipy.spatial import Delaunay, cKDTree
from shapely.affinity import scale

require = copper.require


def resistivity(temp):
    """mΩ µm. Use annealed copper with a linear temperature correction."""
    require(-20 <= temp <= 125, "Copper temperature outside model range")
    return 17.24 * (1 + 0.00393 * (temp - 20))


def profile(polygon, electrodes, spacing):
    """PSLG rings. Electrode numbers are appended in terminal order."""
    raw = list(sh.get_rings(polygon))
    rings = raw + [e.exterior for e in electrodes]
    boundary, groups = sh.get_coordinates(
        sh.segmentize(rings, spacing), return_index=True
    )
    keep = np.flatnonzero(groups[:-1] == groups[1:])
    points = boundary[keep]
    edges = np.column_stack((np.arange(len(keep)), np.arange(1, len(keep) + 1)))
    runs = np.r_[0, np.flatnonzero(np.diff(keep) > 1) + 1, len(keep)]
    edges[runs[1:] - 1, 1] = runs[:-1]
    tags = np.maximum(-1, groups[keep] - len(raw))
    return points, edges, tags


def grid(polygon, limits, spacing):
    """Triangular interior grid. Avoid slivers along the perimeter."""
    x0, y0, x1, y1 = polygon.bounds
    x = np.arange(x0 + spacing / 4, x1, spacing)
    y = np.arange(y0 + spacing / 2, y1, spacing * sqrt(0.75))
    if not len(y) or not len(x):
        return np.empty((0, 2))
    xx, yy = np.meshgrid(x, y)
    xx[1::2] += spacing / 2
    inside = sh.contains_xy(polygon, xx, yy)
    candidates = np.column_stack((xx[inside], yy[inside]))
    dist, _ = cKDTree(limits).query(candidates)
    return candidates[dist > 0.51 * spacing]


def triangulate(polygon, electrodes, spacing):
    """Split missing constraint edges until every ring is in the triangulation."""
    xy, edge, tag = profile(polygon, electrodes, spacing)
    region = sh.Polygon(
        polygon.exterior, [*polygon.interiors, *(e.exterior for e in electrodes)]
    )
    require(region.is_valid, f"Invalid contact perimeter at {polygon.bounds}")
    sh.prepare(region)
    inner = grid(region, xy, spacing)
    xy = np.vstack((xy, inner))
    tag = np.r_[tag, np.full(len(inner), -1)]
    for _ in range(20):
        d = Delaunay(xy - xy.mean(axis=0))
        require(len(d.coplanar) == 0, "Duplicate or unused boundary points")
        # Encode both directions of each edge and compare the required segments.
        start, to = d.vertex_neighbor_vertices
        count = len(xy)
        encoded = np.repeat(np.arange(count), np.diff(start)) * count + to
        good = np.isin(edge[:, 0] * count + edge[:, 1], encoded)
        missing = edge[~good]
        if not len(missing):
            break
        xy = np.vstack((xy, xy[missing].mean(axis=1)))
        tag = np.r_[tag, tag[missing[:, 0]]]
        mid = count + np.arange(len(missing))
        edge = np.vstack(
            (edge[good], np.c_[missing[:, 0], mid], np.c_[mid, missing[:, 1]])
        )
    else:
        raise ValueError("Conforming triangulation did not recover all boundary edges")
    centre = xy[d.simplices].mean(axis=1)
    tri = d.simplices[sh.contains_xy(region, *centre.T)]
    u, v, w = xy[tri].transpose(1, 0, 2)
    twice = (v[:, 0] - u[:, 0]) * (w[:, 1] - u[:, 1]) - (w[:, 0] - u[:, 0]) * (
        v[:, 1] - u[:, 1]
    )
    # Discard zero-area facets on nearly collinear convex hull edges.
    require(np.all(twice >= -1e-10), "Inverted triangle")
    valid = twice > 1e-10
    twice, tri = twice[valid], tri[valid]
    require(
        abs(twice.sum() / 2 - region.area) < 1e-8 * max(1, region.area),
        f"Meshed area mismatch on {polygon.bounds}, {twice.sum() / 2} vs {region.area}",
    )
    return xy, tri, tag, twice


def conductance(xy, tri, twice, sheet):
    """Galerkin stiffness. Return off-diagonal conductances for undirected edges."""
    # Dot product of the two sides at the opposite vertex gives half the
    # cotangent weight after division by four times the triangle's area.
    a, b, c = xy[tri].transpose(1, 0, 2)
    value = np.column_stack(
        [
            np.einsum("ij,ij->i", x - z, y - z)
            for x, y, z in ((a, b, c), (b, c, a), (c, a, b))
        ]
    )
    return value * (sheet / (2 * twice[:, None]))


class Network:
    """Stiffness assembly, with each terminal assigned a single unknown."""

    def __init__(self):
        self.nodes = {}
        self.count = 0
        self.blocks = []
        self.triangles = 0

    def number(self, name):
        if name not in self.nodes:
            self.nodes[name] = self.count
            self.count += 1
        return self.nodes[name]

    def area(self, shape, contacts, pitch, conductance_per_square):
        if len(contacts) < 2:
            return
        labels, outlines = zip(*contacts)
        xy, tri, tag, twice = triangulate(shape, outlines, pitch)
        self.triangles += len(tri)
        weights = conductance(xy, tri, twice, conductance_per_square)
        ids = np.empty(len(tag), dtype=np.int32)
        electrode = np.asarray([self.number(name) for name in labels])
        ids[tag >= 0] = electrode[tag[tag >= 0]]
        ids[tag < 0] = self.count + np.arange(np.sum(tag < 0))
        self.count += int(np.sum(tag < 0))
        src = ids[tri]
        dst = np.roll(src, -1, axis=1)
        keep = src != dst
        self.blocks.append((src[keep], dst[keep], weights[keep]))

    def barrels(self, edges):
        if edges:
            a, b, g = zip(*edges)
            self.blocks.append(
                (
                    np.array([self.number(k) for k in a], np.int32),
                    np.array([self.number(k) for k in b], np.int32),
                    np.array(g),
                )
            )

    def matrix(self):
        require(self.blocks and self.count > 1, "Need at least two connected contacts")
        row, col, g = (np.concatenate(x) for x in zip(*self.blocks))
        a = coo_matrix((-g, (row, col)), shape=(self.count, self.count)).tocsc()
        a = a + a.T
        a.setdiag(-np.asarray(a.sum(axis=0)).ravel())
        a.eliminate_zeros()
        require(
            connected_components(a, directed=False, return_labels=False) == 1,
            "Disconnected sheet or port",
        )
        return a.tocsc()

    def solve(self, reference, cases):
        """Batched independent DC load cases. Positive current enters the copper."""
        require(bool(cases), "No current cases")
        names = [k for k in self.nodes if isinstance(k, str)]
        require(reference in names, f"Missing reference {reference}")
        anchor = self.nodes[reference]
        keys = [self.nodes[k] for k in names]
        out = np.zeros((len(names), len(cases)))
        active = np.arange(self.count) != anchor
        matrix = self.matrix()[active, :][:, active]
        lu = splu(
            matrix,
            permc_spec="MMD_AT_PLUS_A",
            diag_pivot_thresh=0.0,
            options={"SymmetricMode": True},
        )
        for i in range(0, len(cases), 4):
            group = cases[i : i + 4]
            current = np.zeros((self.count, len(group)))
            for j, loads in enumerate(group):
                require(abs(sum(loads.values())) < 1e-9, "Unbalanced current case")
                for pin, value in loads.items():
                    require(pin in self.nodes, f"Unknown current contact {pin}")
                    current[self.nodes[pin], j] += value
            x = current[active]
            v = lu.solve(x)
            require(np.max(abs(matrix @ v - x)) < 1e-7, "Nodal current mismatch")
            current[anchor] = 0
            current[active] = v
            out[:, i : i + len(group)] = current[keys]
        return dict(zip(names, out))


@dataclass
class Artwork:
    z: dict
    metal: dict
    holes: list
    pads: dict

    @classmethod
    def load(cls, folder: Path, nets):
        """Read the requested nets. Resolve duplicate thermal-pad flashes by area."""
        files, z = copper.read_job(folder)
        metal = defaultdict(list)
        pads = defaultdict(dict)
        for layer, path in sorted(files.items()):
            text = path.read_text()
            marked = pin_positions(text) if layer in (0, 7) else {}
            for net, g, flash in features(text, layer + 1, nets.__contains__):
                metal[net, layer].append(g)
                if flash and marked:
                    key = tuple(round(v * 1e6) for v in g.centroid.coords[0])
                    if key in marked:
                        pin = marked[key]
                        if pin not in pads[net] or pads[net][pin][1].area < g.area:
                            pads[net][pin] = layer, g
        holes = [g for g, plated, _, _ in read_drills(folder) if plated]
        return cls(z, metal, holes, pads)

    def build(
        self,
        net,
        ports,
        pitch,
        temperature=85,
        plating=18,
        fraction=0.64,
        *,
        common=(),
        disks=False,
    ):
        """Set each contact to one potential, optionally tying source lands together.

        For the processor comparison, disks use the smaller land dimension.
        Otherwise shrink the plotted land about its centre. The optional
        common pins represent a single ideal source at several terminals.
        """
        ports = tuple(ports)
        require(len(set(ports)) == len(ports) >= 2, "Need distinct contacts")
        require(
            set(common) <= set(ports) and len(set(common)) < len(ports),
            "Invalid common terminals",
        )
        require(
            0.02 <= pitch <= 2 and 0.05 <= fraction <= 0.9, "Bad pitch or electrode"
        )
        require(10 <= plating <= 50, "Plating outside test range")
        rho = resistivity(temperature)
        shape_error = min(0.003, 0.012 * pitch)
        hole_index = sh.STRtree([p.centroid for p in self.holes])
        barrels = defaultdict(list)
        layers = defaultdict(list)
        for pin in ports:
            require(pin in self.pads[net], f"Missing {pin} on {net}")
            side, land = self.pads[net][pin]
            if disks:
                x0, y0, x1, y1 = land.bounds
                electrode = land.centroid.buffer(fraction * min(x1 - x0, y1 - y0) / 2)
            else:
                electrode = scale(land, xfact=fraction, yfact=fraction)
            layers[side].append((pin, electrode.simplify(shape_error)))
        network = Network()
        if common:
            root = network.number(common[0])
            for name in common[1:]:
                network.nodes[name] = root
        for side, z in sorted(self.z.items()):
            lands = self.metal.get((net, side))
            if not lands:
                require(not layers[side], f"No copper on {side} for {net}")
                continue
            pads = layers[side]
            sheet = copper.THICKNESS[side * 2] / rho
            islands = sh.get_parts(sh.union_all(lands))
            for island in islands:
                if island.is_empty:
                    continue
                holes = hole_index.query(island, predicate="contains")
                chosen = [(pin, e) for pin, e in pads if island.contains(e.centroid)]
                if len(holes) + len(chosen) < 2:
                    # A patch with one contact carries no lateral current.
                    continue
                shape = sh.set_precision(
                    sh.set_precision(island.simplify(shape_error), 0.0001), 0.0
                )
                contacts = list(chosen)
                for idx in holes:
                    bore = self.holes[idx].simplify(shape_error)
                    terminal = (idx, side)
                    for j, (name, pad) in enumerate(chosen):
                        if not bore.disjoint(pad):
                            terminal = name
                            contacts[j] = (name, contacts[j][1].union(bore))
                            break
                    else:
                        contacts.append((terminal, bore))
                    barrels[idx].append((z, terminal))
                network.area(shape, contacts, pitch, sheet)
        links = []
        for idx, levels in barrels.items():
            area = self.holes[idx].length * plating
            for (za, a), (zb, b) in pairwise(levels):
                require(zb > za, "Ambiguous barrel connection")
                links.append((a, b, area / (rho * (zb - za))))
        network.barrels(links)
        require(
            set(ports) <= set(network.nodes),
            f"Unused terminals {set(ports) - set(network.nodes)}",
        )
        return network


def pin_positions(text):
    """XY is in KiCad Gerber integer units. Ignore unnumbered mechanical pads."""
    pin = None
    found = {}
    for line in text.split("G04 APERTURE END LIST*", 1)[1].splitlines():
        if line.startswith(("%TD*", "%TO.C,")):
            pin = None
        elif m := copper.PINS.match(line):
            pin = ".".join(m.groups()) if m[2] else None
        elif pin and (m := copper.XY.fullmatch(line)) and m[3] == "3":
            found[int(m[1]), int(m[2])] = pin
    return found
