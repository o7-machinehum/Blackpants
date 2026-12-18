"""D3-01 USB-C comparator and sink loading calculations.

Run with Python 3 from this directory. Component identities and pin mappings are
checked separately against the saved schematic by design_checks.py. Refer to
power.md for assumptions, data sheets and the bench checks that remain open.
"""

from itertools import product
from math import log
import json

VCC = (2.97, 3.63)
# Type-C release 2.0, tables 4-25 and 4-36. Quantities in ohms and volts.
RD = (4590.0, 5610.0)
LEVELS = {
    "open": (-0.25, 0.15),
    "default": (0.25, 0.61),
    "1.5 A": (0.70, 1.16),
    "3 A": (1.31, 2.04),
}
TOL_CHIP = 0.017  # 1% plus 0.7% temperature and drift allowance
TOL_PRECISION = 0.005  # 0.1% plus 0.4%
# Allowances to verify at temperature, including board and capacitor leakage.
INPUT_LEAK = 25e-9  # combined at each filtered node, includes both input pins
TVS_LEAK = 100e-9  # D121/D122, conservative bound taken from 5 V line
V_ERROR = 0.005  # input-referred switching uncertainty incl. offset and noise
R_SERIES = 100.0
R_TOP = 71500.0
R_BOTTOM = 200000.0
VREF = 1.250
DIVIDER = (47000.0, 100000.0, 19600.0)
# Bound the path on either side of the sensing tap by 1 ohm per leg.
LEAD = (0.0, 1.0)


def pair(x, tol):
    return x * (1 - tol), x * (1 + tol)


def parallel(a, b):
    return a * b / (a + b)


def extent(it):
    a = tuple(it)
    return min(a), max(a)


def tap_voltages(v, hi, mid, lo, ih=0.0, il=0.0):
    # Positive ih and il draw current out of the upper and lower taps.
    i = (v - hi * ih + lo * il) / (hi + mid + lo)
    return v - (i + ih) * hi, (i - il) * lo


def reference_limits():
    bounds = [[], []]
    ib = []
    for v, h, m, l, ih, il in product(
        pair(VREF, 0.010),
        pair(DIVIDER[0], TOL_CHIP),
        pair(DIVIDER[1], TOL_CHIP),
        pair(DIVIDER[2], TOL_PRECISION),
        (-INPUT_LEAK, INPUT_LEAK),
        (-INPUT_LEAK, INPUT_LEAK),
    ):
        vh, vl = tap_voltages(v, h, m, l, ih, il)
        for a, w in zip(bounds, (vh, vl)):
            a.extend((w - V_ERROR, w + V_ERROR))
        for supply, bias in product(VCC, pair(47000.0, TOL_CHIP)):
            ib.append(((supply - v) / bias - (v - vh) / h) * 1e6)
    return tuple(extent(u) for u in bounds), extent(ib)


def line_corners(rd=RD):
    for r, lead, tail, ru, rl, current, d in product(
        pair(R_SERIES, TOL_PRECISION),
        LEAD,
        LEAD,
        pair(R_TOP, TOL_PRECISION),
        pair(R_BOTTOM, TOL_PRECISION),
        (-INPUT_LEAK, INPUT_LEAK),
        rd,
    ):
        yield r + lead, ru, rl, current, d + tail


def trip(threshold, rs, ru, rl, current, rd):
    # Back-solve the shunt, then include the drop from J101 through R121/R122.
    branch = threshold / rl + current
    tap = threshold + ru * branch
    return tap + rs * (tap / rd + branch)


def load(v, rs, ru, rl, current, rd, tvs):
    # The capacitor is open at DC. Include the load even if the logic reads low.
    tap = (v / rs - current * rl / (ru + rl)) / (1 / rs + 1 / rd + 1 / (ru + rl))
    return v / ((v - tap) / rs + tvs)


def rd_window():
    # Solve for the internal Rd needed at each extreme of effective connector Rd.
    windows = []
    for target in RD:
        solutions = []
        for args in line_corners((0.0,)):
            rs, ru, rl, current, tail = args
            for v, leak in product((0.25, 2.04), (0.0, TVS_LEAK)):
                entering = v / target - leak
                tap = v - rs * entering
                branch = (tap + rl * current) / (ru + rl)
                solutions.append(tap / (entering - branch) - tail)
        windows.append(max(solutions) if target == RD[0] else min(solutions))
    return tuple(windows)


def permit(a, b, hi, lo):
    # U919 outputs release in pairs. A high makes U920 a two-input OR gate.
    return (a > hi and b < lo) or (a < lo and b > hi)


def response(trip_range, initial, final):
    # Ideal CC step. Bound C by 1.35 nF incl temperature and parasitics.
    # The passive source resistance is no greater than the modelled sink Rd
    # shunted by the source. Include the whole Rd here.
    tau = (
        parallel(
            R_TOP * (1 + TOL_PRECISION) + RD[1] + LEAD[1],
            R_BOTTOM * (1 + TOL_PRECISION),
        )
        * 1.35e-9
    )
    return 1000 * tau * max(log((initial - final) / (t - final)) for t in trip_range)


def calculate():
    (high, low), ib = reference_limits()
    hi, lo = [
        extent(trip(t, *args) for args in line_corners() for t in b)
        for b in (high, low)
    ]
    bias = extent(
        load(v, *args, i)
        for v, i in product((0.25, 2.04), (0.0, TVS_LEAK))
        for args in line_corners()
    )
    window = rd_window()
    # All extrema at both inputs for the static voltage ranges. Either pin
    # may be the active one. Include asymmetric debug-accessory advertisements.
    count = 0
    for (na, va), (nb, vb) in product(LEVELS.items(), repeat=2):
        for a, b, h, l in product(va, vb, hi, lo):
            count += 1
            valid = {na, nb} == {"open", "3 A"}
            if permit(a, b, h, l) != valid:
                raise ValueError(f"CC window violation {na}, {nb}, {a}, {b}, {h}, {l}")
    # U918 SENSE path, 405 mV nominal falling threshold. Its own comparator
    # has up to 2.5% hysteresis. These bounds only cover the falling edge.
    vbus = extent(
        v * (1 + rt / rb) + i * rt
        for v, rt, rb, i in product(
            pair(0.405, 0.02),
            pair(100000.0, TOL_CHIP),
            pair(10000.0, TOL_CHIP),
            (-25e-9, 25e-9),
        )
    )
    return {
        "high_trip_at_J101_V": hi,
        "low_trip_at_J101_V": lo,
        "nominal_sense_thresholds_V": tap_voltages(VREF, *DIVIDER),
        "nominal_jack_trips_V": [
            trip(t, R_SERIES, R_TOP, R_BOTTOM, 0.0, 5100.0)
            for t in tap_voltages(VREF, *DIVIDER)
        ],
        "static_extremes_checked": count,
        "min_high_gap_mV": 1000 * min(hi[0] - 1.16, 1.31 - hi[1]),
        "min_low_gap_mV": 1000 * min(lo[0] - 0.15, 0.25 - lo[1]),
        "ref_shunt_current_uA": ib,
        "nominal_Rd_with_zero_leakage_ohm": R_SERIES
        + parallel(5100.0, R_TOP + R_BOTTOM),
        "connector_Rd_if_PMIC_at_full_limits_ohm": bias,
        "required_internal_Rd_ohm": window,
        "filter_only_3A_to_1A5_ms": response(hi, 2.04, 1.16),
        "filter_only_inactive_to_default_ms": response(lo, -0.25, 0.25),
        "filter_only_start_ms": response(hi, -0.25, 1.31),
        "VBUS_falling_trip_V": vbus,
    }


if __name__ == "__main__":
    print(json.dumps(calculate(), indent=2))
