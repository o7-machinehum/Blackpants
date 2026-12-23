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
| Feed to pin 203 | R336, C331.1, R346 | 10 mΩ followed by a local 22 µF reservoir and 25 mΩ to the land |
| Feed to pin 204 | R337, C336.1, R347 | Same circuit at the opposite row |
| Carrier feedback | R338.1 and R339.1 | Separate sense traces from the socket lands for 203 and 204 |
| Trim output | U305.1 or R340.2 | Check output headroom through power transitions |
| Enable | R348.2 and C347.1 | VTT_EN and delayed DRAM_EN |
| Discharge | R349.2 and R350 | Q301 gate and 1.5 Ω discharge load |

Use Kelvin measurements across R346 and R347 for the two currents.
The 25 mΩ parts develop only 7.5 mV at 300 mA. Calibrate the resistance
between the actual probe locations. Avoid loading the summing nodes
at U303.5 and U305.3 or U305.4. Use local ground springs and do a second
voltage measurement **on the installed module**. The carrier sees the
board side of the connector. It cannot measure the contact drop.

## Circuit

[TPS51206](https://www.ti.com/lit/ds/symlink/tps51206.pdf) senses
VCC_DRAM at U303.1. C342 feeds the local fast response to U303.5.
Fit [18 pF C0G](https://www.fhcomp.com/en/product_info/?prod_code=0402CG180J500NT)
at C342. The other feedback capacitor, C344, remains 10 nF C0G.
R338 and R339 sample the average of both socket lands there at DC.
A second divider, R341 and R342, feeds U305.3. R343 and R344 provide
half the local memory supply to U305.4. At low frequencies U305
adjusts the voltage through R340 until the two samples agree within
component errors. R345 and C344 limit the correction bandwidth.
An excessive VTT drives U305.1 high, which raises the sensed
voltage and reduces the regulator drive.

[Micron's 8 GB data sheet](https://www.mouser.com/datasheet/2/671/mict_s_a0001162580_1-2290703.pdf#page=13)
specifies a DC tolerance of ±(20 mV + 1% of VDD) from half VDD at the module, or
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
| −20 °C | 25 µm | 2.858 mΩ | 3.338 mΩ | 3.221 mΩ |
| 85 °C | 18 µm | 4.668 mΩ | 5.796 mΩ | 5.621 mΩ |
| 110 °C | 15 µm | 5.350 mΩ | 6.883 mΩ | 6.694 mΩ |

These are estimates from the carrier copper, without parts or contacts.
Both branches share the mutual resistance measured in the model from
U303.3 to the R336.1 and R337.1 port pair. [vtt_extract.py](vtt_extract.py)
uses the X2 plots with each electrode scaled to 64% of both land
dimensions. The table uses the 26 µm mesh. All three branch checks
changed by less than 0.017 mΩ when repeated at 50 µm. Use the approved stack and measured plating for signoff.
The temperatures probe resistance variation. Micron's example specifies
0–70 °C ambient and a separate case temperature limit.

The sweep combines 1.283, 1.35 and 1.45 V with −600, 0 and +600 mA.
Each VTT contact has 0, 30 or 60 mΩ resistance. Each branch combines
[10 mΩ in 0603](https://jlcpcb.com/partdetail/YAGEO-PE0603FRM070R01L/C858575) and
[25 mΩ in 0805](https://www.lcsc.com/datasheet/C2144832.pdf). The 35 mΩ total is varied
by ±1.75%, allowing 1% tolerance and 75 ppm/K over 100 K.
The other independent limits include the following allowances.

* R338, R339, R341 and R342 each have ±0.35% including 100 K of drift.
  [R343 and R344](https://www.lcsc.com/datasheet/C19690117.pdf) each use
  2 kΩ, 0.02%, with a combined ±0.12% allowance including drift.
  R340 has ±2%, R345 ±0.6%.
* U303 has ±30 mV at less than 1 A and ±100 nA at its sense input.
  Allow 0.4 mV more for the difference in reference sampling points.
  The [carrier supply mesh](rail_offsets.csv) gives 0.353 mV or
  less at 85 °C and up to 0.375 mV in the 105 °C sensitivity case.
* The [OPA334](https://www.ti.com/lit/ds/symlink/opa335.pdf#page=3)
  gets a combined 120 µV input error allowance. This covers 5 µV
  initial offset, 5 µV drift over 100 K, input current into about
  1.1 kΩ per side, common-mode and open-loop gain errors at 110 dB
  and supply sensitivity of 2 µV/V. Keep both inputs between −0.1 V
  and VSYS minus 1.5 V. Check output swing and thermal gradients.

Across **1,990,656 cases**, the largest settled contact current is
434.77 mA rounded up. The trim output spans 0.321–1.046 V. The
magnitude of the voltage error at the common module node reaches
19.30 mV relative to the carrier's half-rail sample. Add 1.0 mV for
the difference between that sample and the carrier supply lands.
Also reserve half the sum of 8.0 mV for 2.4 A through 18 VDD contacts
and 3.58 mV for 3.1 A through 52 VSS contacts. The two grounded SPD
address pins do not count as returns. This assumes internally common
rails and a 60 mΩ limit on every intact supply and return contact. The
[per-contact analysis](socket.md) also checks current crowding. A
resistance limit alone does not rule it out.

The total is **26.082 mV** against 32.83 mV at the lowest supply.
That leaves about **6.748 mV** for unmodelled DC effects. Verify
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
±2% resistor and ±5.4% capacitor variation including temperature,
up to 10 Ω switch resistance, ±2.1 µA direct control leakage and
±100 nA at U302.8. From a fully discharged capacitor, the rising
threshold estimate is 33.89–145.21 µs. Allow another 220 µs for enable
and 440 µs to 95% output. The falling threshold estimate from full
charge is 565.69–1,245.56 µs. A partial restart has different timing.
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
python3 -B -m unittest test_termination test_vtt_loop
python3 -B vtt_step.py "$OPA334_ARCHIVE" --stress --jobs 4 > /tmp/d3-vtt.csv
python3 -B vtt_loop.py "$OPA334_ARCHIVE" -j 4 --compare > /tmp/d3-loop.csv
python3 -B vtt_loop.py "$OPA334_ARCHIVE" -j 4 --compare --stress > /tmp/d3-loop-stress.csv
python3 -B vtt_loop.py "$OPA334_ARCHIVE" -j 4 --compare --reverse > /tmp/d3-reverse.csv
python3 -B vtt_loop.py "$OPA334_ARCHIVE" -j 4 --compare --reverse --stress > /tmp/d3-reverse-stress.csv
python3 -B vtt_loop.py "$OPA334_ARCHIVE" -j 4 --compare --edges > /tmp/d3-edges.csv
python3 -B vtt_loop.py "$OPA334_ARCHIVE" -j 4 --bus > /tmp/d3-bus.csv
```

The [256 trials](vtt_steps.csv) vary the following conditions.

* Use 0.5, 1.2 or 4.7 µF on the module, plus a 47 µF stress case.
  None is a specification for a particular stick. Contact 203 has
  0.1 or 60 mΩ and 204 has 60 mΩ. The two 203 resistors have the
  lower tolerance extreme, the 204 resistors the higher one.
* Start with no load. Apply +I, reverse to −I, reverse to +I again,
  then remove the load. Use linear 1 and 5 µs edges. Delay and ramp
  VCC_DRAM by 33 and 180 µs at 4.5 V input, or 366 and 440 µs at
  3.1 V. Drop VCC_DRAM 565 µs after disabling VTT. The ramps are
  prescribed. The simulation does not start a real buck or PMIC.
* Model U303 as a limited transconductance with ±30.4 mV setpoint
  error, 2 A limiting and a 0.145 Ω compliance estimate. For the four
  22 µF parts, pair 14.3 µF each with 160 S and 92 ns, and 26.5 µF
  each with 85 S and 132 ns. [R350](https://www.lcsc.com/datasheet/C7084861.pdf)
  plus Q301 is 1.395 or 1.785 Ω. The 1.5 Ω resistor has a 7% allowance
  including temperature. The switch adds 0 or 180 mΩ.
  The resistance tree approximates the 85 °C mesh. Inductances, ESR,
  regulator gain and delays are sensitivity assumptions. TI's
  [loop data](https://www.ti.com/lit/ds/symlink/tps51206.pdf#page=8)
  cover different conditions. This exercise cannot establish stability.

| Module capacitance | Load magnitude | Peak on one pin | Peak step error | Late interval error | Last crossing after edge starts |
| --- | ---: | ---: | ---: | ---: | ---: |
| 0.5–4.7 µF | 390 mA | 313 mA | 26.47 mV | 12.82 mV | No crossing |
| 0.5–4.7 µF | 600 mA | 477 mA | 40.65 mV | 19.59 mV | 7.25 µs |
| 47 µF | 390 mA | 290 mA | 20.54 mV | 12.85 mV | No crossing |
| 47 µF | 600 mA | 445 mA | 31.69 mV | 19.62 mV | No crossing |

Values round upward. The time column uses the smallest DC allowance,
32.83 mV, as a reference for transient recovery. Micron does not
specify this as an allowed pulse duration. Late intervals are the
last 20 µs of each dwell. Errors use half the prescribed supply and
exclude the separate DC rail allowances. The dynamic experiment uses
nominal feedback components. During startup the error reaches 45.29 mV
but stays below 15.10 mV from the end of the ramp to the first step.
After control release, 83.24 mV can remain at the module when VCC_DRAM
starts falling. The calculated discharge peak reaches 514 mA through the discharge path.
Test residual charge and leakage into an unpowered rail.

### Feedback and load reversal

[vtt_loop.py](vtt_loop.py) compares C342 at 18 pF with its former
10 nF value. It uses the same U303 approximation as the transient
study. TI lists [PSpice and TINA-TI models](https://www.ti.com/product/TPS51206#design-tools-simulation)
for the regulator. This calculation uses neither. The numbers below
describe sensitivity to the assumed controller response.

The AC probe sweeps 1 Hz to 100 MHz with VTT enabled, discharge off
and −600, 0 or +600 mA applied. For the regulator measurement hold
the trim input at its operating point. For the trim measurement keep
the regulator closed. Check both loop gains, operating points and
crossings. The first 384 cases per value use nominal feedback parts.
The 1,536 stress cases cross the gain and pole assumptions independently,
use 0.5 and 47 µF on the card and apply opposite ±5% errors to C342
and C344. Assumed input capacitance moves from 6 pF to 3 or 9 pF.

| C342 | Population | Minimum regulator phase margin | Minimum trim phase margin |
| --- | --- | ---: | ---: |
| 10 nF | Nominal | 100.29° | 87.76° |
| 10 nF | Stress | 95.59° | 86.94° |
| 18 pF | Nominal | 61.78° | 94.64° |
| 18 pF | Stress | 62.47° | 94.53° |

With 18 pF, the model has one unity crossing per loop. The primary
crosses at 68–372 kHz and the trim at 1.67–1.84 kHz. Peak sensitivity
is 1.425 rounded up. Where the model reaches −180°, the smallest
gain margin is 24.0 dB. The smaller C342 trades primary phase margin
for smaller step errors at the module. Measure both loops.

The separate reversal test starts at +600 mA and changes to −600 mA
in 1 µs. The 92 nominal cases vary module bypass from 0.15 to 100 µF,
contact resistance and carrier capacitance. The 256 stress cases use
eight intermediate capacitances from 4.7 to 33 µF, the larger contact
imbalance, both offset signs and the controller and feedback extremes
above. For 18 pF the peak contact currents are 490.1 and 495.8 mA,
respectively. At 10 nF they were 500.9 and 469.3 mA. Neither choice
guarantees a safe current under arbitrary loading.

### Faster edges

The last experiment varies the reversal time and widens the controller
range to 55–200 S and 92–162 ns. It uses 0.5, 4.7, 12 and 47 µF on
the card, both contact assumptions and both carrier capacitances,
with the higher supply and +30.4 mV offset. Each entry shows the
worst modeled peak and the number of cases above 500 mA out of 128.

| Edge | Fitted 18 pF | Previous 10 nF |
| ---: | ---: | ---: |
| 0.1 µs | 578.0 mA, 20 | 573.3 mA, 16 |
| 0.5 µs | 524.6 mA, 4 | 479.2 mA, 0 |
| 1 µs | 509.6 mA, 2 | 479.2 mA, 0 |
| 5 µs | 447.1 mA, 0 | 477.4 mA, 0 |

The 500 mA comparison uses the published current rating. No transient
overload allowance was established. The peak voltage error reached
52.54 mV with 18 pF and 62.34 mV with 10 nF. Review the [clock enable
replay](../DDR3L/channel/README.md#vtt-variation-and-cke) and check both
the receiver voltage and socket currents with a characterized load.

### Estimated command load

The diagrams for raw cards B and F in [JEDEC 21-C, 4.20.18, release 18A](https://e2e.ti.com/cfs-file/__key/communityserver-discussions-components-files/716/1263.JEDEC_5F00_SODIMM_5F00_DDR3_5F00_4_5F00_20_5F00_18R18A.pdf#page=38)
show 36 Ω address and control terminations. Verify the installed module.
The 30 Ω cases below probe sensitivity to a heavier load.

[stepmargin.py](../DDR3L/channel/stepmargin.py) solves the A523
CA_34_DDR3 output curves against each termination at DC. The one-rank
calculation uses 24 individual outputs plus CKE. The two-rank case uses
26 plus CKE, which drives two terminations in parallel. R309 varies from
4,653 to 4,747 Ω. Test both logic levels with all outputs alike, zero
path resistance, ±5% terminations, all three driver corners and 1.283,
1.380 and 1.450 V supplies. VTT is half the rail or 60 mV either side.
Positive current flows from VTT into the module.

| Termination | One rank, mA | Two ranks, mA |
| --- | ---: | ---: |
| 36 Ω | −303.90 to +318.02 | −332.52 to +348.31 |
| 30 Ω | −333.10 to +350.17 | −363.92 to +382.93 |

These static extremes motivate the ±390 mA experiment. They need not
be legal commands and exclude switching, leakage and backfeed. Retain
the ±600 mA qualification load and the 500 mA limit per contact.

The `--bus` sweep with C342 at 18 pF uses the same four edge times
and controller range as the faster-edge test. Reverse the load in
both directions at 1.283 V and 1.450 V with both signs of the 30.4 mV
regulator offset. Each row gives separate maxima across 1,024 cases.

| Reversal time | Peak in one contact | Peak error at the module |
| ---: | ---: | ---: |
| 0.1 µs | 376.53 mA | 34.255 mV |
| 0.5 µs | 349.70 mA | 29.033 mV |
| 1 µs | 336.90 mA | 28.798 mV |
| 5 µs | 290.97 mA | 27.100 mV |

The 4,096 cases stayed below the contact rating. The highest voltage
error occurred at the lower supply about 0.14 µs into the reversal,
before the separate 6.79 mV rail allowance. The module's DC limit at
this voltage is 32.83 mV. Obtain its transient limits and measure
error duration at the module. Check [CKE](../DDR3L/channel/README.md#vtt-variation-and-cke)
and VREF at the same time.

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
