# D3-02 board review

Open the [KiCad 10 project](../blackpants.kicad_pro) or inspect the
[front](top.svg), [rear](bottom.svg) and [assembled STEP](../blackpants.step).
The 90 × 153 mm carrier has eight copper layers. U201 sits on the rear at
(65, 54) mm and J301 at (75.1, 32.8) mm. The front carries the keyboard,
radio and many of the bypass capacitors.

**Engineering hold.** The [module interface](../DDR3L/README.md) needs
qualification at both ranks. Obtain board shop stack, controlled impedance
and assembly approval. Review [power](../capture/power.md), [bypass](../capture/bypass.md),
[holders, keyboard and models](battery-and-models.md) and [assembly](../assembly/README.md)
before using these files for a build.

## Stack and process

The nominal ENIG stack totals 1.600 mm with 12.70 µm of mask per side.
The copper thicknesses below are finished values in the model. All
insulators are FR-4, with nominal loss tangent 0.02.

| Layer | Principal use | Copper µm | Insulator below, µm | Dk |
| --- | --- | ---: | --- | ---: |
| F.Cu | Front signals, ground and local supplies | 40.64 | 73.66 prepreg | 4.0 |
| In1.Cu | Ground reference | 15.24 | 101.60 core | 4.2 |
| In2.Cu | Inner signals, including memory | 15.24 | 177.80 prepreg | 4.0 |
| In3.Cu | Supply distribution and local SDIO ground | 30.48 | 665.28 core | 4.2 |
| In4.Cu | Supply distribution | 30.48 | 177.80 prepreg | 4.0 |
| In5.Cu | Inner signals, including memory | 15.24 | 101.60 core | 4.2 |
| In6.Cu | Ground reference | 15.24 | 73.66 prepreg | 4.0 |
| B.Cu | Rear signals, ground and local supplies | 40.64 | — | — |

All 1,372 routed vias are plated through from F.Cu to B.Cu. Plated
component holes and thermal barrels in footprints are separate.

| Via land / drill, mm | Count |
| --- | ---: |
| 0.35 / 0.15 | 969 |
| 0.40 / 0.20 | 281 |
| 0.45 / 0.25 | 8 |
| 0.50 / 0.30 | 114 |

The board shop accepted 0.35/0.15 mm geometry. Confirm that this
also covers plating and registration through the proposed eight-layer
build. Review the 0.0762 mm escape width and clearance at U201, the
0.40 mm switch slots, solder mask web and via tenting on plotted data.
Do not increase trace widths by a global etch correction in CAD. Obtain
the actual prepreg, cured thickness, copper profile and drill table first.

### Processor and converter details

U201's [assembly check](../assembly/README.md#a523-ball-array) compares
all 522 ball names and positions across the library table, rear copper,
solder mask and filtered paste. Maintain the 0.35 mm mask diameter
on the board. The closest drilled edge is about 72 µm away, at the
C25/C26 ground via between the USB host pair and DSI escapes. Keep
the drill covered and confirm registration and via treatment.

[Per-ball results](processor-lands.csv) include same-net via rings and
the extra wettable copper relative to a 0.270 mm land. The largest
increase is 39.32% at N10. The [check](processor_lands.py) also erodes
the rear ground outline by 33.5 µm in a 23.6 mm square around U201 and
looks for a plated hole in each ball’s remaining copper region. It
uses nominal drill centres before removing the hole area. All 146
ground centres still reach a barrel. The greatest straight-line
distance to such a barrel is 2.602 mm at AH22. This is a continuity
screen. It does not estimate loop inductance or simulate etching.

The five CPU-L and nine CPU-B vias near U201 share current in two
small In5 pours as well as the existing feeds. A 0.35 mm parallel
trace on In2 links two CPU-L barrels at the load. Seven 0.30 mm
drilled vias at L501 bring current into the board. See the
[before and after views of all three regulator outputs](core-feeds.svg).
C226.1 now reaches
the upper CPU-B via on the front. A new SYS via sits on the M15
escape, outside C226's lands. Six 0.30 mm drilled vias connect the
L502 output. A separate 55 mm² area of B.Cu links the SYS vias at
Y = 69.60 mm to two more below the display lines. The ground strip
above R506 remains continuous on B.Cu, including its connection to
the exposed pad of U502.

The [artwork test](test_core_paths.py) checks all four groups after
a 0.06 mm inward offset and removal of the drills. It also checks a
0.28 mm wide ground path above R506. The offset is a way to find thin
connections, independent of the actual etching allowance. See the
[load and temperature estimates](../capture/power.md#current-sharing-at-u201).

The switch-node figures use the R1.1 positive copper plots and
[resistive sheet model](dc_sheet.py). The electrodes span 64% of each
land dimension. At 85 °C with 40.64 µm copper, the 0.020 mm mesh gives
the following results. The 0.025 mm mesh differs by less than 0.002 mΩ.

| Pins | Length, mm | Widths, mm | Copper with pads, mm² | Closest other net, mm | mΩ | mW at nominal RMS current |
| --- | ---: | --- | ---: | ---: | ---: | ---: |
| U302.7 to L301.1 | 1.82 | 0.30 to 0.56 | 2.095 | 0.140 | 0.925 | 12.0 at 3.596 A |
| U7.7 to L902.1 | 1.42 | 0.295 to 0.62 | 1.942 | 0.1505 | 1.067 | 1.42 at 1.154 A |

Both paths are straight. These figures exclude lead, solder, winding
and switching losses. See the [inductor calculations](../capture/bypass.md#inductors-and-switch-current).

## Impedance

[Cross sections](impedance.csv) use [a 2D field calculation](impedance.py)
with vertical copper walls, uniform mask wrap, solid references and a
2 µm nominal grid. Figures describe the primary uniform sections. The
ground column adds ideal ground strips at 0.15 mm on both sides.
A repeated 1 µm calculation gives 90.28 Ω for USB and 100.03 Ω for DSI.

| Section | Layer | Width / gap, mm | Target Ω | Model Ω | With side ground Ω |
| --- | --- | --- | ---: | ---: | ---: |
| DDR3L single | Outer | 0.1143 | 50 | 49.70 | 48.02 |
| DDR3L single | Inner | 0.110 | 50 | 48.57 | 47.74 |
| DDR3L pair | Outer | 0.120 / 0.140 | 85 | 85.69 | 84.72 |
| DDR3L pair | Outer | 0.127 / 0.173 | 85 | 86.23 | 85.19 |
| DDR3L pair | Inner | 0.127 / 0.1651 | 85 | 84.82 | 84.18 |
| SD and SDIO | Outer | 0.110 | 50 | 50.57 | 48.85 |
| USB | Outer | 0.110 / 0.152 | 90 | 90.18 | 89.13 |
| DSI clock escape | Outer | 0.0762 / 0.1238 | 100 | 99.89 | 98.78 |
| DSI D1 diagonal | Outer | 0.0875 / 0.1625 | 100 | 99.98 | 98.76 |
| DSI | Outer | 0.095 / 0.205 | 100 | 99.92 | 98.61 |
| Antenna | Front | 0.105 | 50 | 51.63 | 49.85 |

The short 0.0762 mm processor escapes model near 59 Ω single ended.
USB0 uses the 0.110 mm geometry after the 0.0762 mm escape at U201.B18.
Pair spacing varies at pads, vias and tuning bends. Removing the secondary plane
from the inner single-ended estimate raises it to about 55 Ω.
Check actual plane boundaries, launches, losses, crosstalk and return
paths. Obtain fabrication coupons and TDR measurements.

## Copper checks

The [A523 checklist](<../../../docs/a523/A523_hwref/硬件checklist/全志客户PCB设计Checklist_V2.0.xlsx>)
and [PCB design guide](<../../../docs/a523/A523_hwref/设计指南/硬件设计指南/A523 PCB设计指南-V1.1.pdf>)
provide reference limits. The SO-DIMM is a custom topology. Obtain
processor and memory vendor review and qualify the complete channel.

* [Memory](../DDR3L/routes.csv) covers 79 carrier paths. Clock and
  strobe pair differences are below 0.127 mm including via height.
  The address spread is 9.43 mm. A4 changes layers twice to In5 and
  back. Its extra turn beside U201 makes room for a ground via shared
  by nearby address returns. A4 measures 25.479 mm. Package and module
  delays require separate [channel analysis](../DDR3L/channel/README.md).
* [USB and DSI](pairs.csv) gives pad-centre lengths for both USB-C
  orientations and the hub and display pairs. It excludes travel
  inside ESD packages. Both members make the same number of layer
  changes and use turns of at most 45°. The two Type-C orientations
  differ by +0.672 and −0.672 mm respectively. Adding length to a
  common leg would increase the worst mismatch. Both signals stay on
  B.Cu from J101 through U101 to U201. The links between duplicate
  contacts are 2.232 mm for D+ and 2.534 mm for D−, both under
  [TI’s 3.5 mm limit](https://www.ti.com/lit/ds/symlink/tusb322i.pdf#page=29).
  The unused-branch columns record the open length for each plug
  orientation. Verify both orientations with a USB eye test. Each
  other pair differs by less than 0.001 mm. Each DSI leg has one through via
  between the rear SoC and the front display connector. Clock and D1
  measure 34.807 mm. D0 measures 37.682 mm. The 2.876 mm span is below
  the 4.064 mm carrier reference limit. The lengths exclude the FPC
  and panel routing. Confirm the complete timing budget at operating speed.
* [Spacing](pair-spacing.csv) compares the traces and via lands of
  22 USB and display nets to unrelated signal and supply tracks and
  vias. It excludes each partner, ground, component pads and zones.
  Via clearances meet the respective 0.254 and 0.381 mm targets.
  All USB routes meet the 0.254 mm trace target. The narrowest trace
  gap at the processor is 0.265 mm on USB host and 0.335 mm on USB0.
  The two display data lanes now clear one another by at least
  0.402 mm. At U201 the D0 pair leaves on the outer side of A24
  with both traces 0.095 mm wide. The two vias change layers at
  Y = 69.55 and 69.95 mm and lie within 0.621 mm of a ground via.
  **D1N still passes close to CKP under U201.** The minimum gap
  between the tracks is 0.174 mm. They spend 0.857 mm and 0.454 mm
  respectively below 0.381 mm. The D1N to CKN trace gap now reaches
  0.38115 mm. See the [breakout review](#display-breakout) for the
  tighter clearance to the balls and outstanding qualification.
* Both USB reference resistors are on the front under U201. From E18
  to R209.1 the surface copper measures 1.407 mm. From D18 to R210.1
  it measures 1.758 mm. Each crosses the board once for a total
  pad-to-pad length of 2.941 mm and 3.292 mm respectively. The
  [spacing tests](test_spacing.py) trace each net through the X2
  and plated drill data to its resistor.
* [Removable microSD](sdcard.csv) uses the two outer layers. All
  six paths run to J105 through a protection pad on the final
  segment. The clock reaches R203 after 2.812 mm on B.Cu. Each
  signal uses two through vias and turns by at most 45°. Including
  the barrels, board lengths are 81.267 to 84.038 mm. CMD has the
  largest difference from CLK at 2.771 mm, inside the 12.7 mm
  limit in the [A523 PCB guide, page 13](<../../../docs/a523/A523_hwref/设计指南/硬件设计指南/A523 PCB设计指南-V1.1.pdf>).
  The [measurement](verify_sdcard.py) excludes package delay,
  resistor body, card contacts and pull-up branches. The longest
  branch is 1.73 mm. Front trace gaps within the bus are at least
  0.230 mm and 0.355 mm at the clock. Local rear escapes between
  balls and socket pads use smaller clearances. The nearest front
  trace passes 0.630 mm outside the rear L902 courtyard in plan
  view. CLK has 1.513 mm here.
* [SDIO](sdio.csv) uses In2 with In1 and a dedicated In3 ground
  region on either side. The clock has a separate guard. The six
  paths each measure 37.753 mm to the precision of the layout model.
  This includes the nominal module lengths. The [radio review](../capture/radio.md)
  lists breakouts, pin mapping, return paths and bench checks.
* [Ground reference](planes.csv) projects the full width of 3,387 mm
  of traces onto In1 for F.Cu and In2, or In6 for B.Cu and In5.
  It checks 130 nets, including the clock, memory, SD, USB, display and
  antenna paths. All projected copper is covered outside the local
  via reliefs and the J701 centre land. For each signal via the check
  allows 0.25 mm beyond its own land for relief. Of 182 transitions,
  121 change reference plane. The maximum distance to the nearest
  ground via at those changes is 1.441 mm, on SD0.D2. A9 and DQ8
  measure 1.118 and 0.791 mm. This distance is centre to centre.
  It does not bound the actual current path around other via clearances.

## Display breakout

At the A523, D1N leaves B25 towards its own partner at A25. It
passes between A25 and A26, the positive clock pad. With 0.27 mm
lands on 0.5 mm pitch, a centred 0.0762 mm trace has 0.0769 mm of
free space on each side. The smallest land-to-track gap in the
revised breakout is **0.076654 mm** at A25. This is close to the
3 mil limit. Check process capability, etch tolerance and mask
registration with the board house.

The clock escapes at a 0.200 mm centre spacing, then opens out
to 0.300 mm. Both D1 traces use 0.0875 mm on the 0.250 mm pitch
diagonals outside the ball field. The [artwork checks](test_launch.py)
cover the pad mapping, nominal sections, clearances and transition.
The W395HDC001-A version retains this breakout at the balls. The
tracks then change sides in three staggered groups. D0 crosses at
X = 68.06 and 68.64 mm, D1 at X = 71.45 mm and clock at X = 75.41 mm.
Each pair returns to the nominal 0.300 mm pitch on the front. The short
rear D0P tuning section and front bends compensate length differences.
All six tracks reach the top-contact J801 on the front. The surrounding
ground pins have short connections to In1. Inspect the panel tail and
connector contact face against the [wiring table](../capture/display.md).

[Local field results](dsi-launch.csv) use the [rear copper and lands](dsi_launch.py)
over solid In6 ground. The [electrostatic model](surface_field.py)
uses a periodic lateral grid and vertical finite volumes, 40.64 µm
copper and a 73.66 µm dielectric of relative permittivity 4. Other
nearby conductors are held at zero potential. The two cover media
test sensitivity to the space above the laminate. Neither reproduces
the actual mask, air gap, solder balls or package substrate.

The last column is the magnitude of the mutual capacitance cross term
for opposite unit excursions on each pair. In a 2.4 mm square window
with a 5 µm step and air above the board, the earlier breakout trial gave
3.07 fF. The changed routing gives 2.66 fF. With a cover permittivity of
2 the corresponding results are 5.42 and 4.64 fF. A shifted grid and
a larger window retain the same trend. The calculation omits inductive
coupling, losses, drivers, connectors and flex. Verify the remaining
spacing exception with the actual stack, package and panel. See
[the panel notes](../capture/display.md) for clock polarity and startup.

## Bypass capacitors

The [review of 141 shunt capacitors](decoupling-review.md) compares
distance to the nearest IC land with the actual approach to a via or
another pad. C284 now feeds W6 and W7 through a local AVCC via. C804
connects to J801.22 in 1.60 mm. C401 and C402 share a nearby ground
via with 0.61 mm of surface travel each.

The [display feeds](display-supply.svg) are separate on both the schematic
and PCB. [The regulator comparison](supply-comparison.svg) shows where
the long 3.3 V run was widened to 0.95 mm and the two unused branches
were removed. See [the DC sheet model](dc_sheet.py) and the
[reproduction steps](../capture/README.md#repeat-the-checks).

## Surface ground

A [ground access check](ground-access.csv) follows connected outer
copper to the nearest plated ground barrel. Each face has 757 such
connections, including component holes. All 27 separate front and
41 rear ground regions reach one or more barrels. The internal
references remain In1 and In6.

| Window | Longest surface path before stitching | D3-02 |
| --- | ---: | ---: |
| Front | 64.77 mm | 13.94 mm |
| Rear | 49.18 mm | 13.91 mm |
| DQ8 to DQ11 on the front | 15.59 mm | 6.07 mm |
| Display on the rear | 15.50 mm | 8.79 mm |

The earlier ground review added 32 ground vias. It also shifted the straight rear COL_1
trace and its two vias 0.25 mm toward COL_2 to remove a long 0.29 mm wide
strip of ground. The plan keeps a 0.34 mm gap between the columns along
the parallel run. The [switch clearances](key-matrix.csv) stay unchanged.

The [script](ground_access.py) finds regions in the positive Gerber
polygons, subtracts holes and estimates distance on a 20 µm grid with
16 directions. Distances start within two cells of a barrel wall.
Digitization and direction rounding affect the result. A few percent
difference is possible even in straight open areas. These figures help
find long fingers of copper. They do not measure return current,
resonance or immunity to interference.

## Silkscreen

The [front](top.svg) and [rear](bottom.svg) drawings combine the
positive outer copper, solder mask, plated and non-plated drills and
plotted legend. All 39 front and 79 rear text items appear in the
print. The eight unlabelled front strokes mark the keyboard corners.
The nearest text-to-mask separations are 0.291 and 0.255 mm. The
smallest text-to-other-ink gaps are 0.234 and 0.227 mm respectively.
Footprint outlines get as close as 0.10 mm to the mask. Review print
registration and line width with the assembler. Check J801 pin 1, the
two bay polarities and both fuse markings on the actual build.

## R1.1 verification

The independent plot check reconstructed eight layers, 1,466 plated
drills and 663 named copper groups, including N/C. It found no cross-net
short, split net or extra island. The PCB contains 4,910 routed segments.
The 753 grounded plated holes include 734 routed vias and 19 component
holes. Both the standard and single-rank stencil checks used the released
layout.

The [KiCad 10.0.9 report](drc.json) shows zero errors and zero unconnected
items after zone refill. These warnings remain, including 11 existing exclusions.

| PCB warning | Count | Review |
| --- | ---: | --- |
| Solder mask bridge | 199 | U14 shares each front mask opening across a dome's centre and outer contacts. Inspect the printed sheet and adhesive before bonding. |
| Plated hole within courtyard | 31 | Keyboard contacts project under the cell holders. Nine were already excluded. Verify isolation and post clearance on the sample. |
| Library footprint mismatch | 131 | Includes project-specific model, legend and copper changes. Two were already excluded. Compare the plotted lands before refreshing library parts. |
| Starved thermal | 3 | U201 ground balls AA3, AA11 and W9 straddle pours. Check the spoke geometry with the fabricator. |

The [keyboard check](test_contacts.py) compares the final front solder
mask, copper and drills with the [71 contact assignments](key-matrix.csv).
It verifies the exposed centre and both outer arcs at each position.
Only the assigned row and column are visible. The closest via land
is 0.158 mm outside the opening at the 4 key. At F4 the gap is 0.179 mm.
Check the [four centres without plated holes](battery-and-models.md#four-changed-dome-centres)
for feel and venting with the dome sheet fitted.

On the combined ground plot each flagged ball retained at least
three full paths, about 0.11 mm wide, to the grounded network.
The check removed the pad centre and also inset the ground copper
by 33.5 µm. A joined plot cannot establish solderability. The project
disables checks for centring endpoints on vias and for tuning profile
geometry. The 18 schematic comparison warnings are footprint filters.
ERC reported six pin-type warnings on the hub’s unused port strap
and the rail selections of U306. Review these alongside the assembly
and bring-up instructions. None of these checks establishes functional
operation.

## Repeat the inspection

First export fresh X2 files using the [assembly commands](../assembly/README.md#prepare-a-matching-set).
Run the following from `ee/integrated` with that same `work` directory.
Use Python with Shapely 2, NumPy, Pillow and SciPy. The readers check the
specific data format produced here by KiCad 10.0.9.

```bash
export GERBER_JOB_DIR="$work/plots"
python3 -B DDR3L/verify_copper.py "$GERBER_JOB_DIR"
python3 -B layout/verify_pairs.py "$GERBER_JOB_DIR"
python3 -B layout/pair_spacing.py "$GERBER_JOB_DIR"
python3 -B layout/verify_planes.py "$GERBER_JOB_DIR"
python3 -B layout/processor_lands.py "$GERBER_JOB_DIR"
python3 -B layout/verify_sdcard.py "$GERBER_JOB_DIR"
python3 -B layout/verify_sdio.py "$GERBER_JOB_DIR"
python3 -B layout/ground_access.py "$GERBER_JOB_DIR"
python3 -B layout/bypass_paths.py "$GERBER_JOB_DIR"
python3 -B layout/impedance.py
export OPENBLAS_NUM_THREADS=1
python3 -B layout/dsi_launch.py "$GERBER_JOB_DIR"
(cd layout && python3 -B -m unittest test_pairs test_spacing test_planes test_impedance test_ground test_sdio test_launch test_sdcard test_lands test_core_paths test_bypass_paths test_contacts)
```

The September LPDDR4 baseline and migration programs in this directory
describe a retired six-layer design. This includes `validate.py`,
`ddr_frozen.py`, `validation.json`, `unconnected-nets.json` and
`cross-section-estimates.json`. Keep those generators away from D3-02.
