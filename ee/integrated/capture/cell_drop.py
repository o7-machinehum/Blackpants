"""Steady discharge estimates for D3-01 with cell emulators, no USB.

Treat the two switches as already on with fixed on-resistance and no
reverse current. Run both single-source cases as well. Linear ORing,
current limiting, UVLO and the actual switch state must be checked on
the bench. See power.md. Units are V, A, mΩ, mV and mW.
"""

from dataclasses import dataclass
from itertools import product
from math import isfinite
from typing import Optional


# DC extraction at 70 °C. Rows are sensed paths. Columns are the bay
# injecting 1 A. Return potential is measured relative to U501.53.
FEED = ((7.197549659, 4.356890073), (4.356890073, 7.009248007))  # OUT to U501.41/42
RETURN = ((1.034512429, 0.70673455), (0.70673455, 0.900890812))  # BT1.2, BT2.2
GROUND = ((0.752827793, 0.642947259), (0.572832599, 0.540031569))  # U911.8, U912.8
# Potential at the two returns and switch grounds for 1 A distributed
# across downstream loads with U501.53 as the return.
LOAD = (0.557835772, 0.547908416, 0.566635085, 0.591036267)
BRANCH = ((2.786031457, 0.932774018, 5.410339743), (0.627518505, 1.0103034, 5.215594451))
SHUNT = 27.0
LIMIT_LOW = 3334.0 / 1010.0 * 0.9  # 1 kΩ +1% and –10% threshold screen
TARGET = 3.3 + 0.2  # check 3.3 V LDO headroom before adding load steps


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
        if current[i] >= LIMIT_LOW:
            flags.append(f"BT{i + 1} may limit")
        if sense[i] <= limits(499e3, False, 60)[2]:
            flags.append(f"BT{i + 1} may turn off")
    vsys = min(bus) - batfet * amps / 1000
    if vsys < TARGET:
        flags.append("check LDO dropout")
    return Result(current, tuple(sense), min(bus), vsys, tuple(flags))


def limits(bottom, rising, delta_c=0):
    """TPS259470 divider trip range for ±100 nA, plus resistor tolerance."""
    if not 0 <= delta_c <= 100 or bottom not in (499e3, 374e3):
        raise ValueError(
            "Use the fitted divider and 0 to 100 °C absolute temperature change"
        )
    lo, typ, hi = (1.183, 1.20, 1.223) if rising else (1.076, 1.09, 1.116)
    t = 0.001 + 50e-6 * delta_c
    b = 0.001 + (25e-6 if bottom == 499e3 else 50e-6) * delta_c
    # Resistor values in Ω. Apply leakage at the sense input.
    values = [
        v * (1 + 1e6 * x / (bottom * y)) + leak * 1e6 * x
        for v, x, y, leak in product(
            (lo, hi), (1 - t, 1 + t), (1 - b, 1 + b), (-1e-7, 1e-7)
        )
    ]
    return min(values), typ * (1 + 1e6 / bottom), max(values)


def main():
    print("Trip estimates in V (low, nominal, high) for 60 °C from nominal")
    for bottom, label in [(499e3, "UV"), (374e3, "OV")]:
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
