# D3-02 Wi-Fi and Bluetooth

U701 is a Quectel FCS950RACMD. Use [sheet 24](review.pdf#page=24)
with [the A523 pins](review.pdf#page=20) and [U7](review.pdf#page=21).
The board uses a 12 mm square module with 44 perimeter lands on
0.9 mm pitch. The lands measure 1.875 × 0.50 mm. There is no centre
paste deposit. Confirm the suffix, hardware version, orientation,
firmware and radio approvals for the purchased lot.

The engineering build uses **3.3 V I/O throughout**. Start at the
enumeration clock, then try 25 MHz and finally 50 MHz after measuring
the eye and timing. Keep 1.8 V signalling and UHS switching disabled.
Check power and enable timing against figure 4 of the
[Quectel hardware design][power] before driving the module.

| A523 | U701 | Action |
| --- | --- | --- |
| PG0–PG5 | 17, 16, 18, 19, 14, 15 | SDC1 clock, command, D0 through D3. Set the bus to four bits after identification. |
| PG6 TX, PG7 RX | 43 RX, 42 TX | UART1 carries Bluetooth traffic. Verify chip ID, firmware download, data rate and baud change. |
| PG8 RTS, PG9 CTS | 44 CTS, 41 RTS | Use hardware flow control. R719 links the module RTS output to the host CTS input. |
| PH0, PH1 | 12, 13 | WLAN enable and host wake. R716 holds enable low at start. Check wake polarity and interrupt mapping. |
| PH2, PH3, PH4 | 34, 6, 7 | BT_RESET_N drives active-high BT_EN. R717 keeps Bluetooth off at reset. PH3 wakes the module, PH4 wakes the host. Check R718 and R715 against the firmware sleep states. |
| No connection | 24, 25–28, reserved pins | Leave the optional 32.768 kHz input and PCM open. Measure suspend and wake current. |

Identify the actual SDIO and UART devices on the first unit before
selecting drivers and regional configuration. Exercise simultaneous
Wi-Fi transfer, Bluetooth traffic, host wake and repeated sleep cycles.

## SDIO geometry

[The X2 check](../layout/verify_sdio.py) follows the traces, both
plated transitions and the resistor lands. [Individual paths](../layout/sdio.csv)
include the nominal module lengths from [Quectel table 8][sdio].

| Item | CAD or model result | Design check |
| --- | --- | --- |
| Carrier path | 26.833–26.983 mm | Below 52.5 mm. Includes 1.534 mm of vertical travel and the 0.64 mm pad span of R208 on CLK. |
| Including module | 37.753 mm each, rounded | Below 63.5 mm and within the 2.5 mm length budget. Module manufacturing spread is unknown. |
| Transitions | Two through vias per line | Front to In2 and In2 to rear. Inactive barrel sections remain, about 1.316 and 0.218 mm respectively. |
| Parallel spacing | In2 minimum 0.226 mm at 0.110 mm width | Checked edge to edge against twice the local width. Rear traces narrow in the BGA. The closest trace to a neighbouring ball land has only 0.077 mm clearance. Confirm the 3 mil process. |
| Impedance | 48.6 Ω on In2, 50.6 Ω on the surfaces | [Cross sections](../layout/impedance.csv) without side ground. Target 45–55 Ω. The 0.0762 mm escapes reach an estimated **58.8 Ω** for 0.94–2.28 mm per line. Verify the discontinuities. |
| Propagation | 242.2–245.5 ps, spread about 3.4 ps | Assumes 6.3 ps/mm in the module. Excludes drivers, receiver thresholds, resistor delay and via discontinuities. |
| Track capacitance | 3.28–3.39 pF | Check the 15 pF budget with pads, vias, package and actual devices added. |

The long sections run on In2. The check projects each full trace width
onto In1 and the In3 ground region, allowing 0.425 mm around each via
centre. It checks continuous guard copper 0.26 mm either side of the
clock centreline outside those disks. The nearest ground vias are
0.57–1.16 mm from the signal vias. Inspect plane changes on the
actual fabrication stack.

R710–R714 and R721 pull all six lines up through 2.2 kΩ. Each signal
crosses its pull-up land directly. R208 provides 33 Ω at the host clock
source. Quectel suggests pads for 0 Ω links and optional 5.6 pF shunts
at the radio end. These are omitted on D3-02. Check overshoot and
settling at both ends and data setup and hold in both directions.
If margins require more damping, revisit the layout before release.

## Antenna

From U701.2 the signal crosses C701.1, R720, C702.1 and D701.1 in
order to J701.1. J701 is a [BAT Wireless BWSMA-KWE-Z001](https://www.lcsc.com/product-detail/C496551.html)
on the rear. The centre hole is 1.40 mm and the four ground holes
are 1.60 mm on a 5.10 mm square. Fit R720 at 0 Ω. Leave the three shunt positions
empty on the first article. The SMA launch needs separate qualification
from the miniature connector illustrated in [Quectel's RF guide][rf].
Confirm TVS capacitance below 0.05 pF and ESD performance before
fitting D701. Until then the exposed antenna port lacks that protection.

The [artwork test](../layout/test_planes.py) measures 11.161 mm of
0.105 mm front copper plus the 1.02 mm link span. Two 45° turns
connect the straight sections. There is no signal via. The ground
pour meets the adjacent module lands without spokes. The minimum
ground via to track gap is 0.498 mm, above 2 × 0.105 mm. The closest
front ground copper lies 0.151 mm from the track. Ground planes In1
and In6 clear the SMA centre by 0.8505 mm in radius. The straight line
model gives 49.85 Ω with side ground at 0.15 mm and 51.63 Ω without it.

Check the assembled launch with a calibrated VNA, including the pads,
connector pin, cable, enclosure and final antenna. Tune C701, R720 and
C702 from measurements at 2.4 and 5 GHz. Verify radiated performance,
ESD, coexistence and applicable antenna limits. The nominal module
body and nearby connectors need [rework access][access]. Check C707,
the J701 tails and antenna torque with the actual rear cover installed.

## Supply checks

U701.9 takes VCC_WIFI through L701. Its pin name VBAT refers to the
**filtered 3.3 V rail**. C703, C704, C707 and C708 provide 22 µF,
100 nF, 10 pF and 33 pF nominal. D702 clamps that supply. U701.22
takes +3V3 directly with C705 and C706. [Quectel table 7][pins]
requires supply capacity of at least 0.6 A and 0.2 A respectively.
See the [capacitor estimates](bypass.md) for voltage bias.

U7 uses 56 kΩ each at R920 and R922 above 20 kΩ at R921. The
132 kΩ total is below the 200–600 kΩ suggested for light-load
efficiency in [TI section 8.2.2.2][ti]. This trades 25 µA of
continuous divider current for a smaller bias error. At 70 nA the
nominal upper arm contributes 7.84 mV. With resistor tolerance,
a 65 °C drift allowance and the PWM/PFM reference limits, the
[calculated range](rail_limits.py) at the divider is 3.247–3.386 V
while regulating.

[The copper estimates](radio_offsets.csv) use a 1.12 A peripheral
case plus feedback current. The radio accounts for 0.8 A, U3 for
0.16 A per the [hub loading check][hub], U1 for 0.05 A, PE and PG
for 0.10 A and pull-ups for 0.01 A. These are test allocations.
The DC model uses 85 °C copper, 18 µm barrel plating and 12 return
cases with different termination and source locations. The positive
meshes use 0.075 mm spacing. The shared ground mesh uses 0.36 mm.
The figures refer to the 12 operating cases in the linked extraction.
The [model](carrier_drop.py) includes the shift at the feedback
network, the +3V3 feed to L701 and the VCC_WIFI feed to the module.

The largest calculated board drop at U701.9 is 17.616 mV excluding
bead resistance. At 0.6 A, [50 mΩ][bead] takes 30 mV more, leaving
about 3.200 V at the low corner. A 100 mΩ stress case leaves about 3.170 V.
The minimum module input is 3.0 V. Neither result includes load steps
or loss of U7 regulation. Scope both module supplies relative to their
local ground at startup and under simultaneous transmit, hub, display
and memory loads. Follow the [power procedure](power.md) down to the
input cutoff with cell emulators. Check enable timing, ripple, bead
heating, local temperature and shutdown before approving the rail.

[pins]: https://fccid.io/m/b5c765265ab8a6785c93ef6564117e8478ffbe058e5235c70bbcdfe39284f045.pdf#page=17
[power]: https://fccid.io/m/b5c765265ab8a6785c93ef6564117e8478ffbe058e5235c70bbcdfe39284f045.pdf#page=20
[sdio]: https://fccid.io/m/b5c765265ab8a6785c93ef6564117e8478ffbe058e5235c70bbcdfe39284f045.pdf#page=23
[rf]: https://fccid.io/m/b5c765265ab8a6785c93ef6564117e8478ffbe058e5235c70bbcdfe39284f045.pdf#page=27
[access]: https://fccid.io/m/b5c765265ab8a6785c93ef6564117e8478ffbe058e5235c70bbcdfe39284f045.pdf#page=40
[ti]: https://www.ti.com/lit/ds/symlink/tps628304.pdf
[bead]: https://www.digikey.com/en/products/detail/murata-electronics/BLM18PG121SN1D/584248
[hub]: https://ww1.microchip.com/downloads/aemDocuments/documents/UNG/ProductDocuments/DataSheets/USB251xB-xBi-Data-Sheet-DS00001692D.pdf#page=41
