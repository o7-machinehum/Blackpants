# D3-01 assembly review

**Hold for engineering qualification.** Keep both 18650 bays empty.
Use current-limited cell emulators for bench work. Fit both fuses.
Obtain PMIC programming, a qualified memory configuration, board shop
stack and assembly process approval before production.

## Population

Use [bom.csv](bom.csv) for the standard assembly. The 533 orderable
references include seven DNPs. [excluded.csv](excluded.csv) covers the 36
board features and nine schematic-only key symbols. The keyboard and
module still need separate procurement. See the [mechanical checks](../layout/battery-and-models.md),
[part notes](assembly_notes.csv) and [DDR3L requirements](../DDR3L/README.md).

| Build | Module for evaluation | SMT | Fit after reflow | DNP |
| --- | --- | ---: | ---: | --- |
| `2r` | 8 GB 2Rx8. Also use this assembly to repeat the 4 GB baseline. | 520 | 6 | C701, C702, D701, R5, R206, R207, R504 |
| `1r-bench` | 4 GB 1Rx8 only, with CK1 isolated | 518 | 6 | Same seven plus L304 and L305 |

**Both L304 and L305 must be fitted for two ranks.** Change the
configuration only with power disconnected. The L302–L307 inductors look
alike. Keep the three feeders separate.

| References | Value | Murata MPN | Assembly |
| --- | ---: | --- | --- |
| L302, L303 | 6.8 nH | LQG15HS6N8G02D | Both |
| L304, L305 | 7.5 nH | LQG15HS7N5G02D | `2r` only |
| L306, L307 | 5.6 nH | LQG15HS5N6B02D | Both |
| C338 | 4.0 pF | GRM0335C1H4R0BA01D | Both |
| C339 | 2.7 pF | GRM0335C1H2R7BA01D | Both |
| C340 | 3.9 pF | GRM0335C1H3R9BA01D | Both, 45° beside the CKE via |

See the [channel analysis](../DDR3L/channel/README.md) for the test
sequence. The normal KiCad schematic and PCB use `2r`.

U304 is the adjustable TPS389001DSER, TI DSE0006A without a centre
pad. Pin 1 is the longer land at the lower right on the front view.
Inspect the six joints under the package. R334 and R335 are 0.1%
parts. Keep C341 at 15 nF C0G, 2%. See the
[reset checks](../capture/power.md#reset-margins). The VCC_PL divider
at U922 uses 33 kΩ at R925 and 20 kΩ at R926. Both need 0.1%
tolerance and 10 ppm/K.

U7 requires 56 kΩ at both R920 and R922 and 20 kΩ at R921.
R921 and R926 use the same 10 ppm/K part. See the
[peripheral rail checks](../capture/radio.md#supply-checks).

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

U802 is a [TXU0202DCUR](https://www.ti.com/lit/ds/symlink/txu0202.pdf)
in DCU0008A. Fit the part with pin 1 toward the right end of J801 in
the front view. One channel drives reset and the other reads TE. Check
the exact direction code. Fit R803, R804, C803 and C804 on the front.
Verify the [panel tail and clock polarity](../capture/display.md)
before ordering the display or releasing the PCB.

[sources.csv](sources.csv) records the catalog entries and indexed
quantities seen during review. Recheck availability against the lot size.
The A523 at U201 has no confirmed listing at DigiKey, Mouser or LCSC.
[Allwinner lists the A523](https://www.allwinnertech.com/index.php?a=index&c=product&id=108)
and [Sochip advertises distribution](https://www.sochip.com/en/chip/a523).
Use these as inquiry leads. No on-hand quantity, price or orderable
silicon revision was established. Ask for the 15 × 15 mm, 522-ball
part and the applicable boot, training and power documents. The
[JLCPCB BBG-A523/A33](https://jlcpcb.com/partdetail/JLCPCBAssembly-BBG_A523A33/C9900271934)
has six lands and cannot substitute for U201.

The other 135 order codes had listings. The December 17 index for
[U701](https://www.lcsc.com/product-image/C24060076.html) showed 14
units. The USB-A receptacles use two per board. Allow for setup losses
and order minimums. Confirm traceability, lead time, the radio firmware
and the factory programming of U501 and U502.
Do not substitute parts on the basis of package size or resistance alone.

Use the [BOM](bom.csv) and the IPC check together. R343 and R344
are the 0.05%, 10 ppm/K pair at U305. Their value text distinguishes
them from the nine 0.1% 2.2 kΩ parts in the same package. C342 and
C344 use the 10 nF C0G part. Keep them separate from the 10 nF X7R
parts. A KiCad 10.0.9 trial export grouped parts with the same value
and footprint under one order code despite different MPN fields.
Keep the tolerance and dielectric in the value strings.
R336 and R337 are 10 mΩ on the supply side. Fit 22 mΩ at R346 and
R347 toward the socket.

U306 has eight 0.565 × 0.20 mm paste openings and two 0.565 × 0.36 mm
openings. The latter print on the 0.40 mm wide lands at pins 3 and 8.
Keep the two apertures on each of R336, R337, R346 and R347 at
1.016 × 1.016 mm. Refer to the [termination checks](../capture/termination.md)
before substituting the metal strip resistors or changing the amplifier.
The filtered paste files have 702 front openings for `2r`, 698 for
`1r-bench` and 1,551 on the back for either build.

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
| B.Mask in D3-01 | 0.350 mm | 0.040 mm |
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
kicad-cli pcb export ipc2581 --bom-col-mfg-pn MPN --bom-col-mfg Manufacturer \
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
  IPC_2581="$work/board.xml" python3 -B -m unittest -v test_build)
```

## Process notes

1. Use `place.csv` and `fiducials.csv` in millimetres. Positions are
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
4. Fit J701, both empty holders and the three insulated temperature
   sensors using an approved secondary process. The
   [holder drawing](https://datasheet.lcsc.com/datasheet/pdf/5f2599547507c2c2cd861970e69d32be.pdf)
   does not establish an oven profile. Check holder seating, posts,
   joint strength, polarity and sensor retention. Inspect and clean
   all 71 keyboard contacts before applying the dome sheet.
5. Complete the [board checks](../layout/README.md) on first articles.
   These files do not certify safety, radio performance, memory timing
   or fabrication capability.
