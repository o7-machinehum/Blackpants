"""Tolerance checks for the D3-02 feedback dividers and reset chain.

Run with Python 3.10+. Assumes settled outputs, an unloaded TP904 and
the fitted order codes. This calculation excludes load steps, glitches,
detection latency, ageing and all parts outside the limits in power.md.
"""

import csv
from dataclasses import dataclass
from pathlib import Path
from itertools import product
from math import isfinite, sqrt


@dataclass(frozen=True)
class Range:
    low: float
    nominal: float
    high: float


@dataclass(frozen=True)
class Divider:
    """Feedback or monitor, in kΩ. Each arm is 0.1% unless specified."""

    top: float
    bottom: float
    leakage_na: float
    top_ppm: float = 25.0
    bottom_ppm: float = 25.0

    def bounds(self, reference: Range, delta_c: float) -> Range:
        """Evaluate all sign combinations including bias current into the pin."""
        if not isfinite(delta_c) or not 0 <= delta_c <= 100:
            raise ValueError("Use absolute temperature change from 25 °C, up to 100 °C")
        a = 0.001 + self.top_ppm * delta_c * 1e-6
        b = 0.001 + self.bottom_ppm * delta_c * 1e-6
        values = [
            threshold * (1 + high / low) + bias * high * 1e-6
            for threshold, high, low, bias in product(
                (reference.low, reference.high),
                (self.top * (1 - a), self.top * (1 + a)),
                (self.bottom * (1 - b), self.bottom * (1 + b)),
                (-self.leakage_na, self.leakage_na),
            )
        ]
        return Range(
            min(values), reference.nominal * (1 + self.top / self.bottom), max(values)
        )


# U302 runs forced PWM. U7 can enter PFM with the specified output capacitor bank.
PWM = Range(0.495, 0.500, 0.505)
PFM = Range(0.495, 0.500, 0.510)
DRAM = Divider(19.6 + 19.6, 22, 70)  # R314/R315 and R316
# R920 and R922 are 25 ppm/K. R921 is 10 ppm/K.
IO = Divider(56 + 56, 20, 70, bottom_ppm=10)
# TPS3779A drives the two inputs of U923 separately. R927 joins the
# open-drain AND output to U302 PG and U304 MR.
PL = Divider(16.5, 10, 15, top_ppm=10, bottom_ppm=10)  # R925 and R926
# R924 and R928. Include 100 nA U7 PG leakage plus the SENSE2 input.
SENSE = Divider(2.2, 19.6, 100 + 15)
FALL = Range(1.188 * 0.99, 1.188, 1.188 * 1.01)
RISE = Range(1.194 * 0.99, 1.194, 1.194 * 1.01)

# TPS389001QDSERQ1 with R334 and R335. Stack ±1% reference error and
# 0.325–0.825% hysteresis on release, even though TI also limits VITP.
# Allow the worst quoted SENSE current in either direction.
CLDO3 = Divider(19.6, 11.8, 100)
CLDO3_FALL = Range(1.15 * 0.99, 1.15, 1.15 * 1.01)
CLDO3_RISE = Range(
    CLDO3_FALL.low * 1.00325, CLDO3_FALL.nominal * 1.00575, CLDO3_FALL.high * 1.00825
)


def reset_levels(extra_sink_ua: float = 5.0) -> dict[str, float]:
    """Static margins in mV at the 1.65 V end of the shared BLDO2 rail.

    The TPS3779 outputs drive separate AUP inputs. The open-drain gate
    output shares MR with U302. Budget 5 mV each for supply and ground
    differences between the small devices, 10 mV for the converter ground.
    Extra sink current covers the unspecified MR load, probe and leakage.
    Negative margins identify conditions that need attention.
    """
    if not isfinite(extra_sink_ua) or extra_sink_ua < 0:
        raise ValueError("Enter a finite nonnegative sink current")
    minimum = 1650.0
    difference = 5.0
    # R331 at +1% initial and +200 ppm/K for 100 K. µA × kΩ gives mV.
    rmax = 47 * 1.03
    leakage = 0.75 + 0.10 + extra_sink_ua  # U923 IOZ, U302 PG, other
    return {
        "U923 input low": 0.30 * minimum - 250 - difference,
        "U923 input high": 0.8 * (minimum - difference) - difference - 0.7 * minimum,
        "U304 low from U923": 0.25 * minimum - 390 - difference,
        "U304 low from U302": 0.25 * minimum - 400 - 10,
        "U304 high": 0.30 * minimum - 2 * difference - rmax * leakage,
    }


def reset_delay_ms(delta_c: float, leakage_na: float = 50.0) -> Range:
    """C341 charge time from zero, plus the typical open-CT offset.

    C0G tolerance is 5% and drift is 30 ppm/K. Allow leakage in both
    directions. TI gives a typical time offset only. Verify on hardware.
    """
    if not isfinite(leakage_na) or not 0 <= leakage_na < 900:
        raise ValueError("Leakage must be below the minimum 900 nA CT current")
    if not isfinite(delta_c) or not 0 <= delta_c <= 100:
        raise ValueError("Use absolute temperature change from 25 °C, up to 100 °C")
    tolerance = 0.05 + delta_c * 30e-6
    leakage_ua = leakage_na / 1000
    return Range(
        15 * (1 - tolerance) * 1.17 / (1.35 + leakage_ua) + 0.025,
        15 * 1.23 / 1.15 + 0.025,
        15 * (1 + tolerance) * 1.29 / (0.90 - leakage_ua) + 0.025,
    )


# Conservative millivolt bounds on the 24 load cases per copper temperature.
# Values round upward and include a small allowance for divider ratio drift
# on the ground terms. See the per-case data in rail_offsets.csv.
# Each tuple is (feedback to worst load, sense trip to worst load,
# feedback to monitor), relative to local ground at each point.
LOSSES_MV = {70: (12.1, 5.9, 6.6), 85: (12.7, 6.2, 6.9), 105: (13.5, 6.6, 7.3)}


def margins(copper_c: int, delta_c: float) -> dict[str, float]:
    """Remaining DC margins in mV. Use no copper loss on the high side."""
    loss, trip, read = LOSSES_MV[copper_c]
    dram = DRAM.bounds(PWM, delta_c)
    fall = SENSE.bounds(FALL, delta_c)
    rise = SENSE.bounds(RISE, delta_c)
    return {
        "low rail at load": 1000 * (dram.low - 1.283) - loss,
        "high rail unloaded": 1000 * (1.450 - dram.high),
        "falling trip above load minimum": 1000 * (fall.low - 1.283) - trip,
        "rising trip below sensed minimum": 1000 * (dram.low - rise.high) - read,
    }


def io_margins() -> dict[str, float]:
    """Static trip/restart margins in mV for the 85 °C load cases.

    Load loss and the monitor error both include the local ground drop.
    The difference is the amount to subtract on a falling rail. These
    projections assume that the PMIC still meets its 10 mA accuracy.
    """
    with Path(__file__).with_name("ldo_offsets.csv").open() as f:
        rows = list(csv.DictReader(f))
    if len(rows) != 24 or len({tuple(r.values())[:4] for r in rows}) != len(rows):
        raise ValueError("Expected 24 different return conditions")
    out = {}
    for name, divider, fall, rise, load_min, supply_low in [
        ("cldo3", CLDO3, CLDO3_FALL, CLDO3_RISE, 2.97, 3.201),
        ("aldo3", PL, FALL, RISE, 3.07, 3.234),
    ]:
        lost = []
        read = []
        for row in rows:
            diff = float(row[name + "_diff_mV"])
            sense = float(row[name + "_sense_mV"])
            error = float(row[name + "_load_mV"])
            if (
                not all(map(isfinite, (diff, sense, error)))
                or abs(error - diff - sense) > 2e-6
            ):
                raise ValueError("Invalid monitor or load drop")
            lost.append(diff)
            read.append(sense)
        out[name.upper() + " falling at load"] = 1000 * (
            divider.bounds(fall, 65).low - load_min
        ) - max(lost)
        out[name.upper() + " rising at monitor"] = 1000 * (
            supply_low - divider.bounds(rise, 65).high
        ) - max(read)
    return out


@dataclass(frozen=True)
class Coil:
    ripple_a: float
    peak_a: float
    rms_a: float
    winding_mw: float


def winding(vin: float, vout: float, amps: float, uh: float, mhz: float) -> Coil:
    """Steady CCM approximation at measured L and frequency, TI equations 5–6.

    Resistance is 25 mΩ maximum at the catalog test point. The resulting loss omits
    temperature, switching loss and the AC components of magnetic loss.
    """
    if (
        not all(isfinite(x) and x > 0 for x in (vin, vout, amps, uh, mhz))
        or vin <= vout
    ):
        raise ValueError("A regulating buck needs Vin > Vout and positive values")
    ripple = vout * (1 - vout / vin) / (uh * mhz)
    if amps <= ripple / 2:
        raise ValueError("Outside positive continuous conduction")
    ms = amps**2 + ripple**2 / 12
    return Coil(ripple, amps + ripple / 2, sqrt(ms), 25 * ms)


def dram_load_a() -> float:
    with Path(__file__).with_name("rail_offsets.csv").open() as f:
        rows = list(csv.DictReader(f))
    loads = [float(r["dram_A"]) for r in rows]
    if len(loads) != 72 or not all(isfinite(a) and a > 0 for a in loads):
        raise ValueError("Expected 24 loads at each of three temperatures")
    return max(loads)


def main():
    for name, mv in reset_levels().items():
        print(f"{name:36s} {mv:+7.3f} mV")
    for name, vout, amps in [("L301", 1.450, dram_load_a()), ("L902", 3.247, 1.120025)]:
        for uh, mhz in [(0.47, 2), (0.329, 2), (0.329, 1.6), (0.22372, 2)]:
            coil = winding(4.5, vout, amps, uh, mhz)
            print(
                f"{name} {uh} µH at {mhz} MHz, ripple {coil.ripple_a:.3f} A, "
                f"peak {coil.peak_a:.3f} A, RMS {coil.rms_a:.3f} A, "
                f"DC winding term {coil.winding_mw:.1f} mW"
            )
    s = winding(4.5, 1.45, dram_load_a(), 0.22372, 1.6)
    print(f"L301 additional stress case, margin to 5 A {5 - s.peak_a:.3f} A")

    for temp in (70, 85, 105):
        delta = max(temp - 25, 65)  # include the cold sensitivity case at -40 °C
        print(f"Copper {temp} °C, resistor temperature offset ±{delta} °C")
        for name, divider, ref in [
            ("DRAM", DRAM, PWM),
            ("I/O PWM", IO, PWM),
            ("I/O PFM", IO, PFM),
            ("CLDO3 fall", CLDO3, CLDO3_FALL),
            ("CLDO3 rise", CLDO3, CLDO3_RISE),
            ("PL fall", PL, FALL),
            ("PL rise", PL, RISE),
            ("DRAM fall", SENSE, FALL),
            ("DRAM rise", SENSE, RISE),
        ]:
            r = divider.bounds(ref, delta)
            print(f"  {name:10s} {r.low:.5f} / {r.nominal:.5f} / {r.high:.5f} V")
        delay = reset_delay_ms(delta)
        print(
            f"  C341 delay {delay.low:.3f} / {delay.nominal:.3f} / {delay.high:.3f} ms"
        )
        for name, mv in margins(temp, delta).items():
            print(f"  {name:36s} {mv:+7.3f} mV")
        if temp == 85:
            for name, mv in io_margins().items():
                print(f"  {name:36s} {mv:+7.3f} mV")


if __name__ == "__main__":
    main()
