# D3-02 capacitors and buck inductors

Use the actual [order codes](../assembly/bom.csv). The local DRAM buck
output group screens at **18.14 µF** against 12 µF required. The
3.3 V buck output screens at **19.46 µF** against 15 µF for the PFM
accuracy specification. C323 and C920 both bypass VSYS. Each gives
an estimated 8.00 µF at 4.5 V against the 3 µF effective input minimum.
Do not substitute a capacitor based only on its marked value.

## Method

Matched the indicated groups to the schematic pin export and fitted MPN.
Typical capacitance uses linear interpolation on Samsung's 25 °C
DC bias characteristic for the exact series. For the low estimate,
multiply by one minus the initial tolerance and then by 0.85 as a
temperature sensitivity case. All columns after bias are in µF.
A dash indicates no numerical limit applied here. The stated voltages
are calculation cases. Use the operating limits in the circuit data
sheets for actual testing.

This screen omits aging, AC measurement amplitude, lot variation, ESR,
ESL and interconnect impedance. The three factors can interact.
Verify the actual loaded rail, effective capacitance and loop response
on a first article. An exact part number can still require a lot check.

| Local group | Designators | Bias V | Nominal | Typical | Low estimate | Target | Part |
| --- | --- | ---: | ---: | ---: | ---: | ---: | --- |
| U302 input | C323 | 4.5 | 22 | 11.77 | 8.00 | 3 | [1](#parts) |
| U302 output | C310, C324, C325 | 1.45 | 30 | 23.71 | 18.14 | 12 | [2](#parts) |
| U303 VLDOIN | C326, C327 | 1.45 | 20 | 15.81 | 12.09 | 10 | [2](#parts) |
| U303 VDD | C328 | 4.5 | 4.7 | 1.21 | 0.92 | 0.1 | [3](#parts) |
| U303 VTT | C329, C330 | 0.725 | 44 | 42.30 | 28.76 | 10 | [4](#parts) |
| U303 VTTREF | C333 | 0.725 | 0.47 | 0.46 | 0.35 | 0.22–1 | [5](#parts) |
| U901 input | C910 | 4.5 | 22 | 11.77 | 8.00 | — | [1](#parts) |
| U901 output | C912, C913, C914 | 5.25 | 66 | 30.73 | 20.89 | — | [1](#parts) |
| U7 input | C920 | 4.5 | 22 | 11.77 | 8.00 | 3 | [1](#parts) |
| U7 output | C922, C924 | 3.5 | 44 | 28.62 | 19.46 | 15 | [1](#parts) |
| U701 main | C703 | 3.5 | 22 | 14.31 | 9.73 | — | [1](#parts) |
| U701 I/O | C705 | 3.5 | 4.7 | 1.61 | 1.24 | — | [3](#parts) |
| U701 I/O | C706 | 3.5 | 10 | 4.17 | 3.19 | — | [2](#parts) |
| U501 system | C503, C504 | 4.5 | 44 | 15.36 | 10.44 | — | [4](#parts) |
| U501 system | C505 | 4.5 | 10 | 3.42 | 2.61 | — | [6](#parts) |
| U501 DCDC1 | C514 | 1.25 | 22 | 19.01 | 12.93 | — | [4](#parts) |
| U501 DCDC2 | C515 | 0.99 | 22 | 20.19 | 13.73 | — | [4](#parts) |
| U501 DCDC3 | C516 | 1.5 | 22 | 17.79 | 12.10 | — | [4](#parts) |
| U501 ALDO3 | C525 | 3.45 | 4.7 | 1.64 | 1.26 | — | [3](#parts) |
| U501 ALDO4 | C526 | 1.818 | 2.2 | 1.53 | 1.17 | — | [7](#parts) |
| U501 BLDO2 | C528 | 1.89 | 2.2 | 1.50 | 1.14 | — | [7](#parts) |
| U501 CLDO1 | C531 | 1.854 | 2.2 | 1.51 | 1.16 | — | [7](#parts) |
| U501 CLDO3 | C533 | 3.45 | 4.7 | 1.64 | 1.26 | — | [3](#parts) |
| U501 CLDO2 | C532 | 1.89 | 4.7 | 2.92 | 2.23 | — | [3](#parts) |
| U501 CLDO4 | C534 | 3.45 | 4.7 | 1.64 | 1.26 | — | [3](#parts) |
| J801 panel | C402 | 3.45 | 4.7 | 1.64 | 1.26 | — | [3](#parts) |
| J801 panel | C401 | 3.45 | 0.1 | 0.10 | 0.07 | — | [8](#parts) |
| J801 logic and U802 | C803, C804 | 1.89 | 0.2 | 0.20 | 0.15 | — | [8](#parts) |
| U501 CPUSLDO | C535 | 0.99 | 2.2 | 1.96 | 1.50 | — | [7](#parts) |
| U502 DCDC1, L505 side | C544 | 1.25 | 22 | 19.01 | 12.93 | 10 | [4](#parts) |
| U502 DCDC2, L506 side | C543 | 1.25 | 22 | 19.01 | 12.93 | 10 | [4](#parts) |
| U502 DCDC3 | C545 | 1.1 | 22 | 19.72 | 13.41 | 10 | [4](#parts) |
| U502 RTC at 1.8 V | C551 | 1.98 | 2.2 | 1.46 | 1.11 | 1 | [7](#parts) |
| J101 VBUS | C121, C930 | 5.5 | 0.2 | 0.18 | 0.14 | — | [8](#parts) |
| J101 VBUS | C501, C553 | 5.5 | 9.4 | 3.28 | 2.23 | — | [11](#parts) |
| U801 and U15 inputs | C801, C32 | 5.25 | 20 | 5.76 | 4.41 | — | [6](#parts) |
| 5 V local | C30 | 5.25 | 1 | 0.53 | 0.41 | — | [9](#parts) |
| Panel backlight | C802 | 13 | 2.2 | 1.87 | 1.43 | — | [10](#parts) |
| Keyboard lighting | C44 | 13 | 2.2 | 1.87 | 1.43 | — | [10](#parts) |
| At typical OVP, per output | C802 or C44 | 27 | 2.2 | 1.31 | 1.00 | — | [10](#parts) |

## Parts

1. [CL21A226MAQNNNE](https://product.samsungsem.com/mlcc/CL21A226MAQNNN.do), 22 µF ±20%
2. [CL10A106KP8NNNC](https://product.samsungsem.com/mlcc/CL10A106KP8NNN.do), 10 µF ±10%
3. [CL05A475KP5NRNC](https://product.samsungsem.com/mlcc/CL05A475KP5NRN.do), 4.7 µF ±10%
4. [CL10A226MO7JZNC](https://product.samsungsem.com/mlcc/CL10A226MO7JZN.do), 22 µF ±20%
5. [CL05A474KP5NNNC](https://product.samsungsem.com/mlcc/CL05A474KP5NNN.do), 0.47 µF ±10%
6. [CL10A106KO8NQNC](https://product.samsungsem.com/mlcc/CL10A106KO8NQN.do), 10 µF ±10%
7. [CL05A225KP5NSNC](https://product.samsungsem.com/mlcc/CL05A225KP5NSN.do), 2.2 µF ±10%
8. [CL05B104KO5NNNC](https://product.samsungsem.com/mlcc/CL05B104KO5NNN.do), 0.1 µF ±10%
9. [CL05A105KA5NQNC](https://product.samsungsem.com/mlcc/CL05A105KA5NQN.do), 1 µF ±10%
10. [CL31B225KBHNNNE](https://product.samsungsem.com/mlcc/CL31B225KBHNNN.do), 2.2 µF ±10%
11. [CL05A475MO5NUNC](https://product.samsungsem.com/mlcc/CL05A475MO5NUN.do), 4.7 µF ±20%, 16 V

## Stability and startup checks

* [TPS628304A](https://www.ti.com/lit/ds/symlink/tps628304.pdf#page=5)
  uses 0.47 µH at L301. U302 runs forced PWM. The 39.2 kΩ sum of
  R314 and R315 limits the 70 nA feedback-current term to 2.74 mV
  before resistance tolerance. R316 draws about 22.7 µA at 0.5 V.
  Its 22 kΩ value is below the 200–600 kΩ range TI gives for
  light-load efficiency in §8.2.2.2. This costs 20.2 µA compared
  with a 200 kΩ low side. Lower resistance reduces both noise
  pickup and leakage error. See [TI SLYT469](https://www.ti.com/lit/an/slyt469/slyt469.pdf).
  There is no feedforward capacitor. Verify step response, stability,
  temperature and voltage at both loads including ground offset.
* **Count the module.** The 24 carrier capacitors directly from
  VCC_DRAM to ground total 91.2 µF marked. Applying each positive
  tolerance, a factor of 1.15 and the maximum relative capacitance
  seen on each Samsung curve from 0 to 1.45 V gives 117.28 µF in
  this sensitivity case. The group includes three
  [0201 capacitors](https://product.samsungsem.com/mlcc/CL03A225MQ3CRN.do)
  at C319–C321. Include C304 at 10 µF × 1.2 × 1.15 without
  any bias reduction. This leaves about 82.7 µF to the 200 µF limit
  for the stick and other loads. Check startup separately. For
  example, charging 200 µF to 95% of 1.391 V in 180 µs takes 1.47 A
  average before active loads. Measure peak current and actual ramp.
* [TPS51206](https://www.ti.com/lit/ds/symlink/tps51206.pdf)
  requires low impedance at the VTT and VLDOIN terminals. Count
  C326/C327 in the buck total only once. The local VTT total above
  excludes the 22 µF at C331 and 22 µF at C336. Each sits between
  a 10 mΩ resistor and a 25 mΩ resistor in a separate [contact path](termination.md).
  Check both contacts with the actual module and review the extra
  charge drawn through VLDOIN at startup. C333's high sensitivity case gives 0.59 µF. Confirm VDD
  remains ≥3.1 V. Verify response at the sense point in both directions
  and check effective ESR against section 8.2.1.2.5.
* U7 also uses the TPS628304A. MODE is grounded. The effective
  output range is 12–200 µF. TI specifies PFM feedback accuracy for
  at least 15 µF with 0.47 µH at L902. Count 65.8 µF marked directly
  on +3V3 and 22.1 µF downstream of L701. With positive tolerances,
  a factor of 1.15 and the highest relative capacitance on the Samsung
  curves between 0 and 3.5 V, these groups give 119.8 µF combined.
  This includes the small Murata capacitors at their marked values
  with tolerance and the same temperature factor. Check the actual
  module, bead, cable and header loads separately. The 112 kΩ sum of
  R920 and R922 contributes 7.84 mV at 70 nA before its own tolerance.
  The 20 kΩ low side is below the range suggested for light-load
  efficiency. It draws 25 µA. See the [radio supply calculation](radio.md#supply-checks),
  the
  [voltage limits](power.md) and the converter's dropout at low VSYS.
* [TPS61230](https://www.ti.com/lit/ds/symlink/tps61230.pdf)
  characterizes the boost with 20 µF effective in its electrical table.
  The direct +5V group totals 87 µF marked across six parts, about
  25.70 µF under the low assumptions at 5.25 V. Include C30.2,
  C32 and C801 as well as the three local 22 µF parts. C33 and
  C34 add 150 µF each downstream of the two USB switches. The
  [10 V Ymin aluminium polymer parts](https://www.lcsc.com/datasheet/C51949781.pdf) specify 15 mΩ at
  100 kHz. Verify polarity, inrush and current limiting. Measure
  simultaneous port enable and short recovery. Check voltage and
  temperature under sustained loading.
* Both [AP3032 channels](display.md) use 50 V X7R parts at the boost
  outputs. The earlier 1 µF 0603 proposal would give about 0.20 µF in
  the low calculation at 13 V. The larger part gives 1.43 µF. The
  27 V row is a sensitivity calculation at typical overvoltage
  protection. The [converter data sheet](../../../docs/AP3032.pdf)
  mentions an aluminium capacitor. Verify stability, ESR, ringing,
  acoustic noise and open-load response with the fitted ceramics.
  Use a dummy load and check both channels before attaching the panel.
* The [AXP323](../../../docs/a523/pmu_xpowers/AXP323_Datasheet_V1.1_en.pdf)
  section 7.1 calls for at least 10 µF per buck and 1 µF at LDO
  outputs in use. C543 and C544 share VDD_CPUB and sit beside L506
  and L505 respectively. C545 serves VDD_DNR. Each uses 22 µF.
  U502 ALDO1 and DLDO1 supply no external loads. RTCLDO supplies
  the local 4.7 kΩ IRQ pull-up R506, about 0.38 mA when asserted.
  C551's result assumes the 1.8 V option. Check [U501](../../../docs/a523/pmu_xpowers/AXP717C_Datasheet_V1.1_en.pdf)
  stability over the full input range.

## Inductors and switch current

L301 and L902 use Cjiang FTC201610SR47MBCB, 470 nH. The
[manufacturer’s table][coil] gives 22 mΩ typical, 25 mΩ maximum,
at 25 °C. Irms is 5.6 A minimum, 5.8 A typical for about 40 K rise.
Isat is 6.0 A minimum, 6.5 A typical at roughly 30% inductance loss.
Confirm the hot winding resistance, core loss and temperature rise
with the actual assembly.

[rail_limits.py](rail_limits.py) applies [TI equations 5 and 6][peak]
at VSYS = 4.5 V using the end of each regulated output range that
gives the greater ripple. For positive continuous conduction, the
peak is the load plus half the peak-to-peak ripple. Mean square
current is the load squared plus ripple squared divided by 12.
The last column assumes 25 mΩ and excludes AC losses. U302 supplies
the [3.583 A memory case](socket.md) and U7 supplies the [1.120 A
radio and peripheral case](radio.md#supply-checks).

| Part | V out | µH | MHz | Ripple A p-p | Peak A | RMS A | Winding mW |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| L301 | 1.450 | 0.470 | 2.0 | 1.046 | 4.106 | 3.596 | 323 |
| L301 | 1.450 | 0.329 | 1.6 | 1.867 | 4.517 | 3.623 | 328 |
| L301 | 1.450 | 0.22372 | 1.6 | 2.746 | 4.956 | 3.670 | 337 |
| L902 | 3.247 | 0.470 | 2.0 | 0.962 | 1.601 | 1.154 | 33 |
| L902 | 3.247 | 0.329 | 1.6 | 1.718 | 1.979 | 1.225 | 38 |

TI specifies 2 MHz typical under one PWM test condition. The
1.6 MHz entries test sensitivity. Table 8-5 allows for a 30%
reduction from nominal, giving 0.329 µH. The extra L301 case
multiplies 0.47 by 0.80 for tolerance, 0.85 for temperature and
0.70 for bias. This combines individual reductions beyond the
table allowance. At 4.956 A peak, saturation headroom is 21%
against TI's suggested 20–30%. Only **44 mA** remains to the
5 A minimum switch limit. That protection threshold can also be
as high as 7 A. Check startup, overload and the [refresh sequence](socket.md)
on the actual board. U7 can enter pulse skipping when the load
falls below half the ripple. Test that mode and dropout separately.

L501–L503 use the 1 µH FTC252012S1R0MGCD from the same [series][coil].
DCR is 16 mΩ typical, 22 mΩ maximum. The 4.5 A minimum thermal rating
and 6.0 A minimum saturation rating use the same criteria as above.
At 4 A DC the winding alone accounts for up to 352 mW at the specified
test temperature. Check DCDC1 at full load. The curves for the old
inductors do not describe these windings. Measure ripple, switch peak
and winding temperature under simultaneous processor, memory and radio
load with the housing closed.

[coil]: https://cdn.semikey.com/upload/pdfs/b1/76/b1760102e79afe38e35532830d61183c.pdf
[peak]: https://www.ti.com/lit/ds/symlink/tps628304.pdf#page=16

## USB-C connection

C121, C501, C553 and C930 are directly across J101 VBUS. The total
is 9.6 µF nominal. The two 4.7 µF 0402 parts lower the package limit
under the display cable from 0.95 to 0.70 mm. See the
[height drawing](https://datasheet.lcsc.com/lcsc/1912111437_Samsung-Electro-Mechanics-CL05A475MO5NUNC_C318563.pdf).
Each gets a separate feed from the PMIC side. At 3.9, 5.0 and 5.5 V the
estimated lower capacitances of the pair are 3.15, 2.47 and 2.23 µF,
compared with 3.04, 2.33 and 2.09 µF for the previous 10 µF part.
Confirm the change with the PMIC supplier. Measure at U501.49 and .50
during hot plug, source switchover and charger load steps.

Integrating all four 25 °C small-signal capacitance curves from zero
gives 34.04 µC at 5 V and 35.86 µC at 5.5 V. Applying +20% to C501
and C553, +10% to C121 and C930, then multiplying by 1.15 gives
46.86 µC and 49.36 µC. These estimates exclude PMIC startup, downstream
charging, nonlinear switching and cables. Measure at J101 according
to the [USB-IF electrical updates](https://compliance.usb.org/index.asp?Format=Standard&UpdateFile=Electrical),
including both plug orientations, a discharged board and rapid reconnect.
Keep the [charge request](power.md) low throughout the input test.
