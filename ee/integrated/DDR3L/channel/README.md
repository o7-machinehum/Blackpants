# D3-01 DDR3L channel analysis

**Keep production on hold.** With the 8 GB module at 336 MHz, the
lowest predicted CK swing after idle was **145.0 mV per leg**. The
reference minimum is 160 mV. Even after twelve clocks a receiver can
miss it. After 50 µs of continuous clocking the lowest estimate was
**165.9 mV**. Changes in socket loading, the module layout, the supply
or probe capacitance could consume this margin. Measure the clock and
enable at the DRAM receivers before relying on memory tests.

Start with the [1r-bench assembly](../../assembly/README.md) at 324 MHz
and the [4 GB profile](../README.md). Leave L304 and L305 out together
to isolate CK1. Power down, fit both 7.5 nH inductors and repeat with
the same stick at 324 MHz. Then try the two-rank stick at 336 MHz.
Both assemblies keep L302/L303 (6.8 nH), L306/L307 (5.6 nH), C338
(4.0 pF), C339 (2.7 pF) and C340 (3.9 pF). C340 loads CKE.
The three inductor pairs share one land pattern. Load by exact MPN.
Substituting 0 Ω changes the clock distribution.

## Clock and enable

Use the [Micron 4 Gb DDR3L Rev. Q data sheet](https://mm.digikey.com/Volume0/opasdata/d220001/medias/docus/943/MT41K_DDR3L_4Gb_Rev.Q_Dec2017_DS.pdf)
for the reference limits. Table 26 specifies 160 mV per leg. Check the
grade on the actual module and verify CK0 and CK1 at their first and
last receivers, including VIX, common mode, jitter, pulse width and
restart from idle.

During the 500 µs wait after RESET# rises, **drive CKE low and allow
50 µs of continuous CK, followed by five valid periods spanning at
least 10 ns**, before bringing CKE high. The extra 50 µs is a proposed
bench allowance for the termination network. Verify the last valid
periods at the loads. Check all reset and power timing independently.
Disable clock gating until wake-up waveforms have been measured. The
same delay may be impractical on a resume path.

The table shows minima across driver, socket, carrier, card and passive
variation. Swing is relative to half the local rail. Each column can
come from a different corner or receiver. The three restart columns
use the charge-aware studies described below. The twelve-clock value
covers the following five periods. These are model results.

| Ranks | L304/305 | CK MHz | Steady mV | Differential mV | Slew V/ns | Early mV | After 12 CK, mV | After 50 µs, mV |
| ---: | :--- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 1 | omit | 324 | 213.6 | 452.6 | 1.383 | 206.9 | 207.0 | 213.5 |
| 1 | fit | 324 | 163.6 | 345.6 | 1.040 | 156.2 | 158.2 | 163.6 |
| 2 | fit | 324 | 161.4 | 334.1 | 1.111 | 144.9 | 149.7 | 161.4 |
| 2 | fit | 336 | 165.9 | 343.2 | 1.081 | 145.0 | 154.5 | 165.9 |

A 24-case comparison with one rank at 336 MHz and both links fitted
found three cases below 160 mV in steady operation. The low was
159.7 mV. At 348 MHz with both ranks the weakest predicted slew was
0.985 V/ns. Retain the separate 324 and 336 MHz starting points.

### Recovery after clock stop

Two resistors terminate each pair at a common node. Its capacitor
retains a voltage determined by the previous hold state. One fixed
midpoint or a short repeated idle pattern can conceal the transient.
[card_pair.py](card_pair.py) retains coupling between the legs. The
nominal model uses 30 Ω per leg with 100 nF to VDD, 0.6 nH series
inductance and 60 mΩ ESR. The last two values are assumptions.

- [imbalance.py](imbalance.py) replays 7,416 cases, including input
  mismatch up to 0.15 pF and tail resistance mismatch up to 3 Ω.
  [settling.py](settling.py) selects 325 of these for charge recovery.
- [spread.py](spread.py) searches 39 quantities, including separate
  clock loading on the two ranks. Each input stays in 0.8–1.4 pF,
  each resistor in 28.5–31.5 Ω. Each rank can have a different bypass
  in 50–120 nF, 0.2–1.5 nH and 20–150 mΩ. The search produces 144
  directions and replays each at 1.283, 1.335 and 1.380 V with the
  slow driver. These ranges are sensitivity assumptions.
- [precharge.py](precharge.py) holds the mean bypass voltages during
  each short waveform, retaining AC current through the bypass. For
  the slow solution, linearize the cycle-averaged charging rates around
  steady operation. Start at either idle polarity and also test a
  midpoint equal to half the rail. The longest modeled time constant
  was 7.42 µs. At 336 MHz with two ranks the estimated minimum was
  162.6 mV at 5 µs and 165.7 mV at 20 µs. The early columns above use
  the two idle polarities.
- Coordinate search can miss worse combinations. The long-time estimate
  assumes that VDD is stable. It excludes a moving supply, residual
  charge outside the three initial states and rail coupling through
  the socket. Verify A523 pin behavior during startup and low power.

### Cold start

A charged midpoint can start well outside the two ordinary idle
states. [cold_start.py](cold_start.py) starts each populated rank at
ground or VDD independently. It re-solves the nonlinear driver for
each midpoint state and integrates the cycle-averaged capacitor
current using RK23. Time starts with continuous switching at a stable
supply. A signed swing below zero means at least one leg fails to cross
the local midpoint. The table gives the lowest sampled value across
all tested polarities, receivers and cases in mV per leg.

| Ranks | CK1 | MHz | Cases | 10 µs | 20 µs | 30 µs | 40 µs | 50 µs | 80 µs |
| ---: | :--- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 1 | omit | 324 | 140 | 167.19 | 207.91 | 212.85 | 213.46 | 213.53 | 213.54 |
| 1 | fit | 324 | 131 | 118.95 | 158.31 | 163.01 | 163.57 | 163.64 | 163.64 |
| 2 | fit | 324 | 110 | 36.98 | 129.72 | 153.62 | 159.78 | 161.36 | 161.36 |
| 2 | fit | 336 | 155 | 42.08 | 134.85 | 158.69 | 164.83 | 165.85 | 165.91 |

In the 8 GB target case, a 30 µs allowance can still miss the
160 mV threshold. At 50 µs the model leaves only 5.85 mV. Retain
the **50 µs plus five clean periods** requirement for bring-up.
The largest sampled magnitude of the cycle-averaged bypass current
was 48.28 mA per rank. This quantity excludes the AC peak and the
rest of the module current. Measure rail ramp, duty, jitter and
both clock levels during the real reset sequence. The independent
rail endpoints probe sensitivity. They do not bound every initial
condition, brownout or suspend state.

### Clock enable

A523 AH27 drives both CKE inputs through a shared trunk and equal
branches. The two assumed 36 Ω terminations to VTT in parallel dominate
R309 (4.7 kΩ). **Check active drive during reset**. Do not depend on R309
to meet the low threshold. With two ranks, a stress pattern that toggles
CKE every clock missed a conservative sample-center test in 207 of 960
cases. This pattern violates the minimum CKE duration. The separate
`enable.py` test uses at least three clocks in a state. It checks for an
AC135 interval of 213 ps and a continuous DC90 hold, including the first
crossing, ringback and 65 ps of timing uncertainty per edge. Check the
actual sleep and wake commands too.

| Two ranks | Worst CKE margin in directed search | With adjacent A4 and A13, 16 CK states |
| --- | ---: | ---: |
| 324 MHz | 14.04 mV | 12.38 mV |
| 336 MHz | 13.59 mV | 12.48 mV |

The CKE study allows a ±31.6 mV VTT offset and reserves 3.5 mV plus
1% of VDD at the receiver. The coupled calculation replays selected corners and relative phases.
It cannot bound all possible traffic. Include module VTT error, ground
shift, VREF noise and simultaneous switching in the bench budget.

### Probe loading

Use a low-capacitance differential probe at C339 for a first look at
the A523 output. See the [pad locations](../probe-map.svg). A capture
at the source cannot establish levels at the DRAM pins. Obtain receiver
measurements with an instrumented module and characterize that fixture.

[probe.py](probe.py) replays the directed cases with ideal additional
differential capacitance across one capacitor or single-ended loading
on CKE. The 336 MHz two-rank clock results below show why the placement
of the probe matters. For example, at C338 the apparent swing increases
while the minimum slew drops below 1 V/ns. Both figures are extrema
over modeled receiver pins with the probe in place.

| Additional load | CK min per leg, mV | CK min slew, V/ns |
| --- | ---: | ---: |
| None | 171.3 | 1.120 |
| C339, 0.2 pF | 171.4 | 1.127 |
| C339, 1.0 pF | 171.1 | 1.122 |
| C338, 0.2 pF | 173.7 | 1.078 |
| C338, 1.0 pF | 179.2 | 0.913 |

This probe comparison uses the directed symmetric-load cases only.
The mismatch and restart studies above include additional stresses.

A 1 pF tip at C340 reduced the directed CKE margin from 13.59 mV
to 11.85 mV. The same load at R309 gave 15.46 mV. Measure CLK and
CKE with the actual tip and return geometry in the model. The replay
omits fixture delay, probe conductance, inductance and common-mode
loading. Retest training and retention after removing all probes.

## Data and commands

The extended PRBS7 test at 324 and 336 MHz adds 2% of supply and 20 mV
to the threshold. It charges 108/95 ps for command setup/hold derating
and 68/45 ps for writes. For reads it charges 200 ps tDQSQ at the
leading edge, and the loss from 0.5 CK to 0.38 CK plus 100 ps jitter at
the other edge. The remaining read time must cover A523 input timing,
training error and additional system uncertainty.

| 34 Ω model | Minimum excess over AC at sample | Minimum remaining time |
| --- | ---: | ---: |
| 1R command and address, excluding CKE | 64.6 mV | 345.4 ps |
| 2R command and address, excluding CKE | 49.6 mV | 419.9 ps |
| Write, both populations | 107.1 mV | 303.5 ps |
| Read, both populations | 144.3 mV | 156.7 ps |

Check fast differential write edges with the memory vendor. Some modeled
slews exceed the range of the timing derating table. For [six selected
data groups](parallel.py), a separate PRBS5 replay of 2,112 cases
gave a maximum change of 32.4 mV at DQ10 and 29.1 mV at DQ11. After
coupling, the subset retained 98.1 mV and 325.2 ps on writes and
129.5 mV and 162.9 ps on reads. The extraction uses parallel straight
runs from X2 Gerbers, solves a transverse dielectric field and propagates
three coupled lines. It omits via-to-via coupling, nearby packages,
overlapping fields at bends and other simultaneous aggressors.

## Baseline frequency sweep

This simpler PRBS5 study helps compare loads. Use the additional tests
above to select bench conditions. The higher frequencies illustrate
sensitivity to reflections. A higher swing in one row cannot establish
a supported speed.

The table uses voltages relative to local half-supply in mV. CK is the
smallest excursion of either leg, over all taps and both polarities.
The two CK columns show the nominal and lowest values. The C/A column
gives the smaller of two estimated margins around the intended sample
in ps after subtracting base setup and hold. Negative numbers indicate a
miss. W and R show the minimum signed data voltage at sample center,
followed by the smaller time margin in ps. W includes the memory's
base setup and hold. R is the raw channel window relative to the
received strobe shifted half a bit. **R excludes the DRAM output timing
uncertainty and the A523 receiver requirements.** Data numbers here use
single 60 Ω write termination, 34 Ω drive, inactive rank termination
off and the A523 DQ_ODT_120 input model for reads.

| Ranks | L304/305 | CK MHz | CK typ | CK min | C/A ps | W mV | W ps | R mV | R ps |
| ---: | :--- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 1 | omit | 312 | 316.3 | 255.3 | 583 | 293 | 528 | 334 | 668 |
| 1 | omit | 324 | 317.0 | 251.9 | 529 | 293 | 503 | 333 | 643 |
| 1 | omit | 336 | 318.4 | 249.3 | 480 | 288 | 480 | 330 | 620 |
| 1 | omit | 348 | 319.3 | 243.2 | 413 | 289 | 449 | 329 | 589 |
| 1 | omit | 360 | 319.7 | 236.4 | 371 | 287 | 428 | 327 | 569 |
| 1 | omit | 372 | 320.3 | 228.9 | 331 | 289 | 401 | 325 | 541 |
| 1 | omit | 396 | 327.0 | 218.9 | 241 | 289 | 366 | 330 | 500 |
| 1 | omit | 528 | 322.7 | 218.5 | 14 | 281 | 259 | 318 | 342 |
| 1 | omit | 648 | 289.4 | 212.7 | -139 | 285 | 209 | 335 | 252 |
| 1 | omit | 792 | 216.0 | 179.0 | -314 | 263 | 155 | 301 | 184 |
| 1 | fit | 312 | 239.5 | 192.4 | 672 | 293 | 528 | 334 | 668 |
| 1 | fit | 324 | 240.7 | 193.4 | 615 | 293 | 503 | 333 | 643 |
| 1 | fit | 336 | 243.1 | 192.0 | 562 | 288 | 480 | 330 | 620 |
| 1 | fit | 348 | 247.0 | 189.1 | 513 | 289 | 449 | 329 | 589 |
| 1 | fit | 360 | 251.6 | 182.1 | 467 | 287 | 428 | 327 | 569 |
| 1 | fit | 372 | 257.0 | 176.9 | 406 | 289 | 401 | 325 | 541 |
| 1 | fit | 396 | 265.1 | 169.4 | 311 | 289 | 366 | 330 | 500 |
| 1 | fit | 528 | 263.7 | 186.1 | 53 | 281 | 259 | 318 | 342 |
| 1 | fit | 648 | 212.9 | 169.4 | -107 | 285 | 209 | 335 | 252 |
| 1 | fit | 792 | 167.2 | 134.7 | -262 | 263 | 155 | 301 | 184 |
| 2 | fit | 312 | 224.9 | 193.0 | 650 | 290 | 483 | 333 | 657 |
| 2 | fit | 324 | 229.5 | 198.9 | 572 | 289 | 460 | 330 | 622 |
| 2 | fit | 336 | 233.0 | 203.4 | 521 | 288 | 428 | 329 | 599 |
| 2 | fit | 348 | 236.8 | 206.3 | 473 | 287 | 399 | 328 | 569 |
| 2 | fit | 360 | 239.0 | 206.4 | 409 | 286 | 371 | 325 | 550 |
| 2 | fit | 372 | 238.2 | 204.1 | 350 | 286 | 355 | 322 | 523 |
| 2 | fit | 396 | 229.5 | 195.8 | 276 | 283 | 307 | 325 | 473 |
| 2 | fit | 528 | 223.7 | 184.5 | 66 | 277 | 206 | 325 | 316 |
| 2 | fit | 648 | 213.9 | 166.3 | -96 | 236 | 159 | 288 | 236 |
| 2 | fit | 792 | 172.5 | 132.6 | -209 | 224 | 115 | 269 | 171 |

The minimum can occur at a different tap, load or voltage in each
column. The data model assumes ideal clock recovery with the same
relationship to the strobe in both 1R assembly options. It estimates
the electrical data path independently of clock-link population.

### Limits of this estimate

The carrier is represented by exported routed paths, pad-to-pad links
and via spans. The plug-in module is an approximation. Obtain measured
or supplier models for the actual socket, PCB stack, controller and
module. Evaluate full load and supply ranges, crosstalk, mode conversion,
simultaneous switching, rail and reference noise, slew derating, pulse
width and clock jitter. Check write leveling and the strobe-to-clock
range for every byte on each rank. These estimates cannot establish a
passing speed, a working boot configuration or production qualification.

- **Driver.** The project archive `A523_IBIS_20230321.7z` supplies the A523
  DDR3 output tables and package parameters. The model has 1.500, 1.425
  and 1.575 V data. The solver infers pull-up and pull-down coefficients
  from the two outer fixtures, including C_comp and clamps. It rescales
  both voltage and current to 1.380, 1.283 and 1.450 V while preserving the
  reference impedance. The typical value uses 1.391 V at U302 less
  approximately 11 mV of modeled distribution loss. The other two
  values are the specified voltage extremes for the controller and
  memory, paired here with slow and fast models respectively. They
  cover the device limits. The held-out midpoint 50 Ω fixture is checked
  at the original voltages, for both polarities, three corners and
  34 and 40 Ω CA and DQ models. The peak difference is below 8 mV on
  the test grid. This check cannot validate extrapolation to DDR3L.
- **Carrier.** `routes.json` is a geometry snapshot of 73 A523 pins
  and 76 receiver paths. CK+, CK− and CKE each split in two. Each trace
  entry gives layer, width and length in mm. Vias give vertical span,
  diameter and drill in mm. Package R/L/C units are Ω, nH and pF.
  `network.py` uses approximate single and odd-mode impedances with
  separate inner, outer and escape sections, through-via stubs and
  the series components. The assumed connector delay is 44 ps for odd
  contacts and 28 ps for even contacts, with 58 Ω lines, 0.02 Ω series
  and 0.325 pF plus 0.08 pF shunt capacitance. No connector S-parameters
  were available. Confirm these with the connector vendor.
- **Module.** [JESD21-C 4.20.18 release 18A](https://e2e.ti.com/cfs-file/__key/communityserver-discussions-components-files/716/1263.JEDEC_5F00_SODIMM_5F00_DDR3_5F00_4_5F00_20_5F00_18R18A.pdf)
  gives early DDR3 reference layouts. The approximation uses B geometry
  for one rank and F for two, representative compensated lengths, a 15 Ω
  data resistor, 36 Ω command termination, a shared clock termination
  and nominal 3.3 pF between clock legs. A single-rank stick may load CK1 with
  75 Ω differentially. The tolerance sweep includes cases with and without the
  3.3 pF capacitor. Each attached clock pair is terminated at the
  far end by two 30 Ω legs to a decoupled common point in the model. Actual card revisions and DRAM permutations differ. Tap
  numbers follow loading order in the model.
- **Timing.** The drive pattern is periodic PRBS5 at one command per
  clock and two data bits per clock. The command pattern stresses
  even signals that usually switch less often. A one-clock centered
  sample is assumed at each estimated clock tap. No benefit is claimed
  from 2T mode. Setup uses 135 mV, hold 90 mV and clock swing 160 mV
  per leg from [Micron 4 Gb DDR3L Rev. Q](https://mm.digikey.com/Volume0/opasdata/d220001/medias/docus/943/MT41K_DDR3L_4Gb_Rev.Q_Dec2017_DS.pdf#page=50),
  tables 25, 26 and 58. Read comparison uses the same thresholds as a
  proxy. The read driver is a resistive ramp model fitted to an assumed
  in-range slew rate into the 25 Ω reference load in table 48. The
  controller input resistance and bias come from a linear fit about
  midrail to the input tables. A named ODT setting can differ in
  resistance from the number in its name.
- **Calculation.** The frequency-domain transmission-line tree uses
  shunt loads, series inductance and an estimated frequency-dependent
  loss. The nonlinear driver iteration stops at 2 µV between iterations.
  Independent lines and differential odd mode assume quiet reference
  planes. All repeated-rate data use a continuous strobe. A phase
  slip, burst preamble or read/write turnaround requires separate
  investigation. [test_clock_nodes.py](test_clock_nodes.py) also solves
  the coupled network as a full nodal system for comparison with the
  reduced model. This checks the algebra. Both models use the same
  electrical assumptions.

## Reproduce

Run the [assembly export](../../assembly/README.md) first and use the
same `work` directory. Run the commands below from this directory with
Python 3.10+, NumPy, SciPy, `7z` and ngspice on PATH. Use a fresh output
directory. Verify the extracted paths whenever the design changes and
review the material assumptions separately if the stack changes.

The full run uses two local Murata netlist libraries, [GRM](https://www.murata.com/en-global/tool/data/spicedata/netlist-mlcc)
and [LQG15](https://www.murata.com/en-global/tool/data/spicedata/netlist-inductor).
Place the original archives together in `$work/models`. The version
tested had these SHA-256 digests.

```text
dca681edf75f5e06c124d821632c3cb44e88cbd31d88504a0263754f3f960200  grm.zip
1276581b15d7cfbd2139c2baef8f3331983d36bfef1d39bfd56f3ee8322b2368  lqg15.zip
```

```bash
set -eu
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 PYTHONDONTWRITEBYTECODE=1
o="$work/channel"
m="$work/models"
MURATA_MODELS="$m" python3 -m unittest -v test_network test_stress test_coupled test_clock_nodes test_probe test_settling test_spread test_cold_start
python3 ../verify_copper.py "$work/plots"
python3 simulate.py "$o" --models "$m" --jobs 4
python3 report.py "$o"
python3 corners.py "$o" --models "$m" --jobs 4 --compare --samples 1024 --startup-samples 160
python3 extremes.py "$o" --models "$m" --jobs 4 --startup
python3 imbalance.py "$o" --models "$m" --jobs 4
python3 settling.py "$o" --models "$m" --jobs 4
python3 spread.py "$o" --models "$m" -j 4
python3 cold_start.py "$o" --models "$m" -j 4
python3 level.py "$o" --models "$m"
python3 inactive.py "$o/bias.csv"
python3 reserve.py "$o/reserve.csv" --models "$m"
python3 enable.py "$o" --models "$m" --steps 384 --samples 768 --iterations 32
python3 neighbours.py "$work/plots" "$o" --models "$m" --steps 240 --enable-steps 768 --mesh .002
python3 probe.py "$o" --models "$m" --jobs 4
```

For an initial check without the Murata downloads use
`python3 -B simulate.py "$(mktemp -d)" --quick`. This evaluates a nominal
two-rank 336 MHz example with approximated components. Omitting
`--models` for a full run changes the results. Use `report.py` only on
a complete sweep.

| Output | How to read it |
| --- | --- |
| `command.csv` and `data.csv` | 1,080 command cases with three rows each, and 15,120 data rows. Corners 0, 1 and 2 are typical, slow and fast. Alternative terminations are experiments. Changing them also changes the unused-byte bias. |
| `summary.csv` | Frequency sweep above, plus tap, loading, slew, crossing offset and strobe metrics. |
| `corners.csv`, `directions.csv`, `idle.csv`, `restart.csv` and `startup.csv` | Random and directed tolerance trials and first clocks from idle. Filter on fitted population to exclude comparison runs. |
| `imbalance.csv` and `settling.csv` | Mismatched inputs, both long-idle polarities and bypass charge. `source` identifies the input direction. |
| `cold_start.csv` | Independent rail endpoints on each rank. The source field uses the earlier CSV name and its zero-based data row number. Times measure continuous clocking from the initial state. |
| `spread.csv` and `spread_start.csv` | Rank-specific component variation. In the replay, `sample` indexes the corresponding zero-based search row. |
| `probe_ck.csv` and `probe_cke.csv` | Sensitivity to tip location and capacitance. Zero-based case numbers refer to directions and enable search rows respectively. |
| `level.csv` and `feedback.csv` | Training delay estimates and examples of module-internal DQ0 permutations. Check the physical PCB revision. |
| `bias.csv` | ngspice sensitivity of the inactive DM and strobe bias. The fitted value is 100 Ω. |
| `reserve.csv` | PRBS7 stress study including pulse width, AC duration, reference budget and timing debits. |
| `enable.csv` and `enable_search.csv` | CKE with multi-clock states, including a search for low margin. |
| `adjacent.csv`, `enable_coupled.csv` and `data_coupled.csv` | Parallel lengths, CKE and selected DQ replays including two nearby lines. |

Unless a field names a different unit, voltages are in V, times in ps,
capacitances in pF and resistances in Ω. Negative intervals can indicate
a closed window. Keep the configuration, module revision, waveforms
and solver inputs together for every comparison.
