"""D3-01, sheet 28. Voltage at the switch input for a settled charge decision.

All quantities are SI. See charge-sense.md for assumptions and exclusions.
Treat each channel independently. A valid comparator voltage alone cannot
establish polarity protection, cell presence, charge safety or temperature.
"""

from dataclasses import dataclass
from itertools import product
from math import log

TOP = 140_000
BOTTOM = 20_000
BIAS = 140_000
RESISTOR = 0.005  # 0.1% initial, plus a 0.4% allowance for drift
INPUT = 50e-9  # aggregate error current at the shared comparator input
VDD_MIN = 1.8
VDD_MAX = 5.5


@dataclass(frozen=True)
class Window:
    low: float
    nominal: float
    high: float


def span(nominal, tolerance=RESISTOR):
    return nominal * (1 - tolerance), nominal * (1 + tolerance)


def crossing(rising):
    """Voltage at TAP required by a TPS3700 threshold, with signed input bias."""
    trip = Window(0.396, 0.400, 0.404) if rising else Window(0.387, 0.3945, 0.400)
    corners = [
        ref * (1 + top / bottom) + current * top
        for top, bottom, ref, current in product(
            span(TOP), span(BOTTOM), (trip.low, trip.high), (-INPUT, INPUT)
        )
    ]
    return Window(min(corners), trip.nominal * (1 + TOP / BOTTOM), max(corners))


def bias_only():
    """Largest LEVEL voltage from the weak forward bias alone.

    Ignore diode forward loss and allow a sourcing comparator bias. The
    terminal side of the switch must supply no current in this calculation.
    """
    return max(
        (VDD_MAX / series + INPUT) / (1 / series + 1 / bottom)
        for top, bias, bottom in product(span(TOP), span(BIAS), span(BOTTOM))
        for series in (top + bias,)
    )


def bias_reserve():
    """Current remaining at TAP = 0 with pessimistic bias and leakage."""
    forward = 0.90
    drain = 5e-6
    gate = 100e-9
    return (VDD_MIN - forward) / max(span(BIAS)) - drain - gate - INPUT


def inhibit_high():
    """CE with OUTB released. Use 2 MΩ for the charger input pull-down."""
    pull_up = max(span(10_000, 0.025))
    pull_down = min(span(30_000, 0.025))
    return (2.8 / pull_up - 300e-9) / (1 / pull_up + 1 / pull_down + 1 / 2e6)


def inhibit_low_pull():
    """Worst external sourcing current and assumed sink capability at CE low."""
    return VDD_MAX / min(span(10_000, 0.025)), 3e-3, 0.250


def settle():
    """Time for LEVEL to fall to the low threshold for a 4.2 to 0 V tap step."""
    top, bottom = max(span(TOP)), max(span(BOTTOM))
    tau = 1.25e-9 / (1 / top + 1 / bottom)
    initial = 4.2 / (1 + min(span(TOP)) / bottom) + INPUT / (1 / top + 1 / bottom)
    final = INPUT / (1 / top + 1 / bottom)
    return tau * log((initial - final) / (0.387 - final))


def main():
    for label, rising in [("Rise", True), ("Fall", False)]:
        w = crossing(rising)
        print(f"{label} at TAP  {w.low:.5f}  {w.nominal:.5f}  {w.high:.5f} V")
    print(f"LEVEL from bias alone  {bias_only():.6f} V maximum")
    print(f"Bias current reserve at zero  {1e6 * bias_reserve():.4f} µA")
    print(f"Inhibit high at 2.8 V supply  {inhibit_high():.5f} V")
    print(f"Ideal falling step through RC only  {1e6 * settle():.3f} µs")


if __name__ == "__main__":
    main()
