"""D3-02 DC drop from the inductor lands to the processor, in mV.

Read the reduced 85 °C copper matrices in core_paths.csv. Each peak
assumes a fixed total current on a single rail. The positive load may
vary independently on each ball within a box centered on equal sharing.
The return profiles are fixed sensitivity cases. See power.md.
"""

from __future__ import annotations
import argparse
import csv
import math
from pathlib import Path
from dataclasses import dataclass

import numpy as np

HERE = Path(__file__).parent


@dataclass(frozen=True)
class Supply:
    rail: str
    barrel_um: int
    amps: float
    pitch_um: float
    ground: float
    local: float
    lands: tuple[str, ...]
    resistance: np.ndarray

    def worst(
        self, spread: float, temperature: float, local: bool = False
    ) -> tuple[str, float, float, np.ndarray]:
        """Return worst land, positive drop, combined drop and currents in land order."""
        n = len(self.lands)
        factors = worst_shares(self.resistance, spread)
        currents = factors * (self.amps / n)
        # rho(T) = rho(20) * [1 + alpha * (T - 20)]
        if not math.isfinite(temperature) or not 0 <= temperature <= 105:
            raise ValueError("expect copper in [0, 105] °C")
        k = (1 + 0.00393 * (temperature - 20)) / (1 + 0.00393 * 65)
        drop = k * np.sum(self.resistance * currents, axis=1)
        index = int(np.argmax(drop))
        offset = self.local if local else self.ground
        return (
            self.lands[index],
            float(drop[index]),
            float(drop[index] + k * offset),
            currents[index],
        )


def worst_shares(matrix: np.ndarray, spread: float) -> np.ndarray:
    """Maximize each row's voltage against a fixed sum of load fractions.

    Transferring load to a larger coefficient can only increase the
    loss in that row. For odd counts the middle coefficient stays at
    equal share. Each row can choose a different loading pattern.
    """
    if not math.isfinite(spread) or not 0 <= spread <= 1:
        raise ValueError("expect fractional spread from zero to one")
    n = matrix.shape[0]
    if n < 1 or matrix.shape != (n, n) or not np.all(np.isfinite(matrix)):
        raise ValueError("expected a finite square matrix")
    order = np.argsort(matrix, axis=1)
    levels = np.ones(n)
    levels[: n // 2] -= spread
    levels[n - n // 2 :] += spread
    factors = np.empty(matrix.shape, dtype=float)
    np.put_along_axis(factors, order, levels[None, :], axis=1)
    return factors


def read(path: Path = HERE / "core_paths.csv") -> list[Supply]:
    groups = {}
    with path.open(encoding="utf-8", newline="") as f:
        for r in csv.DictReader(f):
            info = (
                r["rail"],
                int(r["barrel_um"]),
                *(float(r[k]) for k in ("load_A", "pitch_um", "return_mV", "local_mV")),
            )
            groups.setdefault(info, []).append(
                (r["land"], list(map(float, r["lower_triangle_mOhm"].split())))
            )
    result = []
    for info, rows in groups.items():
        n = len(rows)
        if len(set(x[0] for x in rows)) != n or any(
            len(row) != i + 1 for i, (_, row) in enumerate(rows)
        ):
            raise ValueError(f"invalid port list for {info[0]}")
        if not all(math.isfinite(v) and v > 0 for v in info[1:]):
            raise ValueError(f"invalid test conditions for {info[0]}")
        m = np.zeros((n, n))
        for i, (_, row) in enumerate(rows):
            m[i, : i + 1] = m[: i + 1, i] = row
        if not np.all(np.isfinite(m)) or np.linalg.eigvalsh(m).min() <= 0:
            raise ValueError(f"non-passive copper matrix for {info[0]}")
        result.append(Supply(*info, tuple(x[0] for x in rows), m))
    return result


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument(
        "--spread",
        type=float,
        default=0.5,
        help="fraction on either side of equal share",
    )
    p.add_argument("--temperature", type=float, default=85, help="copper in °C")
    p.add_argument(
        "--local",
        action="store_true",
        help="use the fixed return concentrated near each rail",
    )
    p.add_argument(
        "--currents",
        action="store_true",
        help="show one worst-case distribution per rail",
    )
    a = p.parse_args()
    print(
        "rail       µm   load   land        feed    return      total    headroom at 0.90 V"
    )
    for r in read():
        try:
            land, v, total, c = r.worst(a.spread, a.temperature, a.local)
        except ValueError as e:
            p.error(str(e))
        print(
            f"{r.rail:9}  {r.barrel_um:2}  {r.amps:3.1f} A  {land:8}  {v:6.3f}   {total - v:6.3f}     {total:6.3f}   {18 - total:+6.3f} mV"
        )
        if a.currents:
            print("  " + " ".join(f"{k}={val:.4f}A" for k, val in zip(r.lands, c)))


if __name__ == "__main__":
    main()
