# Termination at J301

The two VTT contacts on [sheets 14 and 15](review.pdf#page=14) are
separate on the carrier. The module joins them. Use an unmodified
DDR3L module with the correct key, 1.35 V rating, 4 Gbit ×8 DRAMs
and the expected [SPD organization](../DDR3L/README.md).
Insertion and removal require all supplies off and discharged.

## Paths and measurement points

| Function | Front side point | Check |
| --- | --- | --- |
| VCC_DRAM | TP302 and R343.1 | Measure the buck output and the reference divider feed |
| U303 output | R337.1 | Common output before the split |
| Feed to pin 203 | R336, C331.1, R346 | 10 mΩ followed by a local 22 µF reservoir and 22 mΩ to the land |
| Feed to pin 204 | R337, C336.1, R347 | Same circuit at the opposite row |
| Carrier feedback | R338.1 and R339.1 | Separate sense traces from the socket lands for 203 and 204 |
| Trim output | U305.1 or R340.2 | Check output headroom through power transitions |
| Enable | R348.2 and C347.1 | VTT_EN and delayed DRAM_EN |
| Discharge | R349.2 and R350 | Q301 gate and 1.5 Ω discharge load |

Use Kelvin measurements across R346 and R347 for the two currents.
The 22 mΩ parts develop only 6.6 mV at 300 mA. Calibrate the resistance
between the actual probe locations. Avoid loading the summing nodes
at U303.5 and U305.3 or U305.4. Use local ground springs and do a second
voltage measurement **on the installed module**. The carrier sees the
board side of the connector. It cannot measure the contact drop.

## Circuit

[TPS51206](https://www.ti.com/lit/ds/symlink/tps51206.pdf) senses
VCC_DRAM at U303.1. C342 feeds the local fast response to U303.5.
R338 and R339 sample the average of both socket lands there at DC.
A second divider, R341 and R342, feeds U305.3. R343 and R344 provide
half the local memory supply to U305.4. At low frequencies U305
adjusts the voltage through R340 until the two samples agree within
component errors. R345 and C344 limit the correction bandwidth.
An excessive VTT drives U305.1 high, which raises the sensed
voltage and reduces the regulator drive.

[Micron's 8 GB data sheet](https://www.mouser.com/datasheet/2/671/mict_s_a0001162580_1-2290703.pdf#page=13)
specifies ±(20 mV + 1% of VDD) from half VDD at the module, or
±33.5 mV at 1.35 V, and up to 600 mA in either direction.
The [TE socket](https://www.te.com/en/product-2-2013289-1.html)
is rated 0.5 A per contact. In a sensitivity case with 60 mΩ per
contact and equal currents the drop is 18 mV. The connector's
low-level resistance test does not qualify its dynamic behavior.
Use the actual module's tighter requirements where applicable.

## Settled voltage and current

[termination.py](termination.py) solves both summing nodes, the amplifier,
the common feed, two independent lands and the module node in regulation.
It includes the sense currents and permits an ideal zero-ohm contact.
Use Python 3.10 or later and NumPy.

```bash
OPENBLAS_NUM_THREADS=1 python3 -B termination.py
python3 -B -m unittest test_termination
```

| Copper sensitivity | Barrel plating | Shared feed | Branch to 203 | Branch to 204 |
| --- | ---: | ---: | ---: | ---: |
| −20 °C | 25 µm | 2.876 mΩ | 3.818 mΩ | 3.702 mΩ |
| 85 °C | 18 µm | 4.696 mΩ | 6.510 mΩ | 6.335 mΩ |
| 110 °C | 15 µm | 5.373 mΩ | 7.643 mΩ | 7.455 mΩ |

These are estimates from the carrier copper, without parts or contacts.
Both branches share the mutual resistance measured in the model from
U303.3 to the R336.1 and R337.1 port pair. The 85 °C case uses a 26 µm
mesh. The branch sums changed by less than 0.005 mΩ between the 50 and
26 µm meshes. Use the approved stack and measured plating for signoff.
The temperatures probe resistance variation. Micron's example specifies
0–70 °C ambient and a separate case temperature limit.

The sweep combines 1.283, 1.35 and 1.45 V with −600, 0 and +600 mA.
Each VTT contact has 0, 30 or 60 mΩ resistance. Each 32 mΩ branch has
±2.2% component variation including temperature. The
[WSL0603 data sheet](https://www.vishay.com/docs/30100/wsl.pdf#page=2)
gives ±110 ppm/K at both values. Verify the manufacturing revision.
The other independent limits include the following allowances.

* R338, R339, R341 and R342 each have ±0.35% including 100 K of drift.
  [R343 and R344](https://industrial.panasonic.com/ww/products/pt/high-precision-chip-resistors/models/ERA2VRW2201X)
  each have ±0.15% including drift. R340 has ±2%, R345 ±0.6%.
* U303 has ±30 mV at less than 1 A and ±100 nA at its sense input.
  Allow 0.4 mV more for the difference in reference sampling points.
  The [carrier supply mesh](rail_offsets.csv) gives at most 0.353 mV.
* The [OPA334](https://www.ti.com/lit/ds/symlink/opa335.pdf#page=3)
  gets a combined 120 µV input error allowance. This covers 5 µV
  initial offset, 5 µV drift over 100 K, input current into about
  1.1 kΩ per side, common-mode and open-loop gain errors at 110 dB
  and supply sensitivity of 2 µV/V. Keep both inputs between −0.1 V
  and VSYS minus 1.5 V. Check output swing and thermal gradients.

Across **1,990,656 cases**, the largest settled contact current is
440.35 mA rounded up. The trim output spans 0.320–1.048 V. The
magnitude of the voltage error at the common module node reaches
19.54 mV relative to the carrier's half-rail sample. Add 1.0 mV for
the difference between that sample and the carrier supply lands.
Also reserve half the sum of 8.0 mV for 2.4 A through 18 VDD contacts
and 3.58 mV for 3.1 A through 52 VSS contacts. The two grounded SPD
address pins do not count as returns. This assumes internally common
rails and a 60 mΩ limit on every intact supply and return contact. The
[per-contact analysis](socket.md) also checks current crowding. A
resistance limit alone does not rule it out.

The total is **26.33 mV** against 32.83 mV at the lowest supply.
That leaves about **6.50 mV** for unmodelled DC effects. Verify
distribution inside the stick, solder joints, ageing and module
ground offsets. An open contact can put 600 mA through one terminal.
The circuit has no per-contact loss detector.

## Sequence

U306 follows BLDO2. A high input feeds VSYS through R348 to the
[TPS51206](https://www.ti.com/lit/ds/symlink/tps51206.pdf#page=11)
S3 and S5 inputs and enables the [OPA334](https://www.ti.com/lit/ds/symlink/opa335.pdf#page=9).
It also turns Q301 off. R351 and C347 then charge from the enable
signal. U302 MODE follows BLDO2 directly. On release of BLDO2,
the [TMUX1136](https://www.ti.com/lit/ds/symlink/tmux1136.pdf)
turns Q301 on through R349 and pulls the control signal low. R350
discharges the common output. The RC delay keeps U302 enabled
briefly. Check [rail sequencing](power.md) separately, including
the 1 ms startup budget, the first boot after attaching a supply,
the residual voltage during a brief off cycle and loss of VSYS.
The discharge depends on having control power.

The [buck](https://www.ti.com/lit/ds/symlink/tps628304.pdf#page=6)
delay calculation uses 3.1–4.5 V, 0.35–0.8 V enable thresholds,
±2% resistor and ±2.4% capacitor variation including temperature,
up to 10 Ω switch resistance, ±2.1 µA direct control leakage and
±100 nA at U302.8. From a fully discharged capacitor, the rising
threshold estimate is 35–141.1 µs. Allow another 220 µs for enable
and 440 µs to 95% output. The falling threshold estimate from full
charge is 583.6–1,210.2 µs. A partial restart has different timing.
The OPA334 requires more than 75% of VSYS at EN. Its offset during
the first auto-zero cycle is unspecified. TI gives 150 µs typical.
BLDO2 rise and final supply settling need separate measurements.

## Dynamic tests

[vtt_step.py](vtt_step.py) combines TI's amplifier model with an
approximation of the carrier and module. For reproduction, obtain
[TI SBOM272B](https://www.ti.com/lit/zip/sbom272b) and use ngspice
(tested with version 47). The program verifies the model member
before use. The included OPA2334 subcircuit models a channel of
either the single or dual part according to TI. The library remains
external.

```bash
export OPA334_ARCHIVE=/path/to/sbom272b.zip
python3 -B -m unittest test_termination
python3 -B vtt_step.py "$OPA334_ARCHIVE" --stress --jobs 4 > /tmp/d3-vtt.csv
```

The [256 trials](vtt_steps.csv) vary the following conditions.

* Use 0.5, 1.2 or 4.7 µF on the module, plus a 47 µF stress case.
  None is a specification for a particular stick. Contact 203 has
  0.1 or 60 mΩ and 204 has 60 mΩ. The two 203 resistors have the
  lower tolerance extreme, the 204 resistors the higher one.
* Start with no load. Apply +I, reverse to −I, reverse to +I again,
  then remove the load. Use linear 1 and 5 µs edges. Delay and ramp
  VCC_DRAM by 34 and 180 µs at 4.5 V input, or 362 and 440 µs at
  3.1 V. Drop VCC_DRAM 580 µs after disabling VTT. The ramps are
  prescribed. The simulation does not start a real buck or PMIC.
* Model U303 as a limited transconductance with ±30.4 mV setpoint
  error, 2 A limiting and a 0.145 Ω compliance estimate. For the four
  22 µF parts, pair 14.3 µF each with 160 S and 92 ns, and 26.5 µF
  each with 85 S and 132 ns. R350 plus Q301 is 1.50 or 1.68 Ω.
  The resistance tree approximates the 85 °C mesh. Inductances, ESR,
  regulator gain and delays are sensitivity assumptions. TI's
  [loop data](https://www.ti.com/lit/ds/symlink/tps51206.pdf#page=8)
  cover different conditions. This exercise cannot establish stability.

| Module capacitance | Load magnitude | Peak on one pin | Peak step error | Late interval error | Last crossing after edge starts |
| --- | ---: | ---: | ---: | ---: | ---: |
| 0.5–4.7 µF | 390 mA | 293 mA | 34.15 mV | 12.76 mV | 8.19 µs |
| 0.5–4.7 µF | 600 mA | 451 mA | 52.51 mV | 19.47 mV | 25.59 µs |
| 47 µF | 390 mA | 313 mA | 30.15 mV | 12.78 mV | No crossing |
| 47 µF | 600 mA | 481 mA | 46.41 mV | 19.50 mV | 30.48 µs |

Values round upward. The time column uses the smallest DC allowance,
32.83 mV, as a reference for transient recovery. Micron does not
specify this as an allowed pulse duration. Late intervals are the
last 20 µs of each dwell. Errors use half the prescribed supply and
exclude the separate DC rail allowances. The dynamic experiment uses
nominal feedback components. During startup the error reaches 49.10 mV
but stays below 19.12 mV from the end of the ramp to the first step.
After control release, 67.79 mV can remain at the module when VCC_DRAM
starts falling. The calculated discharge peak reaches 478 mA.
Test residual charge and leakage into an unpowered rail.

## Qualification hold

This is a custom two-loop circuit. Validate the complete control loop and
the contact currents on hardware before production. Test source and sink
load steps, simultaneous switching, the capacitance of each qualified
module, light load, rapid power cycling and dropout. Check phase and
gain margin with the actual MLCC bias, mounting inductance and ESR.
Record both transient and settled errors. Check current through each
socket contact and obtain the manufacturer's pulse limits. Compare the
module reference regulators and local VREF pins separately. Review
temperature at U303, Q301 and R350 with repeated transitions.
Keep the cell holders empty and use current-limited emulators during
initial qualification.
