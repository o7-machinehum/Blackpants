# D3-01 display and backlight

**Confirm clock polarity and the power sequence with Zhunyi before release.**
Use the Z34017-P20-771S-Y1 preliminary specification V1.0, FPC version
Z34017-P20 V2. Its page 4 signal names and page 5 drawing put CLP on
tail pad 14 and CLN on 15. The two polarity descriptions on page 4
say the reverse. The [circuit](review.pdf#page=22) follows the signal
names and drawing. Obtain a corrected pinout for the actual lot. Check
pad numbering on the unfolded flex and after insertion.

## Map the tail

J801 is an FH12-20S-0.5SH(55). The panel contacts face the board.
Tail number equals 21 minus J801 number. See the [fold and mechanical
study](../../../mech/dual-18650/README.md).

| J801 | Panel | Function | Board connection |
| --- | --- | --- | --- |
| 1, 2, 5, 8, 11 | 20, 19, 16, 13, 10 | Ground | GND |
| 3, 4 | 18, 17 | D0−, D0+ | U201 B24, A24 |
| 6, 7 | 15, 14 | CK−, CK+ | U201 B26, A26 |
| 9, 10 | 12, 11 | D1−, D1+ | U201 B25, A25 |
| 12 | 9 | Reset | PB7 → U802 A1 → B1Y |
| 13 | 8 | Tearing effect | U802 B2 → A2Y → PB6 |
| 14, 15 | 7, 6 | IOVCC, VCI | VCC_LCD at 3.0 V |
| 16, 18, 20 | 5, 3, 1 | Unused | Leave open |
| 17, 19 | 4, 2 | LEDA, LEDK | U801 boost output and feedback |

The [PCB pairs](../layout/pairs.csv) cross the board once between
the BGA on the back and the connector on the front. They do not pass
through U802. Inspect the return paths and measure the complete link
with its flex attached. Recheck D0 bidirectional low-power operation
if the panel initialization reads any registers.

## Power limits

The panel specifies 2.5–3.3 V for VCI on its interface page and up
to 3.6 V in the electrical table. Use the tighter limit. IOVCC permits
1.65–3.3 V. The [Sitronix ST7701SN listing](https://www.sitronix.com.tw/tw/products-service/aiot-device-ddi/)
also limits VDDI to 3.3 V. A 3.3 V ±3% supply can reach 3.399 V.
A common 3.0 V ±3% rail gives 2.91–3.09 V under the
[AXP717C](../../../docs/a523/pmu_xpowers/AXP717C_Datasheet_V1.1_en.pdf)
accuracy test at 10 mA. Verify startup overshoot, ground offsets and
load regulation at J801. Keep IOVCC at or below VCI.

VCC_LCD runs on In2 for most of the distance from U501 to U802.
The long section uses 0.88 mm of width on 15.24 µm copper to keep
VSYS on In4 continuous. From the via beside C804 the supply runs
on the rear to a second via just above J801 pins 14 and 15. C401 and
C402 share the short rear feed and each has a ground via. Their supply
pad centres are 1.69 mm and 2.55 mm from the centre of pin 15 in plan.
The combined trace length on VCC_LCD is 39.77 mm across all branches.

A resistive model at 85 °C with 18 µm via
plating and a 0.075 mm mesh gave 6.38 mV maximum supply-path loss
for 100 mA split between pins 14 and 15 plus 1 mA at U802.
Including the ground offsets in the [24 load cases](ldo_offsets.csv)
raises the largest estimated drop to 9.19 mV. These estimates exclude
load transients. The panel data leaves operating current
unspecified. Obtain limits and measure the actual VCI and IOVCC currents.
Check the [bypass assumptions](bypass.md), CLDO4 dissipation and system
headroom with the display active.

U802 is a [TXU0202DCUR](https://www.ti.com/lit/ds/symlink/txu0202.pdf).
The A port runs from the processor's 3.3 V rail. The B port and OE
share VCC_LCD. R803 holds the host reset request low. R804 holds
the panel reset low when the translator is off. Check the transition
through partial power, power removal and reboot.

## First article

1. Use a current-limited bench setup with the cell bays empty. Check
   factory defaults before attaching the flex. At startup CLDO4 must
   stay off. Select code 25 in U501 register 0x9E bits 4–0. Use the
   [preflight](power.md) with register 0x91 bit 3 clear. Preserve other
   register fields. Confirm PB7 is low, PB6 is an input, PB8 is low
   and the DSI interface does not drive the unpowered panel.
2. With power removed, insert and secure the flex. Repeat the checks.
   Enable CLDO4 with bit 3 of 0x91. Check the rail and reset level
   before sending data. Scope both sides of U802 during a cold start
   and a warm reboot.
3. Obtain a production initialization sequence for this exact tail.
   The supplied QV034Z6Q-N40 sample uses separate fixture rails and
   a boost command. It uses 100 ms reset low and 200 ms after release,
   then 200 ms between sleep-out and display-on, with 50 ms after
   display-on. It references different hardware. Confirm these waits,
   register values and panel biases on the common supply. The ST7701S
   V1.4 manual describes a related controller. Verify all timing against
   the actual ST7701SN-G5-1.
4. Check stable video on both lanes and TE transitions at PB6 before
   ramping PB8. Measure current with the actual string. The panel gives
   16.8–19.8 V at 40 mA typical. R802 (5.36 Ω, 1%) sets about 37.3 mA
   at 200 mV. The [AP3036B feedback table](https://www.diodes.com/datasheet/download/AP3036B.pdf#page=4)
   gives 188–212 mV for a 20 mA four-LED test. A 212 mV estimate at
   the low resistance limit yields 39.95 mA. Confirm the maximum current,
   ripple and temperature with this longer string.
5. Disable the backlight, request display-off and sleep, observe the
   panel shutdown delays, quiesce DSI and hold reset low before removing
   VCC_LCD. Verify no backfeed on the unpowered connector or USB rail.
