# D3-02 USB-C charge interlock

**Bench review only.** Keep the bays empty. The branch can be tested with
a programmable Type-C source and instrumented cell emulators. Verify the
[power sequence and PMIC charger settings](power.md) first.

## Signal path

The PMIC still handles attach and the Type-C sink terminations at U501.4
and U501.5. U919 checks the two lines independently of the processor.
Its output pairs can release only when one input indicates 3 A and the
other is inactive. The circuit inhibits the two external chargers through
U910. Verify [breaker trips and latch recovery](power.md#circuit-breakers). U501's own current limit and charger controls are separate.

| Stage | Connections | What to check |
| --- | --- | --- |
| Jack | J101 A5 and B5, D121 and D122, R121 and R122 | Keep the fitted 100 Ω series parts. Confirm Rd in each power state. |
| Sense | R986 and R987, 71.5 kΩ, with R988 and R989, 200 kΩ, and C990 and C991, 1 nF | The taps share the PMIC side of the series parts. Nominal attenuation from each tap is 0.73665. |
| Reference | U921, R990, C993, C994 | 1.25 V nominal. C993 provides the shunt reference's required capacitive load. |
| Limits | R991, R992 and R993 | 0.89736 V at U919.4 and .8, 0.14706 V at U919.7 and .11. |
| Orientation 1 | U919.2 and .13, R994, U920.1 | Both open drains release for CC1 high and CC2 low. |
| Orientation 2 | U919.1 and .14, R995, U920.6 | Both open drains release for CC2 high and CC1 low. |
| Permission | U920.3 tied high, U920.4 to U918.3 | A high selects B OR C. A low on `CC_GATE` at MR asserts reset even with VBUS high. |
| Hold and release | U918.1 to U917.1, R938 from PD21 | A low PD21 also keeps clear active. CT is open. After both inputs recover, reset release takes 12–28 ms. |
| Request | PD21, R939 and C987 to U917.3 | The filtered rising clock follows reset release. Verify setup and recovery margins. High PD21 alone must never restart charging after a reset. |
| Switch | U917.5 through R930 to U910.1 | Check the EN voltage and branch current during dropouts, including partial loss of 3.3 V. |

The [Type-C specification, revision 2.0](https://www.usb.org/sites/default/files/USB%20Type-C%20Spec%20R2.0%20-%20August%202019_0.pdf)
gives the applicable Rd and CC ranges in tables 4-25 and 4-36. A 3 A
indication paired with 1.5 A can mean default current in debug accessory
mode, per table B-2. This design rejects all two-active combinations.
It assumes a compliant 5 V source. It has no PD policy engine, upper
CC voltage window or independent check of source impedance. The ESD
diodes cannot qualify it against sustained miswiring.

## Electrical estimates

Run `python3 cc_interlock.py` and `python3 -m unittest test_cc_interlock`.
The [calculator](cc_interlock.py) sweeps independent limits. The
[pin checks](design_checks.py) separately check component identities and
all four comparator polarities against the exported netlist.

| Item | Estimate | Acceptance check |
| --- | --- | --- |
| Connector high transition | 1.203–1.283 V | Above 1.16 V and below 1.31 V |
| Connector low transition | 0.187–0.221 V | Above 0.15 V and below 0.25 V |
| Equivalent connector Rd | 5.106 kΩ nominal, 4.603–5.602 kΩ at the assumed limits | 4.590–5.610 kΩ, including U501, passives, leakage and traces |
| U921 shunt current | 28.0–44.5 µA | Check reference startup and stability through rail transitions |
| U918 VBUS falling trip | 4.231–4.690 V with a 4.455 V nominal trip | Measure both switching points at the jack and U918.5 |
| 2.04 to 1.16 V step | 0.228 ms to cross the filter threshold | Scope total time until jack current is inside the new limit |
| −0.25 to 0.25 V on the idle pin | 0.214 ms to cross the filter threshold | Exercise asymmetric Rp and both orientations |

The model allows ±1.7% for nominal 1% parts, ±0.5% for precision 0.1%
parts, ±1% for the reference, ±5 mV of switching error and ±25 nA
total leakage at each sense and reference node. It assumes up to 100 nA
through the ESD clamp, up to 1 Ω per board leg, 2.97–3.63 V on the
logic rail and 1.35 nF maximum filter capacitance with parasitics.
It models U501 as 5.1 kΩ ±10%. Verify those assumptions, including
contaminated or humid boards and operation with VCC_3V3 absent. The
remaining modeled static margins are about 27 mV high and 30 mV low.
The extra loading and 100 Ω series drop reduce the voltage at the PMIC.
Check that U501 correctly identifies the minimum 3 A advertisement.

The time estimates cover passive settling only. Include comparator
response, logic, supervisor, latch, switch and PMIC current limiting in
the measured response. The comparator has no internal hysteresis.
Noise can cause a conservative reset. Test slow ramps, repeated transitions and clean voltage steps.

## Supply routing

VCC_3V3 crosses USB0 on the front, returning to the rear at U917.14
beside C986. The 85 °C sheet model gives 18.53 mΩ between U102.5
and U917.14 including the added via. This amounts to 0.37 mV at 20 mA.
The USB signals stay on the rear over In6 ground.

The [24 load and return cases](cc_rail.csv) add 5 mA each at U102,
U917, U918, U919 and U920 to a 240.11 mA CLDO3 load. The largest
calculated supply loss including local ground shift is 13.469 mV at
U920.5 and 13.195 mV at U917.14. This estimates the DC board loss
for those loads. It excludes regulator tolerance, transients and
startup. Check the local supply at each IC and measure CC thresholds
relative to J101 ground during charging and load steps.

## Bench acceptance

1. Monitor both CC lines with low-loading probes. Exercise the four
   voltage ranges on each input, at the band edges, with VBUS fixed
   and during insertion, detach and brownout. Cross-check register
   0xE7 and the actual jack current on every transition.
2. Keep PD21 low through boot. Separately verify PMIC charge disable,
   source current, USB configuration and the allocator's current budget.
   Allow at least 50 ms of stable qualifying inputs and at least 2 ms
   of low PD21 before requesting an emulator test.
3. Hold PD21 high during a source downgrade. Check U920.4, U918.1,
   U917.5, U910.1 and total current. A compliant source change requires
   the **whole product** to adapt within `tSinkAdj` (60 ms). The PMIC
   path still requires explicit firmware handling, especially at
   default current or suspend.
4. Restore the 3 A indication with PD21 still high. Require the external
   branch to stay off. Repeat with short interruptions, failed references,
   both CC lines high, suspend and independent resets. Check that incomplete
   rail ramps never generate a request. Verify both charger outputs
   discharge as intended before changing emulator states.

Use the pin and timing tables for [U919](https://www.ti.com/lit/ds/symlink/tlv9024.pdf),
[U920](https://www.ti.com/lit/ds/symlink/sn74lvc1g97.pdf),
[U921](https://www.ti.com/lit/ds/symlink/ref1112.pdf),
[U918](https://www.ti.com/lit/ds/symlink/tps3808e.pdf),
[U917](https://www.ti.com/lit/ds/symlink/sn74hcs74.pdf),
[U910](https://www.ti.com/lit/ds/symlink/tps25947.pdf) and
[D121 and D122](https://www.ti.com/lit/ds/symlink/tpd1e10b06.pdf).
