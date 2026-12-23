"""Two-terminal models for the six inductors and three capacitors on CK and CKE.

Use simple, explicit approximations by default. Optionally read the three
Murata SPICE collections from a local directory. No netlist is executed.
"""

from collections import defaultdict
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
from zipfile import ZipFile

import numpy as np

COIL = "LQG15HN6N8G02"
BRANCH1 = "LQG15HS7N5G02"
TRUNK = "LQG15HS6N2B02"
CAP = "GRM0335C1H4R0BA01"
ENABLE = "GRM0335C1H3R9BA01"
UPSTREAM = "GRM0335C1H2R7BA01"


@lru_cache(maxsize=6)
def elements(folder, part):
    if part in (CAP, UPSTREAM, ENABLE):
        archive = "grm.zip"
    elif part == COIL:
        archive = "lqg15hn.zip"
    else:
        archive = "lqg15.zip"
    with ZipFile(Path(folder) / archive) as z:
        (item,) = [p for p in z.namelist() if Path(p).name == part + ".mod"]
        raw = z.read(item).decode("ascii").lower()
    start, *rows, end = [
        line.split()
        for line in raw.splitlines()
        if line.strip() and not line.strip().startswith("*")
    ]
    if start != [".subckt", part.lower(), "port1", "port2"] or end[0] != ".ends":
        raise ValueError(f"Unexpected terminals on {part}")
    result = []
    for name, a, b, s in rows:
        value = float(s)
        if a == b or name[0] not in "rlc" or not 0 < value < np.inf:
            raise ValueError(f"Review {name} in {part}")
        result.append((name[0], a, b, value))
    return result


@lru_cache(maxsize=32)
def reduction(folder, part, omega):
    """Reduce internal degree-two nodes and combine parallel admittances."""
    w = np.frombuffer(omega, dtype=np.float64)
    # Evaluate the DC limit at an arbitrarily small frequency.
    s = 1j * np.where(w > 0, w, 1e-17) * 1e12
    adj = defaultdict(set)
    terms = defaultdict(complex)

    def add(a, b, y):
        adj[a].add(b)
        adj[b].add(a)
        terms[tuple(sorted((a, b)))] += y

    for k, a, b, v in elements(folder, part):
        add(a, b, {"l": 1 / (v * s), "c": v * s, "r": 1 / v}[k])
    while len(adj) > 2:
        mid = min(x for x in adj if x not in ("port1", "port2") and len(adj[x]) == 2)
        a, b = sorted(adj.pop(mid))
        adj[a].remove(mid)
        adj[b].remove(mid)
        lft = terms.pop(tuple(sorted((mid, a))))
        rgt = terms.pop(tuple(sorted((mid, b))))
        add(a, b, lft * rgt / (lft + rgt))
    if set(terms) != {("port1", "port2")}:
        raise ValueError(f"Unresolved terminals on {part}")
    z = 1 / terms["port1", "port2"]
    if not np.all(np.isfinite(z)) or np.any(z.real < 0):
        raise ArithmeticError(part)
    z.flags.writeable = False
    return z


@dataclass(frozen=True)
class ClockParts:
    # L302 to L305 at the split, then L306/L307 in the common trunk.
    # A zero in a series position selects a 0 ohm link.
    inductors: tuple[float, ...] = (6.8, 6.8, 7.5, 7.5, 6.2, 6.2)
    capacitor: float = 4.0  # C338 at fork
    upstream_pf: float = 2.7  # C339, closer to the SoC
    series_mount_nh: float = 0.20
    upstream_mount_nh: float = 0.10
    coil_mount_nh: float = 0.20
    cap_mount_nh: float = 0.10
    cap_pad_pf: float = 0.055
    archive_dir: str = ""

    def __post_init__(self):
        if (
            len(self.inductors) != 6
            or min(*self.inductors, self.capacitor, self.upstream_pf) < 0
        ):
            raise ValueError(
                "Expected six inductors and two capacitors in the clock network"
            )

    def coil_z(self, w, index):
        value = self.inductors[index]
        if value == 0:
            return 0.05 + 1j * w * 405
        branch = index // 2
        target, part = ((6.8, COIL), (7.5, BRANCH1), (6.2, TRUNK))[branch]
        mount = self.series_mount_nh if branch == 2 else self.coil_mount_nh
        if self.archive_dir:
            z = reduction(self.archive_dir, part, w.tobytes())
        else:
            # Passive fit to complex impedance through 3.5 GHz. Use
            # ohms, nH and pF. Each series R||L section adds loss.
            r, inductance, c, parallel, sections = (
                (
                    0.149300, 5.911814, 0.176456, 7882,
                    ((0.030234, 0.299330), (0.243124, 0.529645), (0.859750, 0.243079)),
                ),
                (
                    0.121630, 7.097081, 0.165217, 9928,
                    ((0.069696, 1.373180), (0.330106, 0.685753), (0.995459, 0.283118)),
                ),
                (
                    0.106065, 5.992672, 0.147586, 8799,
                    ((0.074820, 1.035058), (0.268983, 0.558973), (0.822927, 0.225708)),
                ),
            )[branch]
            series = r + 1j * w * 1000 * inductance
            for resistance, nh in sections:
                xl = 1j * w * 1000 * nh
                series += resistance * xl / (resistance + xl)
            z = series / (1 + (1 / parallel + 1j * w * c) * series)
        return z * (value / target) + 0.05 + 1j * w * 1000 * mount

    def cap_y(self, w, source=False):
        value, nominal, part, mount = (
            (self.upstream_pf, 2.7, UPSTREAM, self.upstream_mount_nh)
            if source
            else (self.capacitor, 4.0, CAP, self.cap_mount_nh)
        )
        return self.shunt(w, value, nominal, part, mount)

    def enable_y(self, w, value, mount):
        # C340 is single-ended and has its own tolerance and mounting.
        return self.shunt(w, value, 3.9, ENABLE, mount)

    def shunt(self, w, value, nominal, part, mount):
        if not value:
            return 0j * w
        if self.archive_dir:
            z = reduction(self.archive_dir, part, w.tobytes()) * (nominal / value)
            return np.where(w == 0, 0j, 1 / (z + 1j * w * 1000 * mount))
        r, inductance_ph = {
            CAP: (0.382, 261),
            UPSTREAM: (0.368, 259),
            ENABLE: (0.382, 265),
        }[part]
        series = (r + 1j * w * inductance_ph) * (
            nominal / value
        ) + 1j * w * 1000 * mount
        y = 1j * w * value
        return y / (1 + series * y)
