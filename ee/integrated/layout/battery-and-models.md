# D3-02 contacts, holders and assembly

**Fit F1 and F2. Keep both bays empty for qualification.** The
[schematic](../capture/review.pdf#page=28), [BOM](../assembly/bom.csv)
and [assembled STEP](../blackpants.step) describe the same two branches.
Use the [D3-02 covers](../../../mech/dual-18650/D3-02/README.md) and inert
gauges for the mechanical work. Use current-limited emulators for
the electrical tests. Keep the charger feed disabled until bench preflight.

## Contact routing

![Four matched views of the front contacts and rear holder lands](keebdeck-terminals.png)

From left to right the plots show Tab and Fn, BT2 positive and F2, right
bracket and Enter, and BT2 negative. Both sides use the front view. Rear
legends read backwards in this projection. Gold indicates openings over copper.

Each holder uses the full rectangular land pattern in the
[MYOUNG BH-18650-B1BA002 drawing](https://datasheet.lcsc.com/datasheet/pdf/5f2599547507c2c2cd861970e69d32be.pdf)
(WD-CP-088, 14 November 2018, page 1). The drawing shows positive on the
right when looking at the holder on the rear. Use the polarity marks for
orientation. The circled part callouts identify the moulding and terminal.
Keep the factory locating post intact on both holders.

The [project holder footprint](../blackpants.pretty/BH-18650-B1BA002_KeebDeck.kicad_mod)
uses two rectangular 7.77 × 7.35 mm copper, mask and paste apertures on a
79.26 mm pitch. Both terminals are undrilled.
Both positions use this footprint. BT1 is centred at (74.995, 163.700)
and BT2 at (75.025, 139.027278) mm. The raw paste plots include the
terminal rectangles. The [assembly tool](../assembly/README.md)
removes them for secondary soldering.

### BT2 locating hole

![Front copper around the BT2 locating hole and a section through the post](bt2-locator.svg)

The footprint includes a separate, unnumbered Ø2.40 mm non-plated hole.
Its local offset is (+35.84, +8.00) mm in the library. With BT2 placed on
the rear at 180°, the board coordinates are (39.185, 147.027278) mm when
viewed through the front. The drill file rounds Y to 147.027 mm. The hole
sits between Fn, A, left Shift and Z. The nearest exposed key contact
is Z, 0.569 mm from the drill edge. The ground pours on F.Cu, In1.Cu,
In6.Cu and B.Cu clear the bore by at least 0.150 mm. The middle four
layers have more than 2.6 mm. BT1 uses the same drill at (39.155,
171.700) mm and clears the keyboard openings by 9.08 mm.

**Check the height on a sample.** The Ø1.57 mm post has 0.415 mm radial
clearance in the nominal STEP assembly. The tip sits 0.0746 mm below
the dome backing and 1.3746 mm below the silicone keymat. The drawing
allows ±0.20 mm on the 1.60 mm projection. A post at the upper limit
would reach 0.1254 mm into the backing at the modeled seating distance.
The 1.60 mm nominal PCB thickness alone cannot guarantee clearance.

Dry-fit the empty holder and check polarity and seating. Measure from
the post tip to the surrounding keyboard seating plane before bonding
the dome sheet. The tip must stay below that plane after soldering.
If it protrudes, stop and resolve the part and board tolerances before
assembly. Check that the sheet lies flat and all four keys actuate and
return freely with the panels installed.

### Rear pin map

Coordinates are pad centres in millimetres from the KiCad board datum,
looking through the front. All contacts in this table are passive.

| Reference and pin | Function | X | Y | Connection |
| --- | --- | ---: | ---: | --- |
| BT1.1 | + | 35.365 | 163.700 | F1.2 only |
| BT1.2 | − | 114.625 | 163.700 | GND |
| F1.2 | Cell side | 42.295 | 176.400 | BT1.1 |
| F1.1 | Fused | 47.200 | 176.400 | /CELL1 → R940.1 |
| BT2.1 | + | 35.395 | 139.027278 | F2.2 only |
| BT2.2 | − | 114.655 | 139.027278 | GND |
| F2.2 | Cell side | 33.650 | 133.3225 | BT2.1 |
| F2.1 | Fused | 33.650 | 128.4175 | /CELL2 → R960.1 |
| TH901.1 / .2 | BT1 PMIC sensor | 53.000 / 57.600 | 176.400 | BAT_TS / GND |
| TH902.1 / .2 | BT1 charger sensor | 72.100 / 74.900 | 176.660 | U913.4 / GND |
| TH903.1 / .2 | BT2 charger sensor | 70.980 / 73.780 | 123.450 | U914.4 / GND |

Both unfused traces stay on B.Cu. Their widths are 2.20 mm at BT1 and
2.25 mm at BT2. The latter runs vertically into the full terminal, clear
of the relocated Fn and Tab connections. No via or keyboard barrel passes
through any terminal. At H4 the [D3-02 insert](../../../mech/dual-18650/D3-02/README.md#rear-cover-and-inserts)
is centred at (32.90, 177.10). The nearest unfused positive copper,
including the F1 approach, is 8.321 mm from that axis. That leaves
6.921 mm to the Ø2.8 brass insert and 3.921 mm to the Ø8.8 plastic
boss in plan. The screw head sits on the front. BT1 clears the rear
cover by 0.312 mm in the model. Check holder movement and solder
fillets with the actual parts and both bays empty.

| Nominal edge clearance, mm | BT1 | BT2 |
| --- | ---: | ---: |
| Positive land to rear keyboard copper | 1.548 | 2.345 |
| Negative land to rear keyboard copper | 1.548 | 1.995 |
| Positive land to nearest drill | 1.648 | 2.445 |
| Negative land to nearest drill | 0.350 | 0.885 |
| Whole unfused positive path to other rear copper | 1.032 | 1.140 |

Distances use the plotted copper and drill edges, without credit for
solder mask. Check terminal movement, solder fillets, mask registration,
holder rotation and drill location against samples.

### Four changed dome centres

The original centre holes were plated pads in U14. The
[derived keyboard footprint](../blackpants.pretty/KeebDeck_6x13_ClearTerminals.kicad_mod)
retains all 71 front centre discs, 142 arcs and 67 plated connections.
It removes only the four barrels nearest BT2. The new traces are 0.16 mm
wide on F.Cu. Seven short mask strips cover the trace exits between the arcs.

| Key | U14 centre | Row and STM32 pin | Column and STM32 pin | Front route |
| --- | ---: | --- | --- | --- |
| Tab | 44 | ROW_2 · PB12 · U1.25 | COL_0 · PB0 · U1.18 | Direct to Q, pad 46 |
| Fn | 70 | ROW_3 · PA7 · U1.17 | COL_0 · PB0 · U1.18 | Direct to A, pad 72 |
| Right bracket | 68 | ROW_7 · PA3 · U1.13 | COL_9 · PB8 · U1.45 | Offset via at (111.325, 131.000), 0.40/0.20 mm |
| Enter | 94 | ROW_6 · PA6 · U1.16 | COL_8 · PB7 · U1.43 | Direct to apostrophe, pad 92 |

Each of the 71 front openings exposes only its assigned row and column.
No routed via is exposed. The tightest gap from an opening to a via land
or unrelated copper is 0.158 mm at the 4 key, rising to at least 0.2169 mm
at the four modified contacts.

The [contact map](key-matrix.csv) matches all 18 GPIO assignments in the
[local QMK definition](../../../sp-qmk/keyboards/rootkit_labs/blackpants/keyboard.json)
and its [default keymap](../../../sp-qmk/keyboards/rootkit_labs/blackpants/keymaps/default/keymap.c).
The 69 keys include three contacts for one spacebar. Nine more matrix
positions, SW11 through SW19, are excluded from the PCB and BOM. See the
[KeebDeck description](https://www.solder.party/docs/keebdeck/keyboard/) and
[keyboard hardware](https://github.com/solderparty/keebdeck_keyboard_hw).

Check the four modified sites with the production dome sheet. Test actuation,
release, contact bounce and adjacent presses against the unchanged keys.
Removing a vent path can change key feel. See
[Snaptron’s venting guidance](https://www.snaptron.com/about/faq/).

## Battery circuit and release limits

| Function | BT1 | BT2 |
| --- | --- | --- |
| 5 A branch fuse, Littelfuse 0451005.MRL | F1 | F2 |
| 27 mΩ series resistor | R940 | R960 |
| Switched delivery to VBAT | U911 | U912 |
| Charger and temperature sensor | U913, TH902 | U914, TH903 |
| Charge polarity pair | Q901 and Q902 | Q903 and Q904 |
| Fused input sense and permission | Q905, D909, U915 | Q906, D910, U916 |
| Fault and charge LEDs | D903, D904 | D907, D908 |

The two positives reach VBAT through separate
[TPS259474L](https://www.ti.com/lit/ds/symlink/tps25947.pdf) paths.
Each switch has its own UVLO and OVLO dividers and trip threshold. Startup is current limited. A sustained overload in normal operation latches the path off. See the [breaker limits](../capture/power.md#circuit-breakers). Expect
unequal current sharing as voltage and contact resistance change. Check
the single-source cases in the [voltage model](../capture/cell_drop.py).
Keep both the trip current and fuse clearing energy within component,
harness and cell limits. A 5 A marking alone cannot establish that.

The [BQ25171-Q1](https://www.ti.com/lit/ds/symlink/bq25171-q1.pdf) channels
share U910's switched input. The nominal programming is 4.10 V and
400 mA on each, with a 10 h timer. A separate grounded-gate P-channel
switch samples each fused input. The nominal enable and inhibit points
at the divider input are 3.20 V and 3.156 V. Compare the measured bay
voltage with the [charge permission study](../capture/charge-sense.md).
Include series drops, leakage and any voltage supplied by the charger
when contact with the cell is lost.
A combined red indicator can mean an inhibit or a charger fault.
Follow the [power procedure](../capture/power.md) and
[CC interlock tests](../capture/cc-interlock.md). The PMIC's own charging
path must remain disabled. TH901 monitors only BT1 at the PMIC.

Before any cell trial, require a qualified battery safety review and a
documented first-article test. Check each branch with a limited emulator
on its own, then both together. Check reverse feed, startup, dropout,
removal, brownout, a stuck control, sensor open/short and thermal limits.
Use protected fault fixtures and validate single faults, including a
failed switch. Sleeve the sensor leads, add strain relief and verify
thermal contact after repeated holder cycling. Disconnect all sources
for service. No live cell or charge tests have been performed.
The [CPSC warning](https://www.cpsc.gov/Newsroom/News-Releases/2021/CPSC-Issues-Consumer-Safety-Warning-Serious-Injury-or-Death-Can-Occur-if-Lithium-Ion-Battery-Cells-Are-Separated-from-Battery-Packs-and-Used-to-Power-Devices)
describes the risks of loose 18650 cells separated from packs. Do not
use salvaged cells or treat this carrier as a qualified consumer pack.

## 3D models

[models.csv](models.csv) covers all 571 board references. Its 538 links
use 65 distinct models. Each of the 528 fitted references and seven DNPs has
a model. J301 also carries the seated module. U14 carries the keymat and
dome sheet. The other 35 board features are copper contacts, holes, marks
and artwork. The assembled STEP omits DNPs. Fasteners, cables, sensor
wires and cells need separate allowance.

* [Model origins and checksums](../step/cad-sources.csv) identify the
  downloaded files, including the MYOUNG one-post holder at both sites.
  Other parts use KiCad packages and drawing-based models. The
  [A523 outline](../../../docs/a523/A523_Datasheet_V1.4.pdf#page=131),
  [AXP717C drawing](../../../docs/a523/pmu_xpowers/AXP717C_Datasheet_V1.1_en.pdf#page=49)
  and local component models are useful for fit. Check actual terminal
  shapes and heights. TH901–TH903 represent only the lead exits.
* The [socket](../step/TE-2-2013289-1.step) and
  [module](../step/SO-DIMM-204-PC3L-8GB-2Rx8.step) are drawing-based
  models. All 204 modeled fingers meet the socket contacts. Check pin 1,
  key, seat height, insertion path and retention on samples. See the
  [panel and display study](../../../mech/dual-18650/D3-02/README.md).
* The [W395HDC001-A](../step/W395HDC001-A.step) and
  [J801](../step/JUSHUO-AFC07-S30ECA-00.step) have all 30 fingers
  aligned in the assembly model. Confirm the assumed cable on a sample.
  J701 uses the [BAT Wireless SMA](../step/BAT-Wireless-BWSMA-KWE-Z001.step)
  model. The previous Amphenol download in the archive is unused.
  L3 and L801 use the [MNR4018 envelope](../step/MetalLions-MNR4018T6R8MT.step).
  Check the individual part heights and coil temperature on first articles.
* U306 uses the [DQA0010A drawing](https://www.ti.com/lit/ds/symlink/tmux1136.pdf#page=36).
  R336 and R337 use the [Yageo PE0603](../step/Yageo-PE0603.step) shunt.
  R346 and R347 use [PE0805](../step/Yageo-PE0805.step). Verify
  these four joints, polarity of the voltage drop and actual contact
  sharing against the [termination model](../capture/termination.md).
  R940 and R960 use the [Milliohm 1206 body](../step/Milliohm-HoLLR1206.step).
* L301 and L902 use [FTC201610S](../step/Cjiang-FTC201610S.step)
  bodies with a 2.10 mm land span and 0.50 gap. L501–L503 use
  [FTC252012S](../step/Cjiang-FTC252012S.step), 2.60 span and 0.70 gap.
  The [package drawings](https://cdn.semikey.com/upload/pdfs/b1/76/b1760102e79afe38e35532830d61183c.pdf) list maximum heights of 1.00 and
  1.20 mm. Verify the coil ratings and thermal rise under sustained load.
* Check pad 1 against the **positive** bar on the [Ymin parts](https://www.lcsc.com/datasheet/C51949781.pdf)
  at C33/C34. The 7343-20 footprint and model retain the name of the
  former tantalum package. These are aluminium polymer capacitors.
* U701, some other inductors and the LEDs include representative bodies. Check
  the Quectel module, J701, J801 and both crystals against actual parts.

## Thermal pads and stencil

The table uses both outer copper and paste Gerbers and the plated drill file.
Coverage divides printed area by the exposed copper area before drilling.
The gap is the shortest nominal distance between the drilled edge and the
nearest paste opening. The annular ring is included in the copper area.

| Pad | Ground holes | Openings | Paste coverage | Minimum gap |
| --- | ---: | ---: | ---: | ---: |
| U3.37 · USB hub | 4 | 9 | 60.97% | 0.116 mm |
| U303.11 · termination | 4 | 1 | 86.87% | 0.330 mm |
| U501.53 · AXP717C | 9 | 16 | 61.93% | 0.123 mm |
| U502.21 · AXP323 | 4 | 4 | 60.18% | 0.085 mm |
| U901.11 · TPS61230 | 4 | 10 | 63.18% | 0.105 mm |

U1 now uses the STM32F042C6T6 in LQFP-48. It has no pad 49.
The old QFN stencil cannot be used. Check the four corner leads and
VSS pins 8, 23, 35 and 47. U304 has a six-land DSE footprint and
U102 has the DCK footprint. U923 uses SC-70-5.

U303 is on the front. All other entries in the table are on the rear. These are the
thermal drill groups, including the holes beside the paste at U303.
U901 uses plated component holes. Check paste release, thermal pad
wetting and via treatment with the assembler.

### U901 package and pin map

The [local TPS61230 footprint](../blackpants.pretty/Texas_S-PVSON-N10_DRC0010G_Thermal.kicad_mod)
and [STEP model](../step/TI-TPS61230-DRC0010G.step) follow
[TI’s DRC0010G package and land pattern, pages 29–31](https://www.ti.com/lit/ds/symlink/tps61230.pdf#page=29).
The model represents nominal dimensions. The pin-one mark is upper left
when viewed from the device top. Pin numbers increase down the left edge.
The B.Cu placement reflects the Y offsets in the front projection. The
[pin and land table](tps61230-leads.csv) records coordinates, nets and
electrical types for all 11 pins and the repeated ground features.

| Pins | Function | Saved connection |
| --- | --- | --- |
| 1, 2 | SW | L901.2 |
| 3, 4 | VOUT | +5V |
| 5 | PG | Explicit no-connect |
| 6 | SS | C911 |
| 7 | FB | R910 and R911 junction |
| 8 | HYS | Explicit no-connect |
| 9 | EN | VCC_3V3 |
| 10 | VIN | VSYS |
| 11 | GND | Exposed pad, eight fingers and four plated barrels |

The ten terminals are 0.60 × 0.24 mm on a 0.50 mm pitch. The central
1.60 × 2.15 mm land and eight fingers share one ground connection. Four
0.40/0.20 mm thermal holes sit at local offsets (±0.55, 0) and (0, ±0.825)
in millimetres. The mask expansion is 0.07 mm. TI illustrates 79% paste
coverage with a 0.10 mm stencil. This version shortens and notches the
two central windows to avoid printing over open bores. The eight smaller
windows cover the fingers. All 11 contact faces land on the intended pads
in the STEP assembly. The converter switching loop, load capability and
thermal performance still need verification under load.

### Assembly review

Use [the selected stencil pair](../assembly/README.md) with its matching
placement table. Raw KiCad paste plots include the shield slots, holder
terminals and DNP lands. The build-specific stencil must omit
those features. Inspect the overlapping VBUS and GND deposits at J101
and the 0.40 mm plated switch slots. The
[TI assembly guide](https://www.ti.com/lit/an/slua271c/slua271c.pdf#page=11)
and [solder-mask process example](https://www.eurocircuits.com/technical-guidelines/pcb-manufacturing-technology/soldermask-for-via-holes-and-pads/)
illustrate why hole treatment and stencil construction need agreement
with the actual suppliers. See [plot checks](README.md#stack-and-process).

## Probe access and switch

J3 is a six-pad SWD probe site. The backlight run clears the contact field.
The reset via is at (63.75, 110.53) and the GND and +3V3 vias are at
(64.60, 109.26) and (64.60, 111.80). A rear copper exclusion keeps the
centre clear. No stencil aperture overlaps the six contacts. The closest
unrelated copper is 0.6063 mm from a pad. The
[Tag-Connect drawing, page 1](https://www.tag-connect.com/wp-content/uploads/bsk-pdf-manager/2019/12/TC2030-IDC-NL-Datasheet-Rev-B.pdf)
calls for 0.020 inches (0.508 mm). Check probe access with the panels fitted.

The [PTS847 edge footprint](../blackpants.pretty/PTS847MM160LSMTR2_Edge.kicad_mod)
uses the [C&K long-shield drawing, page 5](https://datasheet.lcsc.com/datasheet/pdf/ccac035244d10c61a13e82a3899b408e.pdf#page=5).
The terminal order follows view A. The project calls the shield tabs S1
and S2. All five pins are passive. The 3.84 × 1.40 mm board recess has
0.50 mm internal corner radii. Confirm the 0.10 mm nominal body clearance,
actuator travel and the 0.40 × 1.10 mm plated slots against a sample.

| PWR_BUTTON1 | Function | X mm | Y mm | Net |
| --- | --- | ---: | ---: | --- |
| 1 | Outer terminal | 117.65 | 65.209611 | /PWRON |
| 2 | Common | 117.65 | 66.359611 | GND |
| 3 | Outer terminal | 117.65 | 67.509611 | /PWRON |
| S1 | Shield | 118.20 | 64.009611 | GND |
| S2 | Shield | 118.20 | 68.709611 | GND |

## Radio and clock review

The UART labels describe the host. The A523 transmits to the module RX
and drives the module CTS from RTS. See the [A523 pin list](../A523/pinout.csv)
and [pin checks](../capture/design_checks.py).

| Host GPIO | U201 ball | Host signal | U701 pin | Module signal |
| --- | --- | --- | ---: | --- |
| PG6 | R5 | TX | 43 | RX |
| PG7 | U3 | RX | 42 | TX |
| PG8 | R4 | RTS | 44 | CTS |
| PG9 | U4 | CTS | 41 via R719 | RTS |

Fit the [Quectel FCS950RACMD](../step/Quectel-FCS950RACMD.step) and
R719 at 0 Ω. Keep PG9 as an input. Pins U701.24 and U201.AG11 are
unused. Verify wake, sleep, Bluetooth flow control and antenna matching
with the installed hardware. See the [radio checks](../capture/radio.md).

Y1 for the hub and Y201 for the processor use YXC X322524MOB4SI,
24 MHz, CL = 12 pF. Their four load capacitors are 18 pF each.
An equal pair contributes 9 pF in series. Confirm the effective
parasitics, startup and frequency over supply and temperature.
R5 is DNP. U3 has internal bias. See the
[Microchip USB251xB data sheet](https://ww1.microchip.com/downloads/aemDocuments/documents/UNG/ProductDocuments/DataSheets/USB251xB-xBi-Data-Sheet-DS00001692D.pdf#page=44).
Use the [pair and reference-plane checks](README.md) and
[schematic pin map](../capture/README.md) for the other interfaces.
