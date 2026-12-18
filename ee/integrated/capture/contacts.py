"""J301 DC supply and return sharing from the D3-01 carrier resistance matrices.

Use Python 3.10+ and NumPy. Positive currents in A flow into a VDD contact
or out of a VSS contact. Resistances are mΩ and offsets are mV. The module
buses are equipotential. See socket.md before interpreting the ranges.
"""

import csv
from dataclasses import dataclass
from pathlib import Path
import numpy as np

HERE = Path(__file__).parent


@dataclass(frozen=True)
class Rail:
    pads: tuple[str, ...]
    cases: tuple[tuple[str, ...], ...]
    load: np.ndarray
    transfer: np.ndarray
    fixed: np.ndarray
    taps: np.ndarray

    @classmethod
    def read(cls, supply: bool, copper_c: float = 85, plating_um: int = 18):
        if plating_um not in (18, 25):
            raise ValueError("Use the 18 or 25 µm case")
        rail = "vcc_dram" if supply else "gnd"

        def table(kind):
            with (
                HERE / "socket" / f"{plating_um}um" / f"{rail}_{kind}.csv"
            ).open() as f:
                rows = csv.reader(f)
                return next(rows), list(rows)

        header, matrix = table("mohm")
        pins, cases = table("mv")
        pads = header[1:]
        n = len(pads)
        nodes = pins[5:]
        if (
            nodes != [row[0] for row in matrix]
            or nodes[:n] != pads
            or len(set(nodes)) != len(nodes)
        ):
            raise ValueError("Unexpected carrier matrix order")
        if (
            n != (18 if supply else 52)
            or len(cases) != 24
            or not -20 <= copper_c <= 110
        ):
            raise ValueError("Unexpected carrier dimensions or copper temperature")
        # Uniform copper temperature. Only the metal resistance scales.
        ratio = (1 + 0.00393 * (copper_c - 20)) / (1 + 0.00393 * 65)
        m = np.array([row[1:] for row in matrix], float) * ratio
        f = np.array([row[5:] for row in cases], float).T * ratio
        if not (
            np.isfinite(m).all()
            and np.isfinite(f).all()
            and np.allclose(m[:n], m[:n].T, atol=1.0e-8, rtol=0)
        ):
            raise ValueError("Invalid or nonreciprocal carrier matrix")
        # Half-supply sample, feedback, falling monitor in that order.
        taps = np.zeros((3, len(nodes)))
        if supply:
            taps[0, nodes.index("R343.1")] = 1
            taps[1, nodes.index("R314.1")] = 1
            taps[2, nodes.index("R924.1")] = 1
        else:
            taps[0, nodes.index("R344.2")] = 1
            for i, ic, gnd, r in (
                (1, "U302.2", "R316.2", 39.2 / 22),
                (2, "U922.5", "R928.2", 2.2 / 19.6),
            ):
                taps[i, nodes.index(ic)] = 1 + r
                taps[i, nodes.index(gnd)] = -r
        return cls(
            tuple(pads),
            tuple(tuple(row[:4]) for row in cases),
            np.array([row[4] for row in cases], float),
            m,
            f,
            taps,
        )

    def system(self, resistance):
        """Carrier port impedances plus KCL at the common module node."""
        n = len(self.pads)
        a = np.zeros((n + 1, n + 1))
        a[:n, :n] = self.transfer[:n] + np.diag(resistance)
        a[:n, n] = -1
        a[n, :n] = 1
        return a

    def measure(self, resistance):
        """For known individual resistances in pad order, return currents and losses."""
        r = np.asarray(resistance, float)
        n = len(self.pads)
        if r.shape != (n,) or not np.isfinite(r).all() or (r < 0).any():
            raise ValueError("Supply one finite nonnegative resistance per pad")
        sol = np.linalg.solve(self.system(r), np.vstack((-self.fixed[:n], self.load)))
        current = sol[:n]
        nodes = self.fixed + self.transfer @ current
        if not (
            np.allclose(nodes[:n] + r[:, None] * current, sol[n], atol=1.0e-8, rtol=0)
            and np.allclose(current.sum(axis=0), self.load, atol=1.0e-9, rtol=0)
        ):
            raise ArithmeticError("Inconsistent carrier or module node")
        return current, sol[n] - self.taps @ nodes

    def bounds(self, low, high):
        """Bound every current and each reference loss over a resistance box.

        For two settings r and s, subtracting the nodal equations gives
        x(s)-x(r) = -A(s)^-1 [(s-r)*i(r), 0]. The inverse's current
        block has positive diagonal and negative off-diagonal entries.
        The corresponding loss sensitivities have one sign. Check at
        the lower limits. Increasing any series resistance preserves
        these signs by the rank-one inverse update. Thus a corner whose
        current directions agree with its selected endpoints bounds the
        output for every s in the box. Recheck signs after each solve.
        """
        if not 0 <= low <= high or not np.isfinite(high):
            raise ValueError("Invalid contact interval")
        n = len(self.pads)
        nc = len(self.cases)
        q = np.vstack(
            (
                np.eye(n, n + 1),
                np.column_stack((-self.taps @ self.transfer, np.ones(3))),
            )
        )
        sense = -q @ np.linalg.inv(self.system(np.full(n, low)))[:, :n]
        direction = np.ones_like(sense)
        direction[np.arange(n), np.arange(n)] = -1
        if not np.all(direction * sense > 0):
            raise ArithmeticError("Sign test failed. Cannot bound current sharing")

        def extreme(sign):
            # One corner for every requested output and load condition.
            outputs = np.repeat(np.arange(n + 3), nc)
            cases = np.tile(np.arange(nc), n + 3)
            wanted = sign * direction[outputs]
            choice = wanted > 0
            for _ in range(12):
                unique, idx = np.unique(choice, axis=0, return_inverse=True)
                results = []
                for mask in unique:
                    i, v = self.measure(np.where(mask, high, low))
                    results.append(np.vstack((i, v)))
                values = np.array(results)[idx.ravel(), :, cases]
                update = (wanted * values[:, :n]) > 0
                if np.array_equal(choice, update):
                    return values[np.arange(len(cases)), outputs].reshape(n + 3, nc)
                choice = update
            raise ArithmeticError("No self-consistent current directions")

        return extreme(-1), extreme(1)


def combined(p, g):
    """Per-case lost regulation, lost falling threshold and signed reference shift."""
    return np.vstack((p[-2] + g[-2], p[-1] + g[-1], (p[-3] - g[-3]) * 0.5))


def report(copper_c, low, high, plating_um=18):
    power, ground = (Rail.read(p, copper_c, plating_um) for p in (True, False))
    if power.cases != ground.cases:
        raise ValueError("Mismatched load scenarios")
    p0, p1 = power.bounds(low, high)
    g0, g1 = ground.bounds(low, high)

    def peak(rail, low, high):
        worst = np.maximum(abs(low[:-3]), abs(high[:-3]))
        i, j = np.unravel_index(worst.argmax(), worst.shape)
        return f"{worst[i, j] * 1000:6.1f} {rail.pads[i]:8}"

    losses = combined(p1, g1)
    delta = max(abs(combined(p1, g0)[2]).max(), abs(combined(p0, g1)[2]).max())
    return (
        f"{copper_c:3} {low:2}–{high:<2}  {peak(power, p0, p1)}  {peak(ground, g0, g1)}"
        f"  {losses[0].max():7.3f} {losses[1].max():7.3f} {delta:7.3f}"
    )


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--plating",
        type=int,
        choices=(18, 25),
        default=18,
        help="Carrier matrix set by via plating in µm",
    )
    args = parser.parse_args()
    print(f"Barrel plating {args.plating} µm")
    print(" °C   mΩ     VDD mA + pad    VSS mA + pad      reg mV trip mV  ref mV")
    for temp in (0, 85, 105):
        for limits in (
            (5, 20),
            (5, 30),
            (5, 60),
            (10, 50),
            (10, 60),
            (15, 60),
            (20, 60),
            (60, 60),
        ):
            print(report(temp, *limits, plating_um=args.plating))
