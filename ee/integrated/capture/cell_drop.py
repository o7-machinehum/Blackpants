"""Steady discharge estimates for D3-02 with cell emulators, no USB.

Treat the two switches as already on with fixed on-resistance and no
reverse current. Run both single-source cases as well. Linear ORing,
breaker action, UVLO and the actual switch state must be checked on
the bench. See power.md. Units are V, A, mΩ, mV and mW.
"""

from dataclasses import dataclass
from itertools import product
from math import isfinite
from typing import Optional


# Run cell_extract.py --pitch 0.061 --ground 0.28 on the same X2 and
# schematic exports. At 70 °C each column injects one ampere at a bay.
# FEED starts at U911.6/U912.6. RETURN and GROUND use U501.53 as zero.
# LOAD is the offset at both negative contacts and both switch grounds
# for 1 A of distributed load. BRANCH goes through each fuse and shunt
# to the eFuse input, copper only, with a separate row for each bay.
FEED = ((6.55866245, 4.286274338), (4.286274338, 6.374645127))
RETURN = ((1.042220554, 0.715841759), (0.715841759, 0.912527523))
GROUND = ((0.763527921, 0.65252531), (0.581926305, 0.54877462))
LOAD = (0.527506412, 0.518710458, 0.535197658, 0.55694422)
BRANCH = (
    (2.56478595, 0.790604166, 4.774490074),
    (0.530448132, 0.876885785, 4.494951744),
)
SHUNT = 27.0
TARGET = 3.3 + 0.2  # check 3.3 V LDO headroom before adding load steps


def breaker(ref, delta_c=60):
    """Low, nominal and high trip estimates in A after startup.

    TPS259474L equation 5, 1% RILM and 100 ppm/K. Use the wider
    1 A tolerance at U910 and the 2–6 A tolerance at U911/912.
    The data sheet tabulates nearby resistor values. These are
    sensitivity cases, not guaranteed trip limits at our settings.
    """
    if ref not in ("U910", "U911", "U912") or not 0 <= delta_c <= 100:
        raise ValueError("Select a fitted eFuse and a 0–100 °C temperature change")
    ohms, error = (3000, 0.15) if ref == "U910" else (1000, 0.10)
    tolerance = 0.01 + 100e-6 * delta_c
    nominal = 3334 / ohms
    return (
        nominal * (1 - error) / (1 + tolerance),
        nominal,
        nominal * (1 + error) / (1 - tolerance),
    )


@dataclass(frozen=True)
class Bay:
    volts: float  # under load at the emulator terminals
    contacts: float = 60.0  # pair, sensitivity assumption
    switch: float = 45.0
    fuse: float = 12.5  # cold nominal

    def __post_init__(self):
        if (
            not all(
                isfinite(x) and x >= 0 for x in (self.contacts, self.switch, self.fuse)
            )
            or not isfinite(self.volts)
            or self.volts <= 0
        ):
            raise ValueError("Expected positive voltage and nonnegative resistances")

    def before_switch(self, i):
        return self.contacts + self.fuse + SHUNT + sum(BRANCH[i])


@dataclass(frozen=True)
class Result:
    current: tuple[float, float]
    sense: tuple[Optional[float], Optional[float]]
    vbat: float
    vsys: float
    warnings: tuple[str, ...]


def milliohms(bay, i, j):
    """Terminal-to-PMIC drop on branch i per ampere of branch j."""
    common = FEED[i][j] + RETURN[i][j] - LOAD[i]
    return common + (bay.before_switch(i) + bay.switch if i == j else 0)


def estimate(a: Optional[Bay], b: Optional[Bay], amps=3.0, batfet=30.0):
    """Assume a fixed total BAT current with either or both paths available."""
    if not isfinite(amps) or amps <= 0 or not isfinite(batfet) or batfet < 0:
        raise ValueError(
            "Expected positive total current and nonnegative BATFET resistance"
        )
    if a is None and b is None:
        raise ValueError("Select at least one enabled path")
    if b is None:
        i1 = amps
    elif a is None:
        i1 = 0.0
    else:
        # Require equal bus voltage and i1+i2=amps with both sourcing.
        r1 = milliohms(a, 0, 0) - milliohms(b, 1, 0)
        r2 = milliohms(b, 1, 1) - milliohms(a, 0, 1)
        i1 = min(amps, max(0.0, ((a.volts - b.volts) * 1000 + r2 * amps) / (r1 + r2)))
    current = (i1, amps - i1)
    flags = []
    sense = [None, None]
    bus = []
    for i, x in enumerate([a, b]):
        if x is None:
            continue
        vin = x.volts - x.before_switch(i) * current[i] / 1000
        # Switch IN referenced locally to its own ground.
        g = sum((RETURN[i][j] - GROUND[i][j]) * v for j, v in enumerate(current))
        sense[i] = vin - (g + (LOAD[i + 2] - LOAD[i]) * amps) / 1000
        if current[i] == 0:
            flags.append(f"BT{i + 1} blocked in this estimate")
            continue
        bus.append(
            x.volts - sum(milliohms(x, i, j) * v for j, v in enumerate(current)) / 1000
        )
        if current[i] >= breaker(f"U{911 + i}")[0]:
            flags.append(f"BT{i + 1} may latch off at the current limit")
        if sense[i] <= limits(499e3, False, 60)[2]:
            flags.append(f"BT{i + 1} may turn off")
    vsys = min(bus) - batfet * amps / 1000
    if vsys < TARGET:
        flags.append("check LDO dropout")
    return Result(current, tuple(sense), min(bus), vsys, tuple(flags))


def limits(bottom, rising, delta_c=0):
    """TPS259474 divider trip range for ±100 nA, plus resistor tolerance."""
    # R941/961, R943/963 and R932 are the high sides. R933 is a 1% part.
    dividers = {
        499e3: (1e6, 50, 0.001, 25),
        187e3: (499e3, 25, 0.001, 25),
        10e3: (38.3e3, 25, 0.01, 200),
    }
    if not 0 <= delta_c <= 100 or bottom not in dividers:
        raise ValueError(
            "Use the fitted divider and 0 to 100 °C absolute temperature change"
        )
    lo, typ, hi = (1.183, 1.20, 1.223) if rising else (1.076, 1.09, 1.116)
    top, ppm, tol, bottom_ppm = dividers[bottom]
    t = 0.001 + ppm * 1e-6 * delta_c
    b = tol + bottom_ppm * 1e-6 * delta_c
    # Resistor values in Ω. Apply leakage at the sense input.
    values = [
        v * (1 + top * x / (bottom * y)) + leak * top * x
        for v, x, y, leak in product(
            (lo, hi), (1 - t, 1 + t), (1 - b, 1 + b), (-1e-7, 1e-7)
        )
    ]
    return min(values), typ * (1 + top / bottom), max(values)


def main():
    for ref in ("U910", "U911", "U912"):
        print(ref, "trip screen in A, ΔT = 60 K", *(f"{i:.5f}" for i in breaker(ref)))
    print("Trip estimates in V (low, nominal, high) for 60 °C from nominal")
    for bottom, label in [(499e3, "UV"), (187e3, "OV"), (10e3, "VBUS OV")]:
        for rising in (True, False):
            print(
                label,
                "rise" if rising else "fall",
                *(f"{v:.4f}" for v in limits(bottom, rising, 60)),
            )
    for contacts, switch in ((20.0, 28.2), (60.0, 45.0)):
        print(f"Contact pair {contacts:g} mΩ, switch {switch:g} mΩ, 3 A from emulators")
        print("BT1 V  BT2 V  I1 A   I2 A   IN1 V  IN2 V  BAT V  SYS V  Checks")
        for u, v in [
            (4.0, None),
            (None, 4.0),
            (4.0, 4.0),
            (4.0, 3.9),
            (4.0, 3.8),
            (3.8, 3.8),
            (3.65, 3.65),
        ]:
            r = estimate(*(Bay(w, contacts, switch) if w else None for w in (u, v)))
            cols = (u, v, *r.current, *r.sense, r.vbat, r.vsys)
            print(
                "  ".join(f"{z:.3f}" if z is not None else "    —" for z in cols),
                ", ".join(r.warnings),
            )


if __name__ == "__main__":
    main()
