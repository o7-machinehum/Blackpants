# D3-02 assembly review

**Hold for engineering qualification.** Keep both 18650 bays empty.
Use current-limited cell emulators for bench work. Fit both fuses.
Obtain PMIC programming, a qualified memory configuration, board shop
stack and assembly process approval before production.

## Population

Use [bom.csv](bom.csv) for the standard assembly. The 535 orderable
references include seven DNPs. [excluded.csv](excluded.csv) covers the 36
board features and nine schematic-only key symbols. The keyboard and
module still need separate procurement. See the [mechanical checks](../layout/battery-and-models.md),
[part notes](assembly_notes.csv) and [DDR3L requirements](../DDR3L/README.md).

| Build | Module for evaluation | SMT | Fit after reflow | DNP |
| --- | --- | ---: | ---: | --- |
| [2r](jlcpcb/2r/) | 8 GB 2Rx8. Also use this assembly to repeat the 4 GB baseline. | 521 | 7 | C701, C702, D701, R5, R206, R207, R504 |
| [1r-bench](jlcpcb/1r-bench/) | 4 GB 1Rx8 only, with CK1 isolated | 519 | 7 | Same seven plus L304 and L305 |

**Both L304 and L305 must be fitted for two ranks.** Change the
configuration only with power disconnected. The L302–L307 inductors look
alike. Keep the three feeders separate.

| References | Value | Murata MPN | Assembly |
| --- | ---: | --- | --- |
| L302, L303 | 6.8 nH | LQG15HN6N8G02D | Both |
| L304, L305 | 7.5 nH | LQG15HS7N5G02D | `2r` only |
| L306, L307 | 6.2 nH | LQG15HS6N2B02D | Both |
| C338 | 4.0 pF | GRM0335C1H4R0BA01D | Both |
| C339 | 2.7 pF | GRM0335C1H2R7BA01D | Both |
| C340 | 3.9 pF | GRM0335C1H3R9BA01D | Both, 45° beside the CKE via |

See the [channel analysis](../DDR3L/channel/README.md) for the test
sequence. The normal KiCad schematic and PCB use `2r`.

U1 is **STM32F042C6T6 in LQFP-48**, with no exposed centre pad. Use
the new rear stencil. Check pin 1 and the four VSS joints at pins 8,
23, 35 and 47. Verify ST-LINK access and the PA1 and PA2 test pads.
U102 uses the five-lead DCK package.

U304 is the adjustable TPS389001QDSERQ1, TI DSE0006A without a centre
pad. Pin 1 is the longer land at the lower right on the front view.
Inspect the six joints under the package. Fit R334 and R335 at 0.1%
and C341 and C347 at 15 nF C0G, 5%. The VCC_PL divider at U922 uses
16.5 kΩ at R925 and 10 kΩ at R926, both 0.1%, 10 ppm/K.
U922 is a **push-pull** detector. Its outputs go to separate inputs of
U923, a Nexperia 74AUP1G09GW with an open-drain output. Fit C925 and
R927. Never bridge the two detector outputs. See the [reset checks](../capture/power.md#reset-margins).

U7 requires 56 kΩ at R920 and R922 and 20 kΩ at R921. See the
[peripheral rail checks](../capture/radio.md#supply-checks).

U910, U911 and U912 are TPS259474LRPWR. Keep PG, PGTH and ITIMER open.
The overload response changes after startup. Use the [emulator test](../capture/power.md#circuit-breakers)
before fitting any cells. Preserve the 27 mΩ shunts and both 5 A fuses.
C33 and C34 are 150 µF, 10 V polymer aluminium parts. Check the
**positive bar at pad 1** even though the footprint has a tantalum name.
For D15–D22, pad 1 is the cathode. Fit one brightness bin for both strings.

Fit the 44-land [Quectel module](../capture/radio.md) with pin 1
at the chamfer on the antenna side. There is no central solder pad.
Fit R719 and R720 at 0 Ω. C707 and C708 filter pin 9. Keep C701,
C702 and D701 open for the first RF measurements. Confirm assembly
order, nozzle and rework access around the shield before committing
the panel.

U919 is a DYY (SOT-23-THIN) quad open-drain comparator. U920 uses
the DCK pinout. U921 is a shunt reference in DBZ. Verify package codes
and pin 1 using the [USB-C interlock drawing](../capture/review.pdf#page=1).
Load R986 and R987 with 71.5 kΩ, R988 and R989 with 200 kΩ, all
0.1%. R121 and R122 are 100 Ω. Keep the divider values and the two
series parts together when reviewing any BOM change. See the
[USB-C measurements](../capture/cc-interlock.md).

U802 is the five-pin [SN74LVC1G34DBVR](https://www.ti.com/lit/ds/symlink/sn74lvc1g34.pdf).
Pin 1 is unused. Check input on pin 2 and the 1.8 V reset output on pin 4.
Fit J801 with **upper contacts** and its mouth toward the right edge.
Keep C801, C802 and D801 with U801 on the back. The two boost channels
use the same AP3032KTR-G1 but different sense resistors. R802 is 5.62 Ω
and R23 is 10 Ω. Confirm the [panel tail and ratings](../capture/display.md)
before release. Mate DS801 after reflow, with power disconnected.
Its secondary placement row specifies the **centre of the active image**
at X 75.000, Y −71.500 in export coordinates. The physical tray centre is
X 77.075, Y −71.500. Check both against the [window and locator](../../../mech/dual-18650/D3-02/README.md#centre-the-display)
before bonding.

## Purchasing and cost

Use [gerbers.zip](../out/R1.1/fab/gerbers.zip), [bom.csv](../out/R1.1/fab/bom.csv)
and [pos.csv](../out/R1.1/fab/pos.csv) from the **same** R1.1 run of
[release.sh](../../../release.sh). The release uses `2r`. The assembly
BOM has 138 rows. More than one value or footprint description can
refer to the same order code. The CPL has 279 front and 242 back
placements. Keep U201 in the CPL for consignment. The full [project
BOM](bom.csv) also carries the secondary parts including the display.

The 23 December 2026 [JLCPCB snapshot](jlc-stock.csv) covers 138 MPNs,
135 fitted. All placed footprints and their symbols have an LCSC field.
Only U201 and DS801 lack verified codes.

| SMT class | Unique MPNs | Placements per board |
| --- | ---: | ---: |
| Basic | 26 | 199 |
| Preferred | 3 | 4 |
| Extended | 100 | 317 |
| Consigned A523 | 1 | 1 |
| Total | 130 | 521 |

The [R1.1 changes](substitutions.csv) replace 49 fitted positions and
add U923 and C925. They also remove the PMIC indicator D501, its
resistor R505, the rear BOOT0 switch SW1 and D1. R33 holds BOOT0
low. J3 retains SWD and reset. The per-cell indicators remain.
Earlier selections are recorded separately. The five
largest line savings are $194.45 on U910–U912, $16.25 on R336/R337,
$15.24 on D15–D22, $11.83 on U304 and $9.23 on L501–L503. Some
changes cost more to resolve shortages or preserve electrical limits.
The [comparison](price-review.csv) includes those increases.

| Five boards, USD | Prior upload | R1.1 | Reduction |
| --- | ---: | ---: | ---: |
| Coded SMT components at placement quantities | 704.93 | 439.55 | 265.38 |
| Including setup on each side, price tiers by order code | 729.72 | 470.33 | 259.38 |
| Including setup on each side, separate price tiers by side | 744.87 | 482.73 | 262.14 |

For each order code, count the [CPL](jlcpcb/2r/jlc-cpl.csv) placements
on the top and bottom separately. For each populated side, use the
larger of the [SMT minimum](https://jlcpcb.com/help/article/pcb-assembly-faqs-part-2)
and the placement count for the lot plus the setup loss.
[JLCPCB applies attrition on each side](https://jlcpcb.com/blog/reduce-pcb-assembly-cost-prototype).
This applies to 42 codes on both sides. The five-board lot has 2,600
coded placements and 3,928 billed parts including setup losses. The main estimate adds the two quantities
before choosing the unit price. The last row shows the effect of
choosing the price tier separately for each side. Actual checkout
rules and prices can change. The table rounds each amount separately.

The previous 16 shortage lines totalled **$100.94**. This calculation
matches each reported quantity and line price. The replacements
come to $65.11 under the combined tiers. Allow another $4.05 net for
R926, R933, R943/R963, U923 and C925, bringing that group to **$69.16**.
For shared order codes the last three [substitution columns](substitutions.csv)
include all placements of both the old and new codes. This accounts
for quantity discounts and minimums on unchanged placements.

These estimates exclude U201, the seven parts fitted after reflow,
PCB fabrication, assembly, feeder fees, tax and freight. The checkout
subtotal of $587.17 covered 102 items. It does not match the catalogue
baseline. Compare new and old checkouts with the same board quantity
and options. The 100 Extended codes occupy 125 side-specific feeder positions.
Confirm [Standard assembly charges](https://jlcpcb.com/help/article/pcb-assembly-price).

The five-board stock check includes both per-side allowances. All 129 coded
SMT order codes had sufficient stock, including replacements for all
16 short lines in the previous quote. Recheck before submitting. The
smallest stocks were PWR_BUTTON1 (8), U701 (9) and U304 (15). The
[exceptions](stock-gaps.csv) include six parts with assembly stock
but no independently confirmed retail count, the two external MPNs and
the two NTC MPNs. TH901, TH902 and TH903 are fitted after reflow.
DigiKey showed stock for those three sensors. Check the dates and
[distributor records](sources.csv). Check factory availability of the
customer-specific Lite-On LED bin before ordering larger lots.

### Secondary sourcing leads

The six [assembly-only entries](stock-gaps.csv) all have JLCPCB stock
in the snapshot. For three, an indexed LCSC comparison table also
showed the exact MPN. These are older, region-specific leads. The
current product pages did not confirm those quantities. Use the MPN
in the specified row of each table. The main part at the top of the
linked page is a different device.

| References | Exact row to find | Indexed units | Age on 23 December |
| --- | --- | ---: | --- |
| L301, L902 | [FTC201610SR47MBCB](https://item.szlcsc.com/31512511.html) | 1,150 | One month |
| L3, L801 | [MNR4018T6R8MT](https://www.lcsc.com/product-detail/power-inductors_bourns-srn4018-6r8m_C2044369.html) | 2,810 | Two months |
| R940, R960 | [HoLLR1206-1W-27mR-1%](https://www.lcsc.com/es/product-detail/C1718735.html) | 10 | Two months |

Ten shunts cover the installed quantity for five boards without any
spares. For the other three parts, the retail quantity remains unknown
for [R925](https://www.lcsc.com/product-detail/C2693059.html),
[R343 and R344](https://www.lcsc.com/product-detail/C19690117.html)
and [D15–D22](https://jlcpcb.com/partdetail/LiteOn-LTW_010DCG_PMHP8/C5175309).
Keep all six on the assembly BOM and confirm availability at checkout.

### Optional charger sourcing

The [same-part comparison](buy-comparison.csv) covers four lot sizes.
For five boards JLCPCB listed the 15 [eFuses](https://jlcpcb.com/partdetail/TexasInstruments-TPS259474LRPWR/C2864845)
at $17.80 in total, below the indexed $18.92 cut-tape total.
For ten BQ25171QWDRCRQ1 chargers at U913/U914, [JLCPCB](https://jlcpcb.com/partdetail/TexasInstruments-BQ25171QWDRCRQ1/C2861221)
listed $46.72 versus $16.35 at [DigiKey](https://www.digikey.com/en/products/detail/texas-instruments/BQ25171QWDRCRQ1/14004298).
The second source saves money only if incremental freight, tax, packaging,
handling and extra units cost under $30.37 combined. The indexed prices
were about three months old at review. Both chargers remain on the
assembly BOM. Confirm [global sourcing](https://jlcpcb.com/help/article/how-to-use-jlcpcb-global-sourcing-parts-service)
or [consignment](https://jlcpcb.com/help/article/how-to-consign-parts-to-jlcpcb)
and the [packaging requirements](https://jlcpcb.com/help/article/consignment-part-terms-conditions)
before changing the supply method.

### Items to qualify

U201 requires **Allwinner A523H00X0000**. The 23 December search found
no confirmed listing at DigiKey, Mouser or LCSC. The [ordering table](../../../docs/a523/A523_Datasheet_V1.4.pdf#page=17)
distinguishes this 2.0 GHz part from the 1.8 GHz A523M00X0000.
The [T527](https://www.lcsc.com/product-detail/C28310420.html) has a
different 664-ball package. Keep the A523H in both the BOM and CPL.

For [JLCPCB consignment](https://jlcpcb.com/help/article/how-to-consign-parts-to-jlcpcb-from-mainland-china),
search by the full MPN. If there is no match, use the direct consignment
form to request assembly review. Specify FCCSP-522, 15 × 15 mm, 0.50 mm
pitch and the [manufacturer datasheet](https://raw.githubusercontent.com/o7-machinehum/blackpants/main/docs/a523/A523_Datasheet_V1.4.pdf).
Table 9-1 specifies matrix trays. Confirm the seller's actual packaging,
lot traceability, invoice and any extra units required for handling.
Wait for approval and use the recipient shown for the shipment origin.
Parts sent from [outside mainland China](https://jlcpcb.com/help/article/how-to-consign-parts-to-jlcpcb)
follow a different warehouse procedure.
[Allwinner lists the A523](https://www.allwinnertech.com/index.php?a=index&c=product&id=108)
and [Sochip advertises distribution](https://www.sochip.com/en/chip/a523).
Use these as inquiry leads. No on-hand quantity, price or orderable
silicon revision was established. Ask for the 15 × 15 mm, 522-ball
part and the applicable boot, training and power documents. The
[JLCPCB BBG-A523/A33](https://jlcpcb.com/partdetail/JLCPCBAssembly-BBG_A523A33/C9900271934)
has six lands and cannot substitute for U201.

The [U701 assembly listing](https://jlcpcb.com/partdetail/Quectel-FCS950RACMD/C24060076)
showed nine units. The USB-A receptacles use two per board. Allow for setup losses
and order minimums. Confirm traceability, lead time, the radio firmware
and the factory programming of U501 and U502.
Do not substitute parts on the basis of package size or resistance alone.

Verify the [BOM](bom.csv) against IPC-2581 by reference. R343 and
R344 are the 2 kΩ, 0.02%, 10 ppm/K pair at U305. C342 at U303 is
[18 pF C0G, C1549](https://jlcpcb.com/partdetail/1901-0402CG180J500NT/C1549).
C344 at U305 remains 10 nF C0G. Keep it separate from the 10 nF X7R
parts. Check both feedback loops and socket current on the bench.
Use unique internal IDs for IPC export to preserve different order
codes on parts with the same value and package.

U306 has eight 0.565 × 0.20 mm paste openings and two 0.565 × 0.36 mm
openings. The latter print on the 0.40 mm wide lands at pins 3 and 8.
R336 and R337 use 10 mΩ PE0603 shunts with two 1.01 × 1.01 mm
apertures each. R346 and R347 toward the socket use 25 mΩ PE0805
with two 1.02 × 1.27 mm apertures. See the
[termination checks](../capture/termination.md).
The filtered paste files have 720 front openings for `2r`, 716 for
`1r-bench` and 1,527 on the back for either build. The closest drill
edge to paste is 0.102 mm on the front at C303 and 0.085 mm on the back
at U502. Check drill registration and paste spread in addition to these
nominal clearances.

## A523 ball array

U201 is on the rear at −45° in the KiCad position export. The
[assembly check](processor.py) projects all 522 named balls from
[pinout.csv](../A523/pinout.csv) onto the X2 artwork. It checks the
copper pin attributes, the 522 circular apertures on each layer, the
filtered stencil, orientation and the nearest drilled edge. In plot
coordinates A1 is at (55.100505, −54.000000) mm and AJ1 is at
(65.000000, −44.100505) mm. Both local fiducials must remain visible.

| Circular feature | Diameter | Radial allowance over copper |
| --- | ---: | ---: |
| B.Cu land | 0.270 mm | — |
| B.Paste | 0.320 mm | 0.025 mm |
| B.Mask in D3-02 | 0.350 mm | 0.040 mm |
| [Library mask](../A523/README.md#footprint) | 0.370 mm | 0.050 mm |

The smaller board opening allows another 10 µm to a neighbouring
track. The smallest nominal gap from the opening to unrelated copper
is **36.65 µm** at A25 beside DSI.D1N. SD0.D1 passes 36.90 µm from
A14, B13 and B14. See the [per-ball measurements](../layout/processor-lands.csv).
Reconfirm the process with the
board shop, including the combined effect of registration, imaging
and etch. Request no more than 20 µm total outward displacement of an
opening edge relative to copper. That would leave about 16.6 µm at that
clearance. Confirm that the process also fully clears each ball land.

Nine mask apertures overlap part of a same-net via ring. The closest
drill edge is **72 µm** from the opening at C26, on the shared C25/C26
ground connection. No U201 paste deposit or mask aperture crosses a
drill. Check drill wander and mask tolerances together. Require reliable
coverage of nearby vias and X-ray the first assemblies for solder loss
toward a hole. A bare board continuity test cannot identify that defect.

Only GND pads of U201 use a 0.090 mm thermal relief gap and 0.11 mm
spokes to the rear pour. Routed ground connections still apply. All
146 GND openings have some area clear of copper within the 0.35 mm
mask circle. The largest exposed copper area over all 522 pads is
about 1.39 times the area of a 0.27 mm circle. Review the actual
copper and solder mask together. Pay particular attention to solder
spread and heat balance at the power and ground balls.

With a 100 µm stencil the nominal round-aperture area ratio is
0.320 / (4 × 0.100) = 0.80. The paste extends 25 µm beyond the copper
radius. Confirm transfer and volume with SPI. Check alignment, voids
and bridging by X-ray before accepting reflow.

## Prepare a matching set

Use fresh exports of the same saved board. Use the normal absolute KiCad
datum for every file, X2 attributes, metric 4.6 Gerbers with Protel
extensions and separate metric decimal PTH/NPTH drills with G85 slots.
From `ee/integrated`, the following example creates a private inspection
directory. It needs KiCad 10, Python 3.10 or later and Shapely 2.

```bash
set -eu
work=$(mktemp -d)
printf '%s\n' "$work"
mkdir "$work/plots"
kicad-cli pcb export gerbers -o "$work/plots/" \
  --layers F.Cu,In1.Cu,In2.Cu,In3.Cu,In4.Cu,In5.Cu,In6.Cu,B.Cu,F.Mask,B.Mask,F.Silkscreen,B.Silkscreen,F.Paste,B.Paste,Edge.Cuts blackpants.kicad_pcb
kicad-cli pcb export drill --excellon-separate-th -o "$work/plots/" blackpants.kicad_pcb
kicad-cli pcb export pos --format csv --units mm --side both -o "$work/pos.csv" blackpants.kicad_pcb
kicad-cli pcb export ipc2581 --bom-col-int-id Reference \
  --bom-col-mfg-pn MPN --bom-col-mfg Manufacturer --bom-col-dist-pn LCSC --bom-col-dist LCSC \
  -o "$work/board.xml" blackpants.kicad_pcb
python3 -B DDR3L/verify_copper.py "$work/plots"
python3 -B assembly/build.py "$work/plots" "$work/pos.csv" "$work/board.xml" "$work/2r"
```

For the optional bench build, run the last command with a new output
directory and `--build 1r-bench`. Use just one build's BOM, placement
table and stencil pair together. Never use the raw paste plots for that
order. Review `checks.json` for the file hashes, placements, printed
openings, clearances and omitted features. The original source files
and plots are left intact. Test error detection against the same exports
with the following command.

```bash
(cd assembly && GERBER_JOB_DIR="$work/plots" POSITION_CSV="$work/pos.csv" \
  IPC_2581="$work/board.xml" python3 -B -m unittest discover -v)
```

## Process notes

1. Use `fab/pos.csv` and `fab/asm/fiducials.csv` in millimetres. Positions are
   KiCad footprint origins, X right and Y up, with negative Y on this
   board. Rotations follow KiCad CSV on both sides. Check nozzle pick
   points, reel orientation and pin 1 on the assembler's preview.
   Asymmetrical parts include J4, J5, J101, J301 and PWR_BUTTON1. J301's
   datum is at the peg row. Do not shift it to the centre of the pad field.
2. Plan the reflow sequence and tooling for the rear socket, USB ports
   and processor. Confirm paste release and local thickness with the
   assembler. D101's aperture area to wall area is 0.6604 for a 100 µm
   stencil, right at the [Indium guideline](https://www.indium.com/wp-content/uploads/2025/03/Powder-Choice-and-Stencil-Design-Guidelines-APPNOTE-97742-A4-R4-1.pdf#page=2).
   Check SPI volumes and consider a thinner local step if required.
   Review large anchors separately. The U303 artwork follows
   [TI's DSQ0010A example](https://www.ti.com/lit/ds/symlink/tps51206.pdf)
   with 87% exposed-pad coverage. TI uses 125 µm for that example.
   Check thermal pad wetting, voids, via filling and BGA joints by X-ray.
3. Use `secondary.csv` after reflow. Solder four shield tabs at J101,
   two each at J4 and J5 and two smaller ones at PWR_BUTTON1. The
   contacts of those four parts are already in the SMT file. USB-C's
   four coincident supply and ground apertures each print once. Inspect
   all 204 socket joints and both anchors before mating a module.
4. Fit J701, both empty holders, DS801 and the three insulated temperature
   sensors using an approved secondary process. The
   [holder drawing](https://datasheet.lcsc.com/datasheet/pdf/5f2599547507c2c2cd861970e69d32be.pdf)
   does not establish an oven profile. Check holder seating, posts,
   joint strength, polarity and sensor retention. Inspect and clean
   all 71 keyboard contacts before applying the dome sheet.
5. Complete the [board checks](../layout/README.md) on first articles.
   These files do not certify safety, radio performance, memory timing
   or fabrication capability.
