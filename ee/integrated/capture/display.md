# W395HDC001-A display and keyboard lighting · D3-02

[Sheet 16](review.pdf#page=16) shows the processor interface and
[sheet 22](review.pdf#page=22) shows the connector, reset and backlight.
See the [mounting section](../../../mech/dual-18650/D3-02/README.md#screen-fold-and-connector)
before attaching a panel.

**Hold the build pending the seller’s drawing and sample.** The
[Fengxiao catalogue, page 4](https://lcddisplay.co/wp-content/uploads/2024/05/Fengxiao-production.pdf#page=4)
lists a 3.95 inch, 720 × 720 MIPI module with 30 contacts, an ST7703
controller, a 71.93 mm square image and a 74.83 × 78.98 × 2.10 mm
outline. The [WHY2025 parts list](https://wiki.why2025.org/Badge)
links this number to the [requested listing](https://www.alibaba.com/product-detail/4-Inch-3-95-Square-LCD_1600816725949.html).
The catalogue supplies dimensions. The [reference carrier display sheet](https://gitlab.com/why2025/team-badge/Hardware/-/blob/main/Carrier/pdf/badgeCarrierCard.pdf#page=6)
supplies the wiring hypothesis. Neither establishes the supplied flex
revision, physical contact orientation, rail tolerances or LED rating.
Ask for the numbered drawing, power-up and shutdown sequence, panel
commands, timing, maximum current and backlight string specification.

DS801 marks the **image centre**, X 75.000 and KiCad Y 71.500.
The metal tray is centred at X 77.075, Y 71.500. The assumed left inset
of 1.450 mm follows the reference footprint with the flex on the right.
Enter the measured offsets in the [window check](../../../mech/dual-18650/D3-02/window.html)
and verify the perimeter with the cover installed.

## Connector and cable

J801 is a front-mounted [JUSHUO AFC07-S30ECA-00](https://jlcpcb.com/partdetail/JUSHUO-AFC07_S30ECA00/C262645)
with **upper** contacts at 0.50 mm pitch. The model assumes fingers facing
away from the PCB, a 0.30 mm stiffened tip, insertion from the right and
pin 1 at the larger KiCad Y coordinate. The reference carrier uses a
rear-mounted lower-contact J9 and passes its tail through a slot.
The modelled fold on Blackpants reverses that connector numbering.
The correspondence below is between board pads. Check the actual
panel contact numbers on the loose cable and again after folding.

| J801 | Reference J9 | Function | Destination |
| --- | --- | --- | --- |
| 1, 2 | 30, 29 | LED return | U801.3 and R802.1 |
| 3 | 28 | LED anode | D801.1, U801.5, C802.1 |
| 4–10 | 27–21 | Ground | GND |
| 11, 12 | 20, 19 | CK+, CK− | U201 A26, B26 |
| 13 | 18 | Ground | GND |
| 14, 15 | 17, 16 | D1+, D1− | U201 A25, B25 |
| 16 | 15 | Ground | GND |
| 17, 18 | 14, 13 | D0+, D0− | U201 A24, B24 |
| 19 | 12 | Ground | GND |
| 20 | 11 | Reset, active low | PB7 through U802.2 → U802.4 |
| 21 | 10 | Unused | Open |
| 22 | 9 | VDDI_LCD, logic | U501.24 CLDO2, 1.8 V |
| 23 | 8 | VCC_LCD, panel | U501.27 CLDO4, 3.3 V |
| 24 | 7 | Ground | GND |
| 25–29 | 6–2 | Unused | Open |
| 30 | 1 | Ground | GND |

The mounting tabs are grounded. [The netlist test](design_checks.py)
checks all 30 assignments. Verify continuity from a test tail to the
board pads with all power removed. Check the LED anode and cathodes
against the vendor drawing before any electrical test. The model checks
finger positions at the connector. It assumes flex length, radius,
stiffener and exposure. See [panel](../step/W395HDC001-A.step) and
[connector](../step/JUSHUO-AFC07-S30ECA-00.step).

## DSI and reset

The rear A523 drives the six front connector pads directly. One through
via per conductor changes sides. The [plotted lengths](../layout/pairs.csv)
include 1.534 mm of barrel per leg. CK and D1 measure 34.807 mm each,
D0 measures 37.682 mm. Each pair matches within 0.001 mm. The largest
difference between pairs is 2.876 mm. The [breakout review](../layout/README.md#display-breakout)
covers the close D1− to CK+ spacing at the processor. Verify impedance,
the return transfers, D0 low-power turnaround and the complete channel
with its connector and flex.

U802 is a [SN74LVC1G34](https://www.ti.com/lit/ds/symlink/sn74lvc1g34.pdf)
non-inverting buffer powered from the logic rail. R803 and R804 are
10 kΩ pull-downs. PB7 at K27 holds the panel in reset when low.
PB6 at J29 is unused. This panel mapping provides no tearing-effect
signal. PB8 at K28 controls the LED driver, with R801 holding it low.

## Panel supplies

U501.25 takes VSYS. CLDO2 also controls DCDCEN on U501.40, which has no
external load. Read the factory state before attaching the display.
The [AXP717C data sheet](../../../docs/a523/pmu_xpowers/AXP717C_Datasheet_V1.1_en.pdf)
specifies 200 mV dropout at 3.3 V and gives the ±3% accuracy figure for
a 10 mA load. At that accuracy alone the nominal 3.3 V setting spans
3.201–3.399 V and 1.8 V spans 1.746–1.854 V. Establish whether these
ranges are acceptable for the actual module. Allow headroom above
3.50 V at CLDOIN under load, including transients and temperature.
Measure before choosing a battery discharge threshold.

| Supply | Bypass parts | Static test | Loss including local ground |
| --- | --- | --- | --- |
| VDDI_LCD | C532, C803 at the buffer, C804 at J801 | 20 mA at J801.22, 1 mA at U802.5 | ≤5.4 mV at either load |
| VCC_LCD | C534, C401 and C402 | 100 mA at J801.23 | ≤10.9 mV |

The [24 ground cases](ldo_offsets.csv) and [calculation](ldo_drop.py)
use 85 °C copper and 18 µm barrels. The [widened In2 feed](../layout/display-supply.svg)
loses about 8.03 mV on the positive path alone. C804 has a 1.60 mm
connection to pin 22. C401 and C402 reach pin 23 in 1.70 and 2.68 mm.
See the [measured approaches](../layout/bypass-paths.csv). The load
allocations need validation. The calculation omits connector and flex
resistance, regulator error, ripple and transients.

## Boost drivers

Both channels use the [AP3032](../../../docs/AP3032.pdf), a 6.8 µH
MNR4018T6R8MT, and a 40 V 1N5819WS. Pin 5 senses the boost output
directly. The 27 V overvoltage figure is typical. Keep a suitably rated
probe on that node during initial tests. Verify switch peaks and ringing
against all component limits. A boost stage can feed the output through
its diode when disabled. Remove power and confirm discharge before
unlatching either cable or servicing the lighting.

| Channel | Enable | Sense | Calculated total at full drive |
| --- | --- | --- | --- |
| U801 panel | PB8 | R802, 5.62 Ω ±1% | 35.59 mA nominal, 38.21 mA upper estimate |
| U15 keyboard | U1.39 | R23, 10 Ω ±1% | 20.00 mA nominal, 21.52 mA upper estimate |

The upper estimates use 212 mV feedback, minimum resistance and an
additional 100 µA of bias. The reference carrier labels the panel
40 mA at 13 V, yet its 2.4 Ω setting implies roughly 83 mA at 200 mV.
Do not copy that resistor or infer a panel rating from the annotation.
Confirm whether the two cathodes share a string or require individual
regulation. Check each of the two keyboard strings D15–D18 and D19–D22
separately for current imbalance at temperature. They share R23.
Use [LTW-010DCG-PM-HP8](https://jlcpcb.com/partdetail/LiteOn-LTW_010DCG_PMHP8/C5175309)
from one bin. Verify pad 1 cathode, optical direction, keymat brightness,
forward voltage spread and the temperature of each string at full drive.
The 2.8–3.2 V specification is at 20 mA per LED. With equal sharing,
this circuit supplies approximately 10 mA per string.
The AP3032 application note recommends PWM above 25 kHz for acoustic
reasons. Check minimum pulse width, low-duty cycling and startup on the
bench. C802 and C44 use 2.2 µF, 50 V X7R 1206 to retain capacitance at
boost voltage. See [capacitor estimates](bypass.md).

## First article

1. Start with empty cell bays, current limiting, a disconnected display
   and both LED drivers disabled. Follow [PMIC preflight](power.md).
   Verify CLDO2 and CLDO4 disabled from power-on, including OTP and
   brownout. At register 0x91 the low five bits should read 0x15 in
   preflight. Check 0x9C bits 4–0 for code 13 and 0x9E bits 4–0 for
   code 28. The [readback helper](pmic_readback.h) writes nothing.
2. Confirm PB7 and PB8 low, PB6 an input and DSI quiescent. Check both
   outputs unloaded and with dummy loads. Verify order, ramp, settling,
   overshoot and shutdown at the connector. Use the vendor sequence for
   bits 1 and 3 of 0x91. Preserve unrelated bits. Check U802.4 through
   partial power. Test the LED regulator on an appropriate dummy load.
3. Turn off, discharge and connect the approved sample. Repeat the rail
   checks. Use the panel vendor’s reset timing and command set. The
   [badge driver](https://gitlab.com/why2025/team-badge/firmware/-/blob/a548d825a3295432d374939607feb552eb505210/badgevms/drivers/st7703.c)
   drives an inverting MOSFET at its reset output. Its active-high GPIO
   setting would reverse the required polarity on this board. Scope
   pin 20 and verify a low pulse followed by a high level.
4. The badge firmware distinguishes [blue and black flex borders](https://gitlab.com/why2025/team-badge/firmware/-/blob/a548d825a3295432d374939607feb552eb505210/badgevms/Kconfig.projbuild)
   and uses [two timing and command tables](https://gitlab.com/why2025/team-badge/firmware/-/blob/a548d825a3295432d374939607feb552eb505210/badgevms/drivers/st7703.h).
   The listed clocks and totals give 58 MHz / (900 × 766) ≈ 84.13 Hz
   and 47 MHz / (1006 × 764) ≈ 61.15 Hz, despite similar macro names.
   Verify the actual clock, porches, lane rate and colour order with the
   seller. Neither profile has been qualified on A523.
5. Load the [720 × 720 test image](panel-720.png) without scaling.
   Apply a low validated backlight duty only with the panel initialized.
   Verify the one-pixel outline on all sides, top marker, bars, gradients,
   and horizontal, vertical and checkerboard gratings. Check cold boot,
   warm reset, low-power transitions, shutdown and mechanical alignment
   before bonding. Measure the light output and current of both channels.

Generate lossless preview images and unpadded framebuffers from this folder
with Python 3.10+, Pillow and the DejaVu fonts. RGB888 is 2,160 bytes per
row. RGB565 is 1,440 bytes per row with red in bits 15–11. LE and BE
specify the byte order in memory. Configure the panel pixel format and
RGB/BGR order separately.

```sh
for fmt in RGB888 RGB565LE RGB565BE; do
  python3 -B panel_pattern.py "/tmp/$fmt.png" --format "$fmt" --raw "/tmp/$fmt.raw"
done
python3 -B -m unittest test_panel_pattern
```
