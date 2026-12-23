# D3-02 power and first bring-up

**Keep both bays empty.** Use an instrumented, current-limited bench with
cell emulators that can both source and sink. Keep the independent charging
branch off. No production power profile, battery pack or firmware image
has been qualified. A matching register dump is only one bench check.

Use the [A523 data sheet](../../../docs/a523/A523_Datasheet_V1.4.pdf)
(table 6-2 and section 6.12), the
[reference circuit](<../../../docs/a523/A523_hwref/原理图/标案原理图/a523_std_axp717c_axp323_lpddr4_240712.pdf>),
and the V1.1 register and electrical tables for
[U501](../../../docs/a523/pmu_xpowers/AXP717C_Datasheet_V1.1_en.pdf) and
[U502](../../../docs/a523/pmu_xpowers/AXP323_Datasheet_V1.1_en.pdf).
Use the schematic [PDF](review.pdf) and [pin checks](design_checks.py) and [capacitor estimates](bypass.md)
for this board. Older LPDDR4 defaults can put the wrong voltage on a rail.

## Before applying power

* Obtain the X-Powers ordering configuration, OTP report, startup
  waveforms and I²C addresses for the parts being supplied. A match
  on “AXP717C” or “AXP323” alone does not specify the configuration.
  Check early reset and power sequencing independently of firmware.
* Pin 14 of U502 must act as **EN**. The standard AXP323 description
  defaults to a pushbutton. BLDO2 from U501 drives this pin, as in the
  Allwinner V2.4 drawing. Confirm the EN variant and its timing relative
  to the other rails, especially on repeated starts with VSYS present.
* R506 pulls the local U502 IRQ pin up to its own RTCLDO through
  4.7 kΩ, per section 7.2. Require the 1.8 V always-on RTCLDO option.
  Measure C551.1 and both R506 ends during startup and sleep. Read
  U502 fault flags over TWI. Its interrupt is separate from U501's
  AP_NMI connection. Check the IRQ wake configuration in register
  0x1C and rule out unintended wake events on every power transition.
* U502 has two **separate** switch nodes at L505 and L506. The outputs
  join on VDD_CPUB. Both sense pins return to M19. The AXP323 documents
  register 0x22 bit 1, dual phase, as **clear at power-on**. Obtain an
  approved sequence covering the time from power-on until software
  control. Reject unmatched initial voltages, unapproved parallel
  operation or unsafe phase currents. Recheck the mode before enabling
  the second CPU cluster and on resume. Treat the two phases as one
  regulator. The [Linux driver](https://github.com/torvalds/linux/blob/master/drivers/regulator/axp20x-regulator.c#L1456-L1463)
  detects the existing mode. See the [AXP323 bring-up report](https://patchew.org/linux/20241007001408.27249-1-andre.przywara%40arm.com/).
* Isolate the external charger controls and hold G29 (PD21, `CHARGE_EN`)
  low. A28 (PD8) is unused. Keep the main PMIC charger off. Section
  6.7.3.4 of the AXP717C describes automatic charging on connection.
  Its charge enable is 0x19 bit 1 and the documented reset value is 1.
  Address this interval even before the processor starts. Verify
  isolation in hardware. Recheck on every attach, reset and wake.
  Register 0x18 resets the fuel gauge. Keep boost and backup charging off.

## Checking the two CPU phases

The switching traces from U502.18 and U502.19 to L505 and L506 each
measure 3.636 mm of centreline copper on B.Cu. The two output lands
join through a common fill and nine 0.30 mm drilled vias. Both paths
out of U502 use 0.24, 0.42 and 0.62 mm widths. C540 and C541 are
upstream of the IC, each with two 0.20 mm drilled supply vias.
C549 bypasses ALDO1 next to its pin on the rear.

A DC copper model at 85 °C with 18 µm barrel plating estimated
4.605 mΩ on each switch path and 3.758 mΩ from each input capacitor
to its VIN pin. The local input calculation uses a 16.7 × 17.1 mm
window. Reducing the target switching mesh pitch from 34 to 22 µm
changed each switch result by less than 0.003 mΩ. The values exclude
component resistance, solder joints and AC effects.

Verify the fitted [APV inductors](https://datasheet.lcsc.com/datasheet/pdf/a551daae3b7727d54ff6d7de7e21cfd7.pdf?productCode=C42455353#page=20)
against the approved load, including saturation at temperature, matching,
transient currents and fault response. Measure each phase current and the
VDD_CPUB voltage near U201. Equal track resistance does not establish
safe current sharing.

## Voltage drop to the processor

The largest estimated drop to a U201 supply pad is shown below. The DC
model uses 85 °C copper, 18 µm barrel plating, the [board stack](../layout/README.md)
and equal current per ball on each rail. Each row is a separate load case.
The model starts at pin 2 of each listed inductor. The calculation excludes
ground offsets, package and inductor resistance, regulator tolerance, switching
and load steps. The loads are comparison points. They do not establish rail
ratings or a CPU operating point.

| Rail | Inductor | Load | Peak drop | Copper loss | Mesh pitch |
| --- | --- | ---: | ---: | ---: | ---: |
| VDD_CPUB | L505, L506 | 3.4 A | 13.65 mV | 43.70 mW | 55 µm |
| VDD_CPUL | L501 | 4.0 A | 13.67 mV | 53.80 mW | 55 µm |
| VDD_SYS | L502 | 3.0 A | 14.22 mV | 41.53 mW | 55 µm |
| VDD_DNR | L507 | 2.0 A | 12.68 mV | 24.84 mW | 55 µm |

U201 uses parallel paths on In3 and In4 for VDD_CPUL and VDD_CPUB.
Two small In5 pours tie five CPU-L vias and nine CPU-B vias together
near U201. The [artwork check](../layout/test_core_paths.py) verifies
the links and the ground path above U502 after refilling.
The output of L501 enters through seven 0.30 mm drilled vias. A
second route on In2 links the load end of this feed across 2.49 mm
in the Y direction. [Compare the plotted changes](../layout/core-feeds.svg).
C220 is
on the front near the CPU supply balls. The 1.8 V link runs on In5
under U201. VDD_SYS uses In3 and In5 plus local connections on In2
and In4. A rear copper strip south of the CC traces connects three
0.30 mm drilled vias at Y = 69.60 mm to two at Y = 73.878 mm.
An additional via brings power directly to the trace at M15.
C226 connects to the CPU-B via at X = 64.909 mm, Y = 55.334 mm.
At U201, P15 and P16 approach the CPU-B via on separate branches.
The M19 sense trace passes beside the widened In4 feed. U16 can
draw from both ends of the CPU-L pad group. Six SYS barrels fan out
beside L502 and M12 and M14 share a 0.24 mm link at the load.
The [bypass review](../layout/decoupling-review.md) shows where
two extra vias now serve the SYS and CPU-B banks.

### What the return current adds

The [A523 PCB guide, section 5.3](<../../../docs/a523/A523_hwref/设计指南/硬件设计指南/A523 PCB设计指南-V1.1.pdf>)
sets a 2% DC target, or 18 mV at 0.90 V. The following comparison
uses a separate 0.27 mm ground mesh at the same copper temperature.
It distributes each return equally among 124 digital GND balls. The
entire test current goes back to the corresponding PMIC exposed pad.
Each row adds the largest positive path loss to the greatest ground
rise relative to U501.8 or U502.9. The calculation gives no credit
for the remote feedback connections.

| Rail | Feedback ball | Ground rise | Combined drop | Headroom at 0.90 V |
| --- | --- | ---: | ---: | ---: |
| VDD_CPUL | V16 | 2.77 mV | 16.44 mV | 1.56 mV |
| VDD_CPUB | M19 | 2.25 mV | 15.91 mV | 2.09 mV |
| VDD_SYS | L15 | 2.08 mV | 16.30 mV | 1.70 mV |
| VDD_DNR | W10 | 1.33 mV | 14.01 mV | 3.99 mV |

The separate [memory and peripheral cases](rail_offsets.csv) use
1.0 A each on CPUL and CPUB, 0.8 A on SYS and 0.4 A on DNR when
other loads are enabled. Recheck simultaneous loads with the actual
module, panel and selected operating point.

The smallest headroom is comparable to changes expected from copper
thickness, temperature and the unknown ball current distribution.
Measure at the local bypass capacitors relative to nearby ground,
and check all four feedback paths under simultaneous loads. Qualify
voltage ripple, load steps and impedance at the processor. The same
guide gives impedance targets below 30 mΩ up to 10 MHz and below
400 mΩ from 10 to 100 MHz. A DC solution cannot demonstrate compliance.

### Current sharing at U201

The [resistance tables](core_paths.csv) use the same 55 µm power
mesh, 0.27 mm ground mesh and two assumed barrel thicknesses.
The reference temperature is 85 °C.
Each lower triangle stores the response at the supply lands in mΩ.
The inductor lands are equipotential, including both CPU-B phases.
A disk covering 64% of the smaller pad dimension models the positive
connection. Ground uses 64% of both pad dimensions.

The [load sweep](core_drop.py) keeps the total current in each row
fixed. Each supply ball draws 50–150% of the mean. For each possible
observation point the sweep assigns more current to the balls with
the greatest influence on voltage loss. The largest of those results
sets the peak. The sum includes the maximum ground offset. All values
below are in mV.

| Rail | Peak at | 18 µm | 18 µm local | 25 µm | 25 µm local |
| --- | --- | ---: | ---: | ---: | ---: |
| VDD_CPUL | T16 | 16.91 | 17.72 | 16.21 | 16.98 |
| VDD_CPUB | P15 | 16.77 | 17.48 | 16.16 | 16.85 |
| VDD_SYS | K19 | 16.96 | 17.60 | 16.40 | 17.03 |
| VDD_DNR | V10 | 14.20 | 14.57 | 13.88 | 14.22 |

The default case uses the uniform return above. The local case models
a fixed return concentrated near the supply pins. For each supply ball
it normalizes Gaussian weights over the 124 grounds, using a 2 mm
standard deviation in the board plane, then averages the distributions.
The actual package current distribution is unknown. These examples
do not bound the complete system.

**The tightest case is CPU-L.** The table leaves 0.28 mV at 85 °C.
Repeating the 18 µm calculation with a 37 µm power and 235 µm
ground mesh gives 17.77 mV at T16. Across both ground profiles and
both current distributions the largest change was 0.053 mV. These
margins are too small to count on in production. At 105 °C, the
18 µm local-return cases on CPU-L, CPU-B and SYS reach 18.83,
18.58 and 18.70 mV. With 25 µm plating they reach 18.04, 17.91
and 18.09 mV. All three need hardware characterization.

Confirm finished copper, minimum
barrel thickness and hole size with the shop. Repeat at the actual
stack and PMIC settings. Limit loading during evaluation and check
the sense points and local grounds before enabling higher clocks.

Run in this folder with Python 3.10+ and NumPy. Temperature scaling
uses a copper coefficient of 0.00393/°C referenced to 20 °C.

```sh
python3 -B core_drop.py --spread 0
python3 -B core_drop.py --local --currents
python3 -B core_drop.py --temperature 105
python3 -B -m unittest test_core_drop
```

## Rail sequence to measure

Check each rail at its load relative to local ground. Capture min and max
including overshoot, tolerances, temperature, dropout and simultaneous
load steps. Do not infer a valid frequency from the voltage readback.
Keep clocks low pending a characterized operating point.

| Net | Supply and load | Initial engineering check |
| --- | --- | --- |
| VCC_RTC | U501 VRTC, AA10 | 1.8 V, then ≥8 ms to the next group |
| VDD_CPUL | U501 DCDC1, L501, V16 sense | 0.90–1.25 V at the balls |
| VDD_SYS | U501 DCDC2, L502, L15 sense | 0.90–0.99 V including GPU, video and display engines |
| DCDC3_AUX | U501 DCDC3, L503 | Supplies CPUSLDO. J301 has a separate buck. |
| VDD_CPUS | U501 CPUSLDO to Y12 and H15 | 0.90–0.99 V. Confirm the combined CPUS and USB load fits 30 mA. |
| VDD_CPUB | U502 DCDC1/2 | 0.90–1.25 V. Verify phase currents independently. |
| VDD_DNR | U502 DCDC3, L507, W10 sense | 0.90–1.10 V |
| VCC_AVCC | U501 ALDO4 | 1.782–1.818 V for AVCC and DCXO. Also feeds ADC reference, PLL and VDD18-DRAM. Verify total load under 50 mA for the stated ±1% accuracy. |
| VCC_PM_1V8 | U501 BLDO2 to AC7, U502 EN, U302 MODE, U306 selects, U304, U922 and U923 | 1.8 V. Check the reset and DRAM sequence below. |
| VCC_DRAM | U302, VSYS input | 1.391 V nominal. 1.283–1.450 V on VCC-DRAM and VCC-DRAML in DDR3L mode. Check both module ends. |
| VCC_1V8 | U501 CLDO1, CPVIN, MCSI, LVDS0, PK, EFUSE | 1.746–1.854 V for CPVIN. EFUSE follows VDD_SYS. |
| VCC_PL | U501 ALDO3 to AA9, H17, H18 | 3.07–3.63 V required at USB |
| VCC_3V3 | U501 CLDO3 to AA5, J12, J23, N22 | 2.97–3.63 V at the A523. Also powers memory controls, socket SPD, SD and reset sensing. |
| VCC_LCD | U501.27 CLDO4 to J801.23 | Select 3.3 V. Keep off during initial checks. See the [panel sequence](display.md). |
| VDDI_LCD | U501.24 CLDO2 to J801.22 and U802.5 | Select 1.8 V. Verify startup and power-off levels on the reset buffer. |
| +5V | VSYS → U901, enabled by VCC_3V3 | Measure both switched ports, lighting, hub supply input and inrush together. |
| +3V3 | VSYS → U7, L902, enabled by VCC_3V3 | Separate 3.3 V for PE, PG, radio, keyboard MCU and hub. Keep outputs into those domains idle until the rail is stable. |

1. Follow figure 6-42. After RTC, check the first group of cores,
   system, memory, PM and analog rails. Check the permitted window
   for CPUB and DNR on the selected OTP. Confirm the next 1.8 V group,
   then the 3.3 V group. LVDS0 must precede PD. Capture PE and PG
   through U7. Check that rails assigned to each step stabilize within
   1 ms. Capture +5V separately. U7 can hold the processor in reset.
   Check every rail before leaving reset.
2. Use TP303 as the local ground. Capture TP304 (BLDO2), TP302 (DRAM),
   TP301 (combined DRAM_PG) and TP305 (AP_RESET_N). For
   [U302](https://www.ti.com/lit/ds/symlink/tps628304.pdf#page=6),
   the sum of maximum enable delay and soft start to 95% is 660 µs.
   Allow another 146 µs for R351 and C347 including leakage at
   VSYS = 3.1 V. Include the BLDO2 ramp, the module and final
   settling in the 1 ms budget. See [VTT startup, discharge and contact
   current](termination.md). Probe U306 at R348 and R349. At U303
   verify VTT, VTTREF, VREFCA and VREFDQ through start, load reversals
   and collapse. Check for backfeed with VCC_3V3 low.
3. [U304](https://www.ti.com/lit/ds/symlink/tps3890-q1.pdf) senses
   VCC_3V3 through R334 and R335 and monitors DRAM_PG on MR.
   [U922](https://www.ti.com/lit/ds/symlink/tps3779.pdf) drives PL_OK
   and DDRIO_OK separately. [U923](https://assets.nexperia.com/documents/data-sheet/74AUP1G09.pdf)
   combines them. Its open-drain output goes through R927 to U302 PG
   and U304 MR. Either output can hold MR low. R331 and R333 pull up to
   BLDO2. Fit R332, omit R504. C341 starts charging when both
   conditions are met. Expect a nominal delay of 16.1 ms. Both PMIC PWROK pins share reset. Verify the
   wired connection, levels and timing. Keep restart-on-low disabled
   (U501 0x27 bit 3 and U502 0x1A bit 4). Check the 128 ms U501
   startup monitor and U502's monitor for timeout. A523 requires reset
   low for at least 6 ms with supplies stable. Verify the 24 MHz clock
   within 4 ms of release. Check [DRAM RESET#](../DDR3L/README.md)
   separately.
4. Test slow input ramps, partial brownouts, resets and orderly shutdown.
   Verify AP reset falls before the non-RTC rails collapse. The 3.3 V
   LDO inputs follow VSYS. The AXP717C specifies 200 mV dropout at
   3.3 V. Monitor the actual rails, shed load and shut down before any
   limit is crossed. Require **more than 3.50 V at the LDO inputs**
   under load for a regulated 3.3 V output. Add allowance for tolerance,
   wiring and transient sag. Establish a shutdown threshold with emulators
   across the load range. Neither VOFF nor the cell switch UVLO ensures
   adequate headroom. Capture the USB and panel rails during shutdown.

## Reset margins

Use the [probe map](../DDR3L/probe-map.svg). The three rear pads are
TP901 (+5V), TP902 (ground) and TP903 (+3V3). The front pad TP904
is **an analog input**. U7 pulls it low until its 3.3 V output is ready.
When released, R924 and R928 present 19.6/21.8 of VCC_DRAM to SENSE2.
Expect about 1.251 V there. Use a high-impedance, low-capacitance probe
and compare with TP302. A 1 MΩ input raises the nominal memory trip by
about 2.6 mV. A 10 MΩ input raises it by about 0.26 mV. Keep leakage,
ground error and transient loading in the error budget.

Run `python3 rail_limits.py` in this folder. At 85 °C copper and
a resistor change of up to 65 °C from 25 °C, the calculated static
values are as follows. The extrema allow independent error signs.

| Node or condition | Minimum V | Nominal V | Maximum V |
| --- | ---: | ---: | ---: |
| U302 forced PWM, at sense | 1.36964 | 1.39091 | 1.41231 |
| U7 PFM, at sense, sufficient headroom | 3.24735 | 3.30000 | 3.38609 |
| U304 VCC_3V3 falling at R334 | 3.01771 | 3.06017 | 3.10289 |
| U304 VCC_3V3 rising at R334 | 3.02752 | 3.07777 | 3.12847 |
| U922 VCC_PL falling | 3.11008 | 3.14820 | 3.18647 |
| U922 VCC_PL rising | 3.12579 | 3.16410 | 3.20257 |
| U922 memory falling, referred to R924 | 1.30719 | 1.32135 | 1.33552 |
| U922 memory rising, referred to R924 | 1.31379 | 1.32802 | 1.34227 |

The [calculation](rail_limits.py) applies the divider ratio to the
reference or threshold, then includes the input bias times the upper
resistance. It uses 0.1% initial tolerance, 25 ppm/K for most parts,
10 ppm/K for R921, R925 and R926, and 25 ppm/K for both resistors
in U7’s upper arm. See the fitted parts in the
[BOM](../assembly/bom.csv). Include the [capacitor and feedback
assumptions](bypass.md). Changes to any of these parts require a recheck.

The [DC offset cases](rail_offsets.csv) use 18 µm barrel plating and the
[plotted copper](carrier_drop.py). The 24 cases at each temperature
use [2.40 A at the module](socket.md), 0.50 A at U201, reference and
inactive-lane currents and VTT at 0, +0.60 or −0.60 A. Positive
termination current returns at the module or processor. For the sink
case the processor supplies the additional current. The three source
returns are BT1, BT2 and U501.53. The extra load flag adds core,
radio, hub, MCU and port current. The [peripheral test](radio.md#supply-checks)
and the LDO tests use the same simultaneous return cases. The 1.12 A
peripheral case assigns 0.8 A to U701, 160 mA to U3, 50 mA to U1,
100 mA to the A523 and 10 mA to pull-ups. The divider takes another
25 µA. Temperatures here describe copper sensitivity only.

Use the low-side loss allowances of 12.7 mV from the regulator to the
load, 6.2 mV from the monitor to the load and 6.9 mV from regulator
to monitor at 85 °C. The worst modeled values are 12.20, 5.73 and
6.67 mV respectively. At 105 °C they reach 12.97, 6.09 and 7.09 mV.
Use the [temperature-specific limits](rail_limits.py) for that stress case.
At 85 °C this leaves about 73.9 mV above 1.283 V under
static load and 37.7 mV below 1.45 V at no load. The worst falling
trip clears the minimum by 18.0 mV. The worst rising trip clears the
lowest sensed rail by 20.5 mV. These figures stop at the carrier
lands. With the [connector assumptions](termination.md#settled-voltage-and-current),
reserve another 8.0 mV on VDD and 3.58 mV on ground for the module.
That leaves about **62.4 mV** of static low-side margin and **6.4 mV**
from the falling threshold to the minimum. The [individual contact model](socket.md)
finds more margin under its bus assumptions. Verify current sharing,
additional drop on the module, load steps and probe loading separately.

**Verify brownout timing separately.** U922 has typical 5.5 µs rising,
10 µs falling and 570 µs startup delays at the data sheet conditions.
U7's own PG filters transitions for 30–60 µs during operation and
can trip as low as 90% of its feedback target. TI lists a typical 18 µs
falling delay for U304 at 3.3 V VDD with 5% overdrive and CT open.
Measure the actual response at BLDO2 with C341 fitted. A fast fault can cross a load
limit before reset asserts. Capture the supply and reset together at
the processor for each source, load step and suspend transition.
Confirm controlled shutdown with ample input headroom before dropout.

U304 operates from 1.5 V on BLDO2. The fitted TPS389001-Q1 has a
1.15 V sense threshold. The calculation combines ±1% reference
accuracy, 0.325–0.825% hysteresis and up to 100 nA sense current.
Probe the top of R334. A 10 MΩ probe on the divider tap raises the
nominal trip by 2.25 mV. Keep the tap and CT clean and dry.

C341 is 15 nF C0G, ±5%, 30 ppm/K. For a fully discharged capacitor,
the [TI delay equation](https://www.ti.com/lit/ds/symlink/tps3890-q1.pdf)
gives 11.91–23.97 ms with an assumed ±50 nA of leakage, 1.17–1.29 V
on CT, 0.90–1.35 µA charging and a typical 25 µs offset. Verify short
interruptions, incomplete CT discharge and the time from **last rail
stable** to reset release. The calculated interval starts at the
comparator trips. The 6 ms minimum applies after stabilization.

### Reset levels at TP301

For a settled 1.65–1.95 V BLDO2 supply, [reset_levels](rail_limits.py)
budgets 5 mV of differential supply loss and 5 mV of ground error
between U922, U923 and U304. The independent U302 ground allowance
is 10 mV. With U922 low at 0.25 V or high at 0.8 × VDD, the U923
input margins are 240 and 156 mV. Each input draws at most 0.75 µA.
Keep both push-pull lines separate.

At the low rail limit U304 MR accepts up to 412.5 mV for a low.
Allow 390 mV for U923 sinking 1.9 mA and 400 mV for U302 sinking
1 mA. The corresponding static margins after ground allowance are
**17.5 and 2.5 mV**. R331 alone sources at most 43 µA in this screen.
At 85 °C the largest U302 to U304 ground difference is 1.98 mV in
the 24 cases and 2.02 mV on the finer mesh. These DC examples
exclude the switching edges and return current from an external probe.

For a high, require more than 0.7 × BLDO2 at MR. With 48.41 kΩ maximum
pull-up, allow 0.75 µA off leakage at U923 and 0.10 µA at U302.
An **assumed** further 5 µA for MR, probe and board leakage leaves
202 mV. TI does not specify the MR input current in the threshold table.
Another 10 µA instead of 5 µA would fail this screen. Measure TP301
relative to U304.2. Check independent loss of PL_OK, DDRIO_OK and
U302 PG, verify at least 1 µs MR low to assert reset and repeat
during slow ramps and short interruptions. Check both logic thresholds
again at temperature and with the probe removed.

The [24 LDO cases](ldo_offsets.csv) at 85 °C use CLDO3 at 265.11 mA.
The allocation includes 80 mA at U201, 150 mA at J105, 10 mA at J301,
5 mA at each of the [five CC devices](cc-interlock.md) and 110 µA
in the divider. ALDO3 supplies 100 mA at the processor plus 3.127 mA
for pull-ups and sensing. BLDO2 supplies 40 mA at the processor and
5 mA each at U304 and U922, plus 100 µA at U923. The loads on AVCC and CLDO1 are 50 mA
each and CPUS draws 30 mA. CLDO4 supplies 100 mA to the panel. CLDO2
supplies 20 mA at the connector and 1 mA at U802. The 5 V converter
feeds 215 mA for both LED drivers plus 500 mA for the busy port case.

The load drop combines the largest positive loss with the highest
processor ground. The sensing error includes the ground difference
between the comparator and its lower divider resistor. The calculation
uses 18 µm plating, a 36 µm supply mesh and a 360 µm return mesh.
Repeating at 24 and 285 µm changed each reported voltage by less
than 0.042 mV.

With CLDO3 at 3.201 V the largest loss at the monitor is 4.57 mV.
The [static calculation](rail_limits.py) leaves 67.96 mV for release
and 39.67 mV on a falling rail above the 2.97 V minimum at the load.
R925 and R926 set a nominal 3.148 V falling trip on VCC_PL. With
ALDO3 at 3.234 V the corresponding margins are 28.53 and 27.16 mV.
The PMIC accuracy entries apply at 10 mA. Check regulation at the
actual loads, probe the supervisors and loads together and include
SD-card insertion and both memory populations. A reset loop or
dropout under load fails the test.

At J801.23 the modeled 3.3 V drop is 8.40 mV on the positive feed,
10.87 mV including ground lift. At J801.22 the 1.8 V loss is 2.82 mV
on the feed and 5.28 mV overall. The buffer sees up to 5.11 mV loss.
These are test currents. Verify panel requirements against the sample.

## Processor supply losses

The In3 feeds from U501 to U201 widen to 0.88 mm for AVCC and 0.76 mm
for CLDO1 between the two via fields. The table uses the most distant
electrical point on each supply, equal current per load pin within a
processor rail, and the highest local ground in the 24 return cases.
The first two rows therefore also cover the shorter paths to the
critical AA12, W7 and AG3 balls **for this current distribution**.

| Supply | Test load | Supply drop | With return | Minimum at U501 for this load |
| --- | ---: | ---: | ---: | ---: |
| ALDO4, C526 | 50 mA | 3.61 mV | 7.85 mV | 1.7899 V |
| CLDO1, C531 | 50 mA | 5.53 mV | 9.77 mV | 1.7559 V |
| CPUSLDO, C535 | 30 mA | 3.54 mV | 7.78 mV | 0.9079 V |

These minima only cover calculated DC loss. The ±1% ALDO4 accuracy
at 1.8 V applies **below** 50 mA. CLDO1's ±3% applies at 10 mA.
Both tolerances already use the full allowed range at the most
sensitive balls before any distribution loss. A nominal 1.8 V readback
cannot establish compliance. Measure at C526 and C531 and at the
processor bypass capacitors relative to their own grounds. Include
ripple, oscillator startup, DRAM traffic, eFuse supply state, USB load,
temperature and measurement uncertainty. Check the upper limits at
minimum load too. Do not raise either setpoint by a 100 mV step.

## Circuit breakers

U910–U912 are [TPS259474LRPWR](https://www.ti.com/lit/ds/symlink/tps25947.pdf)
devices. They limit current during startup and **open and latch off**
on a sustained overload after startup. The former TPS259470L could
stay in current regulation until thermal shutdown. The two options
also have different pin 3 and 4 functions. Keep PG and PGTH unused,
as in TI’s electrical test circuit. Pin 10 (ITIMER) is open for the
shortest blanking interval. The dV/dt capacitors remain in place.
A burst above the threshold can interrupt the supply. A 5 A fuse
cannot prevent that interruption.

[The trip screen](cell_drop.py) applies TI equation 5, 3334 / RILM
in ohms, 1% initial tolerance and 100 ppm/K over 60 K. It assumes ±15%
threshold error near 1 A and ±10% near 3 A. TI characterizes nearby
settings. Test the fitted values and the actual pulse lengths.

| Path | RILM | Low, A | Nominal, A | High, A |
| --- | --- | ---: | ---: | ---: |
| U910 charger feed | [R934, 3 kΩ](https://www.digikey.com/en/products/detail/yageo/RC0402FR-073KL/2827586) | 0.930 | 1.111 | 1.299 |
| U911 and U912 individually | [R945, R965, 1 kΩ](https://www.lcsc.com/product-detail/Chip-Resistor-Surface-Mount_UNI-ROYAL-0402WGF1001TCE_C11702.html) | 2.953 | 3.334 | 3.727 |

The 898.256 mA charger case leaves **31.5 mA** to the low estimate.
One bay supplying 3 A alone can trip. Using two bays cannot guarantee
equal sharing. Keep the PMIC charger disabled. The OVLO dividers at
each bay use 499 kΩ over 187 kΩ. U910 uses 38.3 kΩ over 10 kΩ.
Including resistor tolerances, drift and 100 nA input leakage gives
the following static estimates at the switch inputs.

| Condition | Rising, V | Falling, V |
| --- | --- | --- |
| Cell UVLO | 3.4388–3.7903 | 3.1187–3.4674 |
| Cell OVLO | 4.2743–4.5529 | 3.8832–4.1589 |
| VBUS OVLO | 5.6015–6.0283 | 5.0945–5.5012 |

Use current-limited emulators, a protected test load and no cells.
Capture EN, IN, OUT, branch current and VSYS through inrush, starting
both chargers, load steps, unequal bay voltages and single-bay transfer.
Check trip and deliberate recovery after removing the overload. Verify
that other live paths cannot feed back, bypass the charge interlock
or mask a latched-off path. Check that shutdown occurs before any rail
falls below its load minimum. The divider and breaker calculations
do not qualify the assembly for unprotected cells.

## Loaded supply voltage

Rerun [cell_drop.py](cell_drop.py) with `python3 cell_drop.py`.
It solves the DC split between two adjustable **cell emulators**.
The PCB values include both supply paths, the common VBAT path and
ground returns to U501 at 70 °C. [Cell extraction](cell_extract.py)
normalizes the busy, positive VTT case with return at U201 to 1 A.
It holds both U501 BAT lands at equal voltage. Changing the supply
and return meshes from 85 and 360 µm to 61 and 280 µm changed VSYS
by less than 0.065 mV for the 4 V cases with either or both branches
at 60 + 45 mΩ. The terminal voltages are under load.
Each branch includes the 27 mΩ shunt and 12.5 mΩ cold nominal fuse.
The 30 mΩ internal BATFET is typical. Compare two assumptions for the
holder contact pair and switch. Neither bounds a real assembly.

| Terminals, BT1 / BT2 | Contact pair and switch | BT1 / BT2 current at 3 A total | VSYS at PMIC |
| --- | --- | --- | ---: |
| 4.0 / 4.0 V | 20 + 28.2 mΩ | 1.48 / 1.52 A | 3.751 V |
| 4.0 / 4.0 V | 60 + 45 mΩ | 1.49 / 1.51 A | 3.666 V |
| 4.0 / 3.8 V | 60 + 45 mΩ | 2.14 / 0.86 A | 3.565 V |
| 3.8 / 3.8 V | 60 + 45 mΩ | 1.49 / 1.51 A | 3.466 V |
| 4.0 V / open | 60 + 45 mΩ | 3 / 0 A requested | 3.431 V if sustained |

Under the higher resistance assumption even two 3.8 V sources leave
less than 3.5 V at VSYS. A single active branch can trip and latch off
before 3 A. Do not assume either source will share, turn on or sustain
the requested load. The calculation assumes conducting switches with
fixed resistances. It omits reconnect hysteresis, contact bounce, reverse
conduction transients and temperature feedback. Validate those separately
with emulators. See the [battery review](../layout/battery-and-models.md)
and [independent input sensing](charge-sense.md) for the two chargers.

A separate **4.69 A DC stress case** compares the positive copper alone.
Current at the PMIC system pins feeds 1.38 A into U302, 1.12 A into L901,
0.67 A into U7, 0.50 A into U502, 0.02 A into U303 and 1.00 A back to
other U501 inputs. The [input model](input_drop.py) uses 70 °C copper,
18 µm barrel plating and a 65 µm supply mesh. It gives 10.51 mV
from U501 to U302 and 38.72 mW of VSYS loss. Driving VBAT from both
switch outputs at equal potential and drawing 2.345 A per BAT pin
gives a separate peak of 25.25 mV. Refining the mesh to 50 µm changed
those two drops by less than 0.025 mV. Do not add the stress cases
to the table or use them as current ratings. Check the regulator,
battery path, actual plating, temperature rise and local grounds.

For the 85 °C 5 V load case, the two lighting channels take 140 and
75 mA. U4 takes 500 mA. The positive drop from U901 to L801 is
6.89 mV and to L3 is 8.32 mV. The separate VBUS case uses 1.0 A
at U501 and 898.256 mA at U910. The estimated positive losses
from J101 are 12.87 and 5.25 mV respectively. See the
[charger branches](charge-sense.md#static-estimates). Do not request
these currents without verifying Type-C source indication and limits.

## Read-only firmware check

[pmic_readback.h](pmic_readback.h) is a conservative static bench
profile after board-specific initialization. It does no programming.
Provide a callback that reads a fresh byte at a 7-bit address and returns
a negative value on error. Use the verified U502 address (0x36 or 0x37).
U501 uses 0x34. The bus must be stable. Prevent concurrent PMIC changes
and use timeouts. Pass a separately qualified PMIC input ceiling in mA.

```c
struct bp_result r =
    bp_check_power(read_byte, bus, axp323_address, ceiling_ma, BP_BOOT);
```

Record the first failure's status, address, register and raw value.
Stop the test on a mismatch. Preserve fault flags. A full match takes
43 reads, including a second sample of dual phase and charger control.
The reads are sequential, so independently monitor interrupts, rails
and CC. Repeat on each change of power state. `BP_MATCH` says only
that these samples met this profile.

The bench screen assumes forced PWM on U501 and FCCM on U502 because
the electrical accuracy tables specify those operating conditions.
It checks SYS at 940–950 mV, CPUS at 950 mV, CPUL and both CPUB codes
at 940–1200 mV, DNR at 940–1050 mV and DCDC3_AUX at 1200–1500 mV.
Allow for the ±30 mV core tolerance and ground offsets. Confirm PWM,
power sequencing and permissible voltages with the vendor before
writing a boot profile. Check any other operating mode separately.

Both preflight modes expect CLDO2 and CLDO4 disabled. Confirm
U501 register 0x91 bits 1 and 3 are clear at startup, including
the factory state before software can intervene. The masked readback
(0x1F) must be 0x15. The CLDO2 and CLDO4 setpoints are 1.8 V and
3.3 V respectively (codes 13 at 0x9C and 28 at 0x9E). The preflight
will report an enable mismatch with the panel powered. Complete
bench preflight with the panel off. See [display bring-up](display.md).

Use `bp_read_vsys(read_byte, bus, &mv)` separately to compare the U501
ADC with an instrument. Check for `BP_MATCH` before using the unsigned
result. It reads 0xC0 bit 3 before and after C8 (high six bits) and C9
(low byte) per AXP717C sections 6.11 and 6.14.2. The scale is nominally
1 mV per count. The function leaves the reset-default disabled channel
alone and returns `BP_ADC_DISABLED` if it sees the channel off. Arrange
for a settled conversion before reading. Compare against a calibrated
meter and scope. A slow sample can be stale and will miss fast droops.

Run the synthetic tests from this folder without connecting hardware.

```bash
work=$(mktemp -d)
cc -std=c11 -Wall -Wextra -Wconversion -Werror -Wpedantic -O2 test_pmic.c -o "$work/readback"
"$work/readback"
```

The tests exercise all 64 CC state codes against all 64 current codes,
bus errors at every position, mismatched phases, wrong enables, mode
and voltage errors, fault flags and changes between samples. They also
exercise all 14-bit VSYS codes and both ADC enable checks.

## USB and external charger branch

* J101 is a 5 V sink. R121 and R122 connect the two CC pins to U501.
  Check sink termination even with a discharged system. Verify
  attach, detach and current changes in both orientations. Confirm
  0x0B, 0xE1, 0xE3 and 0xE7 against the actual revision. U501 0x17
  codes mean 100 + 50 × N mA per the register table and
  [Linux implementation](https://github.com/torvalds/linux/blob/master/drivers/power/supply/axp20x_usb_power.c#L325-L330).
  Confirm by measurement. Default USB current, configured current,
  suspend limits and advertisement changes require explicit handling.
* `BP_AUX_LOAD_PREFLIGHT` applies only to tests with emulators. It
  requires a 3 A sink attachment (0xE7 low six bits 0x33), VBUS good
  and a PMIC input limit ≤1 A. The separate U910 path bypasses the
  PMIC input limiter. Budget its current plus transients and tolerances
  independently. R934 sets about 1.11 A nominal. A CC indication alone
  cannot qualify the source, cable, charging circuit or input protection.
* U918 senses VBUS. U919 and U920 also pull U918's manual reset low
  when the CC indication is lost. Either event clears the request in
  U917. Follow the [USB-C interlock procedure](cc-interlock.md) and
  measure timing at the cable and at the loads. Confirm PD21 stays low
  through boot, reset, suspend and fault handling. Measure that a lost
  input clears the latch even with PD21 held high. During an authorized
  emulator test require stable input and CC for ≥50 ms and a fresh
  low interval ≥2 ms before evaluating a new request. Clear the request
  before any power or role change. Check short disconnects, CC changes
  with VBUS still high, stuck firmware and fresh adapter insertion.
  The hardware threshold circuit cannot set U501's input limit. Monitor
  CC continuously and check the total port current during downgrades.
  Keep charging disabled until these faults and all
  [cell tests](../layout/battery-and-models.md) are independently resolved.
* Check U102's PB11 VBUS detection against J101 and R123/R124/C122,
  U901 boost current and U7 startup at TP903 and TP904. With U1's strap
  pins high impedance, observe U8, U3 RESET_N, VBUS_DET and both U4
  enables as the hub starts. Check USB-A inrush and available current
  under worst-case input, radio and display load. Validate keyboard
  enumeration and suspend. Keeping host wake active requires the
  downstream supply and a valid standby power budget.
