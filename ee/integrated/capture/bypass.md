# D3-01 capacitors and buck inductors

Use the actual [order codes](../assembly/bom.csv). The local DRAM buck
output group screens at **18.46 µF** against 12 µF required. The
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
| U302 output | C310, C324, C325 | 1.45 | 30 | 24.14 | 18.46 | 12 | [2](#parts) |
| U303 VLDOIN | C326, C327 | 1.45 | 20 | 16.09 | 12.31 | 10 | [2](#parts) |
| U303 VDD | C328 | 4.5 | 4.7 | 1.21 | 0.92 | 0.1 | [3](#parts) |
| U303 VTT | C329, C330 | 0.725 | 44 | 42.05 | 28.60 | 10 | [4](#parts) |
| U303 VTTREF | C333 | 0.725 | 0.47 | 0.46 | 0.36 | 0.22–1 | [5](#parts) |
| U901 input | C910 | 4.5 | 22 | 11.77 | 8.00 | — | [1](#parts) |
| U901 output | C912, C913, C914 | 5.25 | 66 | 30.73 | 20.89 | — | [1](#parts) |
| U7 input | C920 | 4.5 | 22 | 11.77 | 8.00 | 3 | [1](#parts) |
| U7 output | C922, C924 | 3.5 | 44 | 28.62 | 19.46 | 15 | [1](#parts) |
| U701 main | C703 | 3.5 | 22 | 14.31 | 9.73 | — | [1](#parts) |
| U701 I/O | C705 | 3.5 | 4.7 | 1.61 | 1.24 | — | [3](#parts) |
| U701 I/O | C706 | 3.5 | 10 | 4.39 | 3.36 | — | [2](#parts) |
| U501 system | C503, C504 | 4.5 | 44 | 14.52 | 9.87 | — | [4](#parts) |
| U501 system | C505 | 4.5 | 10 | 3.42 | 2.61 | — | [2](#parts) |
| U501 DCDC1 | C514 | 1.25 | 22 | 18.64 | 12.67 | — | [4](#parts) |
| U501 DCDC2 | C515 | 0.99 | 22 | 19.93 | 13.55 | — | [4](#parts) |
| U501 DCDC3 | C516 | 1.5 | 22 | 17.31 | 11.77 | — | [4](#parts) |
| U501 ALDO3 | C525 | 3.45 | 4.7 | 1.64 | 1.26 | — | [3](#parts) |
| U501 ALDO4 | C526 | 1.818 | 2.2 | 1.53 | 1.17 | — | [6](#parts) |
| U501 BLDO2 | C528 | 1.89 | 2.2 | 1.50 | 1.14 | — | [6](#parts) |
| U501 CLDO1 | C531 | 1.854 | 2.2 | 1.51 | 1.16 | — | [6](#parts) |
| U501 CLDO3 | C533 | 3.45 | 4.7 | 1.64 | 1.26 | — | [3](#parts) |
| U501 CLDO4 | C534 | 3.1 | 4.7 | 1.87 | 1.43 | — | [3](#parts) |
| J801 VCI and IOVCC | C402 | 3.1 | 4.7 | 1.87 | 1.43 | — | [3](#parts) |
| U501 CPUSLDO | C535 | 0.99 | 2.2 | 1.96 | 1.50 | — | [6](#parts) |
| U502 DCDC1, L505 side | C544 | 1.25 | 22 | 18.64 | 12.67 | 10 | [4](#parts) |
| U502 DCDC2, L506 side | C543 | 1.25 | 22 | 18.64 | 12.67 | 10 | [4](#parts) |
| U502 DCDC3 | C545 | 1.1 | 22 | 19.41 | 13.20 | 10 | [4](#parts) |
| U502 RTC at 1.8 V | C551 | 1.98 | 2.2 | 1.46 | 1.11 | 1 | [6](#parts) |
| J101 VBUS | C121, C930 | 5.5 | 0.2 | 0.18 | 0.14 | — | [7](#parts) |
| J101 VBUS | C501 | 5.5 | 10 | 2.73 | 2.09 | — | [2](#parts) |

## Parts

1. [CL21A226MAQNNNE](https://product.samsungsem.com/mlcc/CL21A226MAQNNN.do), 22 µF ±20%
2. [CL10A106KO8NQNC](https://product.samsungsem.com/mlcc/CL10A106KO8NQN.do), 10 µF ±10%
3. [CL05A475KP5NRNC](https://product.samsungsem.com/mlcc/CL05A475KP5NRN.do), 4.7 µF ±10%
4. [CL10A226MPCNUBE](https://product.samsungsem.com/mlcc/CL10A226MPCNUB.do), 22 µF ±20%
5. [CL05A474KA5NNNC](https://product.samsungsem.com/mlcc/CL05A474KA5NNN.do), 0.47 µF ±10%
6. [CL05A225KP5NSNC](https://product.samsungsem.com/mlcc/CL05A225KP5NSN.do), 2.2 µF ±10%
7. [CL05B104KO5NNNC](https://product.samsungsem.com/mlcc/CL05B104KO5NNN.do), 0.1 µF ±10%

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
  this sensitivity case. Include C304 at 10 µF × 1.2 × 1.15 without
  any bias reduction. This leaves about 82.7 µF to the 200 µF limit
  for the stick and other loads. Check startup separately. For
  example, charging 200 µF to 95% of 1.391 V in 180 µs takes 1.47 A
  average before active loads. Measure peak current and actual ramp.
* [TPS51206](https://www.ti.com/lit/ds/symlink/tps51206.pdf)
  requires low impedance at the VTT and VLDOIN terminals. Count
  C326/C327 in the buck total only once. The local VTT total above
  excludes the 22 µF at C331 and 22 µF at C336. Each sits between
  a 10 mΩ resistor and a 22 mΩ resistor in a separate [contact path](termination.md).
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
  The direct +5V group totals 78 µF marked across six parts. C33 and
  C34 add 150 µF each downstream of the two USB switches. Measure
  simultaneous port enable and short recovery. Check voltage and
  temperature under sustained loading.
* The [AXP323](../../../docs/a523/pmu_xpowers/AXP323_Datasheet_V1.1_en.pdf)
  section 7.1 calls for at least 10 µF per buck and 1 µF at LDO
  outputs in use. C543 and C544 share VDD_CPUB and sit beside L506
  and L505 respectively. C545 serves VDD_DNR. Each uses 22 µF.
  U502 ALDO1 and DLDO1 supply no external loads. RTCLDO supplies
  the local 4.7 kΩ IRQ pull-up R506, about 0.38 mA when asserted.
  C551's result assumes the 1.8 V option. Check [U501](../../../docs/a523/pmu_xpowers/AXP717C_Datasheet_V1.1_en.pdf)
  stability over the full input range.

## Inductors and switch current

Both bucks use the [Taiyo Yuden LSEUC2016KKTR47M][coil].
Its 4.7 A rating corresponds to a 40 K rise at 20 °C. The 6.3 A
saturation figure uses a 30% inductance reduction at 20 °C. Limit
the part to 125 °C including self heating. Maximum catalog DC
resistance is 26 mΩ. Include the hot winding, core loss and nearby
parts in the thermal test.

[rail_limits.py](rail_limits.py) applies [TI equations 5 and 6][peak]
at VSYS = 4.5 V using the end of each regulated output range that
gives the greater ripple. For positive continuous conduction, the
peak is the load plus half the peak-to-peak ripple. Mean square
current is the load squared plus ripple squared divided by 12.
The last column assumes 26 mΩ and excludes AC losses. U302 supplies
the [3.583 A memory case](socket.md) and U7 supplies the [1.120 A
radio and peripheral case](radio.md#supply-checks).

| Part | V out | µH | MHz | Ripple A p-p | Peak A | RMS A | Winding mW |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| L301 | 1.450 | 0.470 | 2.0 | 1.046 | 4.106 | 3.596 | 336 |
| L301 | 1.450 | 0.329 | 1.6 | 1.867 | 4.517 | 3.623 | 341 |
| L301 | 1.450 | 0.22372 | 1.6 | 2.746 | 4.956 | 3.670 | 350 |
| L902 | 3.247 | 0.470 | 2.0 | 0.962 | 1.601 | 1.154 | 35 |
| L902 | 3.247 | 0.329 | 1.6 | 1.718 | 1.979 | 1.225 | 39 |

TI specifies 2 MHz typical under one PWM test condition. The
1.6 MHz entries test sensitivity. Table 8-5 allows for a 30%
reduction from nominal, giving 0.329 µH. The extra L301 case
multiplies 0.47 by 0.80 for tolerance, 0.85 for temperature and
0.70 for bias. This combines individual reductions beyond the
table allowance. At 4.956 A peak, saturation headroom is 27%
against TI's suggested 20–30%. Only **44 mA** remains to the
5 A minimum switch limit. That protection threshold can also be
as high as 7 A. Check startup, overload and the [refresh sequence](socket.md)
on the actual board. U7 can enter pulse skipping when the load
falls below half the ripple. Test that mode and dropout separately.

As a cross-check, the supplier's typical [DC bias curve][coil] gives
about 0.411 µH effective for L301 at 2 MHz in this load case.
Using linear interpolation, integrate L(I) from valley to peak
until the area equals Vout × (1 − Vout/Vin) / f. Set the mean
current weighted by L(I) to the load. The resulting range is
2.993–4.187 A at 3.600 A RMS. The supplier's DC temperature-rise
curve gives about 18 K at that RMS current in its fixture. L902
gives 0.628–1.616 A at 1.156 A RMS. Real switching frequency, bias,
thermal layout and lot variation need verification. Measure both
windings, switching waveforms and local decoupling during sustained
processor, memory and radio operation with the enclosure closed.

[coil]: https://ds.yuden.co.jp/TYCOMPAS/ut/detail?pn=LSEUC2016KKTR47M&u=M
[peak]: https://www.ti.com/lit/ds/symlink/tps628304.pdf#page=16

## USB-C connection

C121, C501 and C930 are directly across J101 VBUS. Their 10.2 µF
nominal sum alone cannot establish inrush. Integrating the 25 °C
small-signal capacitance curves from zero gives 32.39 µC at 5 V and
33.92 µC at 5.5 V. Applying +10% initial tolerance and ×1.15 gives
40.98 µC and 42.91 µC. These estimates exclude PMIC startup, downstream
charging, nonlinear switching and cables. Measure at J101 according
to the [USB-IF electrical updates](https://compliance.usb.org/index.asp?Format=Standard&UpdateFile=Electrical),
including both plug orientations, a discharged board and rapid reconnect.
Keep the [charge request](power.md) low throughout the input test.
