# J301 current sharing and refresh load

**Bench qualification required.** The [TE socket](https://www.te.com/en/product-2-2013289-1.html)
has a 500 mA per-contact rating. Its [108-78493 specification](https://www.te.com/commerce/DocumentDelivery/DDEController?Action=srchrtrv&DocFormat=pdf&DocLang=English&DocNm=108-78493&DocType=Specification+Or+Standard&PartCntxt=2-2013289-1)
section 3.5.2 uses a low-level, paired measurement divided by two, with
50 mΩ initial and 60 mΩ final limits. That test does not bound the
spread of individual contacts or rate a pulse. Measure actual mating
pairs and confirm the allowed current with TE before release.

## Shared clock enable

AH27 drives both CKE contacts. A second rank can stay in standby
during an ordinary refresh of the first. It cannot independently
enter power-down. All eight chips of a rank see refresh even though
the board uses only four data bytes.

[Micron, table 15 and notes](https://www.mouser.com/datasheet/2/671/mict_s_a0001162580_1-2290703.pdf#page=16)
gives operating patterns at the 1600 MT/s grade for an 8 GB Rev. E
module. IDD5B includes one rank in slow-exit precharge power-down.
Use the values below as estimates for load tests. They are neither
instantaneous peak currents nor measurements at 336 MHz.

| Test pattern | Calculation in A | Module estimate |
| --- | --- | ---: |
| IDD5B with the other rank in power-down | Published condition | 2.024 A |
| One rank refreshing | 2.024 − 0.288/2 | 1.880 A |
| Same with the second in precharged standby | 1.880 + 0.464/2 | 2.112 A |
| Same with the second in active standby | 1.880 + 0.608/2 | 2.184 A |
| Both ranks refreshing | 2 × 1.880 | 3.760 A |
| Refresh concurrent with an IDD7 read pattern | 1.880 + 1.904 − 0.288/2 | 3.640 A |

Use the supplier's current tables for the actual die and board.
For example, [SK hynix, p. 52](https://www.alldatasheet.com/html-pdf/533760/HYNIX/HMT41GS6AFR8A-PB/8574/52/HMT41GS6AFR8A-PB.html)
gives 1.808 A for IDD5B of HMT41GS6AFR8A at the 1600 grade.
The 4 GB single-rank example on the same page gives 1.600 A.

The [DC cases](rail_offsets.csv) allocate **2.40 A** to the module.
With 500 mA at the processor, about 83 mA in references and idle
lanes, and up to 600 mA more for termination or driving, U302 supplies
2.983–3.583 A. [TI](https://www.ti.com/lit/ds/symlink/tps628304.pdf#page=5)
rates the output at 4 A. Substituting 3.760 A would give 4.943 A at
the upper allocation, above the continuous rating. The 5 A minimum
high-side current limit applies to [switch peaks including ripple](bypass.md#inductors-and-switch-current).
Do not rely on that protection to regulate a sustained overload.

During characterization, separate refresh commands and keep both
ranks quiet during each refresh. Capture both rank selects, CKE,
commands, ODT, L301 current and the voltage on the module. Test the
transition in and out of refresh, consecutive refreshes, activate and
read bursts, high-temperature refresh and power-state changes.
Compare the command capture with the [quiet refresh profile](../DDR3L/README.md#refresh-and-current-sharing).
Confirm the controller can meet these restrictions and all timing
limits. If it cannot, qualify the measured overlaps and buffer
charge or change the supply before releasing the two-rank build.

## Supply and return contacts

There are 18 VDD fingers and 52 VSS fingers. Pins 197 and 201 are SPD
straps and carry no assigned return current. VSS includes up to 600 mA
of termination current and 21.2 mA from idle-byte bias in addition to
the module load. The 10 mA SPD allocation returns uniformly as a fixed
background load on those 52 lands. See the separate [VTT sharing model](termination.md)
for contacts 203 and 204.

The highest modeled current occurs at **124 on VDD and 196 on VSS**
in the cases below. The numbers are maxima across contact positions,
24 [carrier load cases](power.md#reset-margins), 0, 85 and 105 °C
copper and the two geometry assumptions below. Each contact may vary
independently within its interval. The last two columns give maximum
losses from the regulator setting and the falling monitor threshold to
the module bus. The temperature sweep probes copper sensitivity only.

| Contact interval | VDD peak | VSS peak | Regulation loss | Monitor loss |
| --- | ---: | ---: | ---: | ---: |
| 5–20 mΩ | 407.6 mA | 328.7 mA | 15.703 mV | 8.835 mV |
| 5–30 mΩ | 536.0 mA | 417.4 mA | 17.650 mV | 10.780 mV |
| 5–60 mΩ | 837.5 mA | 643.7 mA | 23.431 mV | 16.560 mV |
| 10–50 mΩ | 504.3 mA | 329.7 mA | 21.508 mV | 14.637 mV |
| 10–60 mΩ | 574.4 mA | 374.6 mA | 23.431 mV | 16.560 mV |
| 15–60 mΩ | 437.1 mA | 264.2 mA | 23.431 mV | 16.560 mV |
| 20–60 mΩ | 352.8 mA | 204.0 mA | 23.431 mV | 16.560 mV |
| 60–60 mΩ | 141.0 mA | 72.3 mA | 23.431 mV | 16.560 mV |

A uniform high resistance produces the largest bus loss. A single
low resistance amongst high ones can draw **more than 500 mA**.
The 5–20 and 15–60 mΩ rows are useful trial populations. They are
assumptions for comparison. Lower absolute resistance with similar
matching may also work. Do not add series resistance to a good contact
or weaken a ground return to force a match.

1. Compare a coupon and the actual connector/module pair. Keep the
   plating, solder profile, card thickness and mating history
   representative. Use four-wire access to individual connections and
   account for test traces. A two-terminal measurement across parallel
   buses hides the distribution.
2. Screen actual initial and aged values with uncertainty across the
   intended conditions. Check contact current and temperature at rated
   loads. Inspect the path to each end of the module and return currents
   during simultaneous processor, radio and memory traffic.
3. Reject damage or incomplete insertion. Stop if any current or
   temperature exceeds the supplier limits. Include a margin for the
   card plane, interconnect and measurement error. Recheck after
   vibration, thermal cycling and the allowed insertion cycles.

## Reproducing the estimates

Run from this directory with Python 3.10+ and NumPy.

```bash
OPENBLAS_NUM_THREADS=1 python3 -B contacts.py
OPENBLAS_NUM_THREADS=1 python3 -B contacts.py --plating 25
OPENBLAS_NUM_THREADS=1 python3 -B -m unittest -v test_contacts
```

The matrices in [socket/18um](socket/18um) and [socket/25um](socket/25um)
use the D3-02 [eight-layer geometry](../layout/README.md). Each layer
is a triangular resistive sheet. Plated barrels connect the sheets
at their copper midplanes. At 20 °C the copper resistivity is
0.01724 mΩ·mm with temperature coefficient 0.00393/K. VDD uses L301
as its reference and ground uses U501.53. The files include the
transfer in mΩ from a 1 A injection at each pad to the listed nodes
and the voltage in mV from all other fixed loads at 85 °C. Re-extract
if the copper, stack, plating or placed loads change.

| Case | VDD grid | Ground grid | Pad regions held equipotential |
| --- | ---: | ---: | --- |
| 18 µm barrel | 0.150 mm | 0.360 mm | VDD disk at pad centre, diameter 64% of short side. VSS uses 64% of both dimensions. |
| 25 µm barrel | 0.075 mm | 0.270 mm | 64% of both pad dimensions on both rails. |

The second case varies plating and contact geometry together with
resolution. Reproduce both using [carrier_drop.py](carrier_drop.py)
and the [export procedure](README.md#repeat-the-checks). The ground
network includes both backlights, separate display supplies, CC logic
and the peripheral currents listed in [power.md](power.md#reset-margins).
The 10–50 mΩ interval is already above 500 mA on VDD. Confirm actual
current distribution before allowing a full-load refresh sequence.

[contacts.py](contacts.py) solves for a common module potential on
each rail and enforces current conservation. It includes reverse
current if the module bridges a board ground gradient. The interval
solver verifies sensitivity signs and finds a consistent endpoint
for each branch, load and reference loss. The tests compare against
a small exhaustive network and independently reconstruct the
equal-current land offsets. For measured data use `Rail.read(True)`
for VDD and `Rail.read(False)` for VSS. Pass one resistance in mΩ per
entry in `rail.pads` to `rail.measure(values)`. It returns contact
currents in A and losses for the VTT sample, regulator and supervisor
in mV. Columns match `rail.cases`.

These estimates use ideal module planes, independent lumped contact
resistance and settled carrier loads. They exclude module spreading,
package and solder impedance, load steps, rail noise, heating,
inductance, component drift and controller scheduling. Measure the
real system before relying on these estimates.
