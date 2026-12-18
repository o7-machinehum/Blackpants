# D3-01 charge permission at each bay

Use [sheet 28](review.pdf#page=28) alongside the [power checks](power.md).
Keep both holders empty for initial testing. Use a current-limited
emulator per bay. Keep U501 charging and OTG disabled. U910 must stay
off until the [USB-C checks](cc-interlock.md) and PMIC preflight pass.
Disconnect all power and verify discharge before servicing either bay.

## Why sense the fused input

The charger can drive its OUT node after the cell stops accepting current.
Using OUT to decide whether to enable the same charger can hold the
decision high. At 4.10 V the former 200 kΩ and 30 kΩ divider delivered
535 mV to a nominal 400 mV comparator. The main P-channel pair can
disconnect the cell without discharging that node. See the related
[charger reversal example in ADI AN-171](https://www.analog.com/en/resources/app-notes/2020/06/01/07/09/an-171.html).

| Function | BT1 | BT2 |
| --- | --- | --- |
| Fused side of 27 mΩ shunt, towards the power switch | BAT1_F | BAT2_F |
| Drain at fused input, gate grounded, source at TAP | Q905 | Q906 |
| Bias from CHARGER_FEED to TAP through diode and 140 kΩ | D909, R996 | D910, R997 |
| 140 kΩ and 20 kΩ divider from TAP to ground | R950, R980 | R970, R983 |
| 1 nF filter, shared by the two comparator inputs | C980 | C982 |
| OUTB pulls /CE low to allow charging | U915.6 → U913.3 | U916.6 → U914.3 |
| Charger output pair, ballast | Q901 and Q902, R954 | Q903 and Q904, R974 |

D909 and D910 use the **forward** direction. The anodes go to the
switched input. The band faces the bias resistor. This weak bias helps
keep the divider input positive when the sensor blocks a negative source.
When the supply is off, check leakage from TAP back into the supply.
OUTA shares the red indicator with the charger's fault output. A red
indicator alone cannot distinguish the two causes.

## Static estimates

Run `python3 charge_sense.py` and `python3 -m unittest test_charge_sense`
from this directory. [The calculator](charge_sense.py) uses the
[TPS3700 thresholds](https://www.ti.com/lit/ds/symlink/tps3700.pdf#page=6),
independent ±0.5% resistance excursions and ±50 nA total error at LEVEL.
With current positive into the inputs, the crossing at TAP is
`Vref × (1 + Rtop / Rbottom) + Ierror × Rtop`. These limits exclude
FET, contact, fuse, shunt, ground and transient errors. The independent
extremes across devices overlap. The nominal hysteresis on one part
is 44 mV at TAP.

| TAP voltage | Low | Nominal | High |
| --- | ---: | ---: | ---: |
| Rising, permission | 3.133 V | 3.200 V | 3.267 V |
| Falling, inhibit | 3.062 V | 3.156 V | 3.235 V |

* With 5.5 V at the bias input and zero diode drop, bias alone produces
  at most 371.1 mV, below the 387 mV minimum falling threshold. This
  assumes **no sourcing current from the terminal path**. A floating
  bay can acquire voltage through its charger. Test empty, disconnected
  and failed-open states separately. There is no cell-presence sensor.
* At 1.8 V and zero volts on TAP, allowing 0.90 V across the
  [BZX384](https://assets.nexperia.com/documents/data-sheet/BZX384_SER.pdf),
  5 µA drain leakage, 100 nA gate leakage and 50 nA input error gives
  1.25 µA remaining bias. The [AO3401A](https://www.aosmd.com/res/datasheets/AO3401A.pdf#page=2)
  5 µA specification is at 55 °C and −30 V. Verify actual leakage,
  cold diode forward voltage and PCB contamination over temperature.
* At 4.2 V, each continuously connected divider takes about 26 µA.
  Include the other leakage and standby loads when specifying storage
  limits. The switches cannot interrupt every discharge path.
* With 2.8 V input, 10 kΩ up and 30 kΩ down with ±2.5% excursions,
  a 2 MΩ input pull-down assumption and 300 nA output leakage, /CE
  high is about 2.06 V. The maximum external pull-up load at 5.5 V is
  0.565 mA. Check the 1.3 V high and 0.4 V low levels at the actual
  [BQ25171-Q1](https://www.ti.com/lit/ds/symlink/bq25171-q1.pdf).
  Allow 450 µs for TPS3700 startup above 1.8 V. Check /CE during fast
  ramps, brownouts and dropouts including the interval before logic is
  valid. A step from 4.2 V to zero at TAP takes about 7 µs through the
  RC alone at 1.25 nF. Add switch, comparator and charger response.
* In a separate copper estimate at 85 °C, U910.6 to U913.1 and U914.1
  lost 29.84 and 20.38 mV respectively. The input current assumptions
  are 445 mA per charger, 2 mA per indicator, 100 µA per comparator IC
  and 28 µA per bias path, 898.26 mA total. At 18 µm barrel plating
  the highest modeled via current was 0.353 A. Refining the mesh from
  0.11 to 0.078 mm changed both drops by under 0.02 mV. These are DC
  estimates of the positive copper only.

## Simulated fault comparison

[charge_pulse.py](charge_pulse.py) generates a one-bay circuit for
ngspice. It accepts the [AO3401A model used for this study](https://raw.githubusercontent.com/rdmeneze/LTSpiceModels/master/AO3401A.mod)
as an external file and checks its SHA-256 before use. Use ngspice 47
and NumPy 2. Without `--all` it runs six examples.

```bash
python3 charge_pulse.py /path/to/AO3401A.mod --jobs 4 --all
```

The source, series resistance, line inductance, MLCC values, diode
models and charger soft limit are engineering assumptions. Both
observations load the same circuit. A 100 kΩ and 150 pF observation
branch loads LEVEL. The synthetic 4.1 V source is either off or held
available at up to 440 mA regardless of the comparator. No closed-loop
BQ25171-Q1, eFuse, cell chemistry, contact arc, thermal or fuse model
is included. A forced polarity change is a **simulation fault only**.

| Study | Runs | Ending reversed | Highest final LEVEL when reversed | Old OUT observation |
| --- | ---: | ---: | ---: | ---: |
| Source and interconnect variation | 1,800 | 900 | 0.1993 V | 0.5340 V |
| Supply, temperature, delay and leakage stress | 960 | 360 | 0.1012 V | 0.5351 V |

Across the tested powered cases (1.8–5.5 V), LEVEL stayed above 16 mV.
At zero supply it reached −84.4 mV, outside the recommended operating
range and above the −0.3 V absolute minimum. The highest modeled
magnitude of gate drive on the power pair was 9.73 V. The largest
falling input slope was 8.37 V/µs against the [TPS25947 limit](https://www.ti.com/lit/ds/symlink/tps25947.pdf#page=7)
of 10 V/µs. The source current briefly reached about **110 A** in the
idealized reversal study and the largest integral of current squared
was 0.0221 A²s. These values do not establish safe pulse energy,
contact life or fuse coordination.

## Release hold

Check both channels independently and together, including a full bay
beside an empty or low one. Record TAP, LEVEL, /CE, OUT, current, TS
and both switch inputs with limited emulators. Check for an apparent
cell voltage after loss of terminal contact. Include startup and fault
recovery at temperature extremes. Verify both directions of isolation,
single faults, reverse insertion with all power initially disconnected,
failure to restart and overdischarge in storage. Check the actual
cell supplier's charge limits and required protection. Resolve these
items in a qualified battery review before any cell tests or shipment.
