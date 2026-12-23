"""D3-02 VTT contact sharing and low-frequency error budget.

Requires NumPy. Run from capture/ with OPENBLAS_NUM_THREADS=1.
All units in the nodal solve are V, A, ohm. See termination.md for
the measurement locations, sensitivity assumptions and limitations.
"""

from dataclasses import dataclass
from itertools import product
from math import log
import numpy as np

# Common resistance and branch resistances in mΩ. Shared term is the
# mutual DC transfer resistance at R336.1 / R337.1, source at U303.3.
# The last two columns include the vias up to the connector lands.
# Columns do not include any socket or component resistance.
COPPER_MOHM = (
    (2.857895, 3.337633, 3.220979),  # -20 °C, 25 µm barrel
    (4.668423, 5.795705, 5.620706),  # 85 °C, 18 µm
    (5.350442, 6.883355, 6.694019),  # 110 °C, 15 µm
)
# Allow all supply and return drops simultaneously. This ignores
# cancellation and assumes equipotential buses on the module.
VDD_CONTACT = 0.060 * 2.4 / 18
GROUND_CONTACT = 0.060 * 3.1 / 52  # exclude SPD strap connections
RAIL_ERROR = 0.0010 + 0.5 * (VDD_CONTACT + GROUND_CONTACT)
LIMIT = 0.020 + 0.010 * 1.283  # smallest module DC error allowance


@dataclass(frozen=True)
class OperatingPoint:
    vdd: float = 1.35
    load: float = 0.6
    copper: int = 1
    contact_a: float = 0.060
    contact_b: float = 0.060
    shunt_a: float = 0.035
    shunt_b: float = 0.035


def corners():
    """Independent signs of R338/339/341–344, R340/345 and three device errors."""
    return np.array(list(product((-1.0, 1.0), repeat=11)))


def solve(case, signs):
    """Solve the settled dual feedback loop in regulation. No saturation model.

    Return carrier lands A/B, contact currents A/B, module voltage, U303
    output, U305 output and U305 IN+. Positive load draws current.
    """
    z = np.asarray(signs, dtype=float)
    if z.ndim != 2 or z.shape[1] != 11 or not np.all(np.abs(z) <= 1):
        raise ValueError("expected 11 normalized tolerances per row")
    shared, ra, rb = np.array(COPPER_MOHM[case.copper]) * 0.001
    ra += case.shunt_a
    rb += case.shunt_b
    r338, r339, r341, r342 = 2200 * (1 + 0.0035 * z[:, :4].T)
    r343, r344 = 2000 * (1 + 0.0012 * z[:, 4:6].T)
    r340 = 10000 * (1 + 0.02 * z[:, 6])
    r345 = 1e6 * (1 + 0.006 * z[:, 7])
    f = 0.5 * case.vdd + 0.0304 * z[:, 8]  # U303.5 including rail sample mismatch
    vos = 0.00012 * z[:, 9]  # U305 IN− minus IN+
    ib = 100e-9 * z[:, 10]  # into U303.5
    # Unknowns P203, P204, I203, I204, module, common branch feed,
    # trim output and non-inverting input. Ground is R344.2.
    a = np.zeros((len(z), 8, 8))
    b = np.zeros((len(z), 8))
    for i, (r, c, s, h) in enumerate(
        ((ra, case.contact_a, r338, r341), (rb, case.contact_b, r339, r342))
    ):
        # Branch also supplies both resistive sense paths at the land.
        a[:, i, i] = 1 + r / s + r / h
        a[:, i, 2 + i] = r
        a[:, i, 5] = -1
        a[:, i, 7] = -r / h
        b[:, i] = r * f / s
        a[:, 2 + i, i] = 1
        a[:, 2 + i, 2 + i] = -c
        a[:, 2 + i, 4] = -1
    a[:, 4, 2:4] = 1
    b[:, 4] = case.load
    # U303 feedback KCL multiplied by R340.
    a[:, 5, 0] = r340 / r338
    a[:, 5, 1] = r340 / r339
    a[:, 5, 6] = 1
    b[:, 5] = f * (1 + r340 / r338 + r340 / r339) + r340 * ib
    # U305 input currents negligible compared to the applied offset allowance.
    a[:, 6, 0] = r342 / (r341 + r342)
    a[:, 6, 1] = 1 - a[:, 6, 0]
    a[:, 6, 7] = -1
    a[:, 7, 7] = 1 + r345 / r343 + r345 / r344
    a[:, 7, 6] = -1
    b[:, 7] = case.vdd * r345 / r343 - vos * a[:, 7, 7]
    # Use an explicit column axis for the NumPy 1.x and 2.x batched interfaces.
    x = np.linalg.solve(a, b[:, :, None])[:, :, 0]
    x[:, 5] += shared * (case.load + (x[:, 0] - f) / r338 + (x[:, 1] - f) / r339)
    return x


def cases():
    shunt = (0.035 * (1 - 0.0175), 0.035 * (1 + 0.0175))
    contact = (0, 0.030, 0.060)
    for t in product(
        (1.283, 1.35, 1.450), (-0.6, 0, 0.6), range(3), contact, contact, shunt, shunt
    ):
        yield OperatingPoint(*t)


def envelope():
    z = corners()
    count = 0
    hi = np.full(6, -np.inf)
    lo = -hi
    for case in cases():
        x = solve(case, z)
        count += len(x)
        y = x[:, 1:7].copy()
        y[:, 0] = 0.5 * (x[:, 0] + x[:, 1] - case.vdd)
        y[:, 3] -= 0.5 * case.vdd
        lo = np.minimum(lo, y.min(axis=0))
        hi = np.maximum(hi, y.max(axis=0))
    if not np.isfinite([lo, hi]).all():
        raise ArithmeticError("VTT solution is not finite")
    return count, lo, hi


def rc_times():
    """Min/max EN crossings in µs for initial 0 V or fully charged C347."""
    times = []
    for supply, rs, r, c, logic, en in product(
        (3.1, 4.5),
        (120 * 0.98, 120 * 1.02 + 10),
        (30e3 * 0.98, 30e3 * 1.02),
        (15e-9 * 0.946, 15e-9 * 1.054),
        (-2.1e-6, 2.1e-6),
        (-0.1e-6, 0.1e-6),
    ):
        # Logic loads are on VTT_EN, U302 leakage is on the far end of R351.
        tau = (rs + r) * c * 1e6
        off = -logic * rs - en * (r + rs)
        on = off + supply
        for v in (0.35, 0.8):
            times.append((tau * log(on / (on - v)), tau * log(supply / (v - off))))
    return np.min(times, axis=0), np.max(times, axis=0)


if __name__ == "__main__":
    n, low, high = envelope()
    print(f"{n:,} DC cases")
    for label, l, h in zip(
        (
            "Mean land error, mV",
            "I203, mA",
            "I204, mA",
            "Module error before rail allowance, mV",
            "U303 output, mV",
            "U305 output, mV",
        ),
        low,
        high,
    ):
        print(f"{label:40} {1e3 * l:9.3f} to {1e3 * h:9.3f}")
    e = max(-low[3], high[3]) + RAIL_ERROR
    print(
        f"Module magnitude with rail allowance {1e3 * e:.3f} mV, DC budget left {1e3 * (LIMIT - e):.3f} mV"
    )
    early, late = rc_times()
    print(
        f"EN rise {early[0]:.2f} to {late[0]:.2f} µs, fall {early[1]:.2f} to {late[1]:.2f} µs"
    )
    print(f"EN command to U302 95% up to {late[0] + 220 + 440:.2f} µs in the RC model")
