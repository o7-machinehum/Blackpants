# Blackpants board review

15 December 2026 · KiCad 10.0.9 · Six layers · 90 × 153 mm

**Keep F2 unpopulated and BT2 empty. This is a mechanical fit study.**
The [main board](../blackpants.kicad_pcb) and [root sheet](../blackpants.kicad_sch)
include both holders. Open [the project](../blackpants.kicad_pro) in KiCad.
The [schematic PDF](../capture/review.pdf) has all 27 sheets. The
[fitted STEP](../blackpants.step) includes the second holder without a cell.

## Contact routing

![Four matched views of the front contacts and rear holder lands](keebdeck-terminals.png)

From left to right the plots show Tab and Fn, BT2 positive and F2, right
bracket and Enter, and BT2 negative. Both sides use the front view. Rear
legends read backwards in this projection. Gold indicates openings over copper.

BT2 uses the full rectangular land pattern in the
[MYOUNG BH-18650-B1BA002 drawing](https://datasheet.lcsc.com/datasheet/pdf/5f2599547507c2c2cd861970e69d32be.pdf)
(WD-CP-088, 14 November 2018, page 1). The drawing shows positive on the
right when looking at the holder on the rear. Use the polarity marks for
orientation. The circled part callouts identify the moulding and terminal.
Keep the factory locating post intact on both holders.

The [project holder footprint](../blackpants.pretty/BH-18650-B1BA002_KeebDeck.kicad_mod)
uses two rectangular 7.77 × 7.35 mm copper, mask and paste apertures on a
79.26 mm pitch. Both terminals are undrilled. BT1 retains its original 7.46 × 6.47 mm
lands on a 79.34 mm pitch and a 2.39 mm locating hole at (39.175, 171.700).
Check the two land patterns separately when procuring the holder.

### BT2 locating hole

![Front copper around the BT2 locating hole and a section through the post](bt2-locator.svg)

The footprint includes a separate, unnumbered Ø2.40 mm non-plated hole.
Its local offset is (+35.84, +8.00) mm in the library. With BT2 placed on
the rear at 180°, the board coordinates are (39.185, 147.027278) mm when
viewed through the front. The drill file rounds Y to 147.027 mm. The hole
sits between Fn, A, left Shift and Z. The nearest exposed key contact
is Z, 0.569 mm from the drill edge. The ground pours on F.Cu, In1.Cu,
In4.Cu and B.Cu clear the bore by 0.150 mm. The other two copper layers
already cleared it. The keyboard and its dome sheet remain unmodified.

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
| BT1.1 | + | 35.325 | 163.700 | F1.2 only |
| BT1.2 | − | 114.665 | 163.700 | GND |
| F1.2 | Cell side | 42.000 | 176.400 | BT1.1 |
| F1.1 | System side | 46.275 | 176.400 | VBAT |
| BT2.1 | + | 35.395 | 139.027278 | F2.2 only |
| BT2.2 | − | 114.655 | 139.027278 | GND |
| F2.2 | Cell side | 33.750 | 132.7275 | BT2.1 |
| F2.1 | System side | 33.750 | 128.4525 | VBAT |
| TH901.1 | NTC | 53.000 | 176.400 | BAT_TS |
| TH901.2 | Return | 57.600 | 176.400 | GND |

The 2.35 mm wide unfused BT2 trace stays on B.Cu for 4.1225 mm. The six
0.50/0.30 mm vias are on the VBAT side of F2. The minimum rear clearance
from the union of the lands and modelled terminal metal to keyboard copper
is 2.345 mm at BT2 positive and 1.995 mm at negative. With mask ignored,
the closest unrelated copper to the positive lead is GND at 1.140 mm.
The BT1 positive lead has 1.103 mm. The closest drill edges to the BT2 lands
are 2.445 mm and 0.885 mm away. These are nominal geometry checks, before
assembly tolerances or solder spread.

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

The individual front pour exclusions keep GND at least 0.2126 mm from
each opening. All 17 local ground vias still meet the front pour. The
smallest separation from any opening to unrelated copper is 0.1967 mm at
a backlight feedback trace. The four revised sites have at least 0.2169 mm.
Each mask opening exposes its intended row and column. No via is exposed.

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

The schematic has one AXP717C charger. F1 and F2 feed the same VBAT node.
F1 carries the existing 4 A hold annotation. F2 has no selected rating and
is marked DNP. TH901 is the 10 kΩ at 25 °C sensor for the first cell only.
Its curve, physical attachment, insulated leads and charger thresholds need
validation. Leaving F2 open isolates the second positive terminal from VBAT.
An installed cell would still energise its exposed contact and the trace to F2.

Two branch fuses cannot control cross-charging between unequal cells or
prevent reverse insertion. Before enabling two removable cells, design and
verify independent current control, polarity handling, cell protection and
temperature supervision under insertion, charging and fault conditions.
[Analog Devices describes parallel battery management on page 34](https://www.analog.com/media/en/technical-documentation/data-sheets/max17330.pdf#page=34).
The [CPSC warning](https://www.cpsc.gov/Newsroom/News-Releases/2021/CPSC-Issues-Consumer-Safety-Warning-Serious-Injury-or-Death-Can-Occur-if-Lithium-Ion-Battery-Cells-Are-Separated-from-Battery-Packs-and-Used-to-Power-Devices)
addresses loose 18650 cells separated from packs. Use inert gauges for
mechanical tests. No powered cell tests were performed.

## 3D models

[models.csv](models.csv) lists the footprint, side, position, population,
model path, basis, offsets and rotations for all 286 references. The 272
physical component positions have 273 enabled model links. U14 uses separate
keymat and dome sheet models. There are 38 different assets, 19 under
`${KIPRJMOD}` and 19 in the standard `${KICAD10_3DMODEL_DIR}` library.
The standalone STEP works without the installed library.

- The fitted STEP excludes C701, C702, F2, R206, R207 and R504. It includes
  the U14 mechanics even though the keyboard is excluded from the electrical BOM.
- H1, H2, H3, H4, H6 and H7 are mounting features. J3, JP4–JP6, NT301 and
  TP2–TP3 are board contacts or links. S1 is artwork. These 14 references
  have no component body. Fasteners, cables and cells are absent.
- [Downloaded models and checksums](../step/cad-sources.csv) identify the
  EasyEDA records used for U1, U502, D901, D15–D22 and the two 1812 packages.
  The LED model represents the LTW-010DCG-SR-G variant. The PPTC is an
  envelope example, including for F2. Its CAD identity does not select the fuse.
- U201, U301 and U501 use drawing-based bodies from the
  [A523 drawing, figure 8-2](../../../docs/a523/A523_Datasheet_V1.4.pdf#page=131),
  [Nanya drawing, page 10](../../../docs/a523/NT6AN512T32AV_LPDDR4_V1.8.pdf#page=10)
  and [AXP717C drawing, page 49](../../../docs/a523/pmu_xpowers/AXP717C_Datasheet_V1.1_en.pdf#page=49).
  All 522 SoC and 200 RAM ball centres align with their PCB positions.
  U502 has a 90° local model rotation. L3 uses the
  [Vishay IFSC-1515AH outline](https://www.vishay.com/docs/34295/ifsc-1515ah-01.pdf).
- Both holders use the [same one-post model](../step/BT1-OnePost-Black.step)
  adapted from the [project CAD](../libs/BH-18650-B1BA002/BH-18650-B1BA002.step).
  Check the purchased parts and solder tails.
  U701 is a representative 12 × 12 mm, 44-pad module. Verify the exact radio,
  J701 SMA connector, J801 flex connector and 3225 Y1 package. TH901 models
  only its two lead exits. See the [panel fit notes](../../../mech/dual-18650/README.md).

## Thermal pads and stencil

The table uses the B.Cu and B.Paste Gerbers and the plated drill file.
Coverage divides printed area by the exposed copper area before drilling.
The gap is the shortest nominal distance between the drilled edge and the
nearest paste opening. The annular ring is included in the copper area.

| Pad | Ground holes | Openings | Paste coverage | Minimum gap |
| --- | ---: | ---: | ---: | ---: |
| U1.49 · STM32 | 2 | 16 | 62.41% | 0.166 mm |
| U501.53 · AXP717C | 9 | 16 | 61.93% | 0.123 mm |
| U502.21 · AXP323 | 4 | 4 | 60.18% | 0.085 mm |
| U901.11 · TPS61230 | 4 | 10 | 63.18% | 0.105 mm |

U1 keeps its 16 windows. Its two ground vias now sit between them.
U501 keeps its nine ground vias, with new rectangular apertures around
them. U502 uses four square apertures around a cross of four ground vias.
The [AXP generator](../AXP/generate.py) preserves both patterns. Fifteen
routed via bores remain in deliberately exposed ground pads. The four
holes at U901 are plated component holes with the heat-sink property.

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

- No stencil opening intersects a routed via bore or a U901 thermal hole.
  The nearest via-to-paste clearance is 0.0645 mm near U201.C26. Outside the
  intentional ground pads, the smallest opening-to-drill gap in solder mask
  is 0.0395 mm at that same site. Some mask openings expose part of a same-net
  via ring. None exposes a foreign via ring. Agree registration tolerances,
  via treatment, stencil thickness and void limits with the assembler.
  See [TI’s QFN and SON assembly guide](https://www.ti.com/lit/an/slua271c/slua271c.pdf#page=11).
- Paste crosses eight plated shield slots at J4, J5 and J101. Confirm how
  the shields will be soldered. Decide paste reductions for the large battery
  terminals. Exclude the 12 openings for the six DNP references from any
  fitted-only stencil unless the assembler specifies a different process.
- Confirm 0.40 mm plated switch slot capability, mask dams, copper thickness,
  the six-layer stack, finish and controlled impedance. The fabricator
  accepted the 0.35/0.15 mm via geometry. That covers 788 of 975 vias.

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
and [capture checks](../capture/validate.py).

| Host GPIO | U201 ball | Host signal | U701 pin | Module signal |
| --- | --- | --- | ---: | --- |
| PG6 | R5 | TX | 43 | RX |
| PG7 | U3 | RX | 42 | TX |
| PG8 | R4 | RTS | 44 | CTS |
| PG9 | U4 | CTS | 41 | RTS |

Verify the purchased radio against the actual land map before assembly.
The symbol specifies RTL8723DS and uses a generic module footprint. A
[similar 6223A-SRD module](https://cdn.ozdisan.com/public/product/assets/6223A-SRD.pdf)
can assign pin 41 to GND. The 32 kHz clock connection remains open.

The USB hub U3 uses Y1, a [24 MHz Citizen crystal](https://www.digikey.sg/en/products/detail/citizen-finedevice-co-ltd/CS325S24000000ABJT/2810614)
with an 18 pF load specification. C28 and C29 are both 10 pF.
[Microchip Figure 7-2, page 44](https://ww1.microchip.com/downloads/aemDocuments/documents/UNG/ProductDocuments/DataSheets/USB251xB-xBi-Data-Sheet-DS00001692D.pdf#page=44)
gives C1 = 2(CL − C0) − CS1 and C2 = 2(CL − C0) − CS2. With C0 set
to zero per the initial approximation in note 7-1, the fitted capacitors
imply 26 pF of pin and board capacitance per side. Check actual parasitics,
startup and frequency. R5 adds 1 MΩ in parallel with the internal 1 MΩ.
The review leaves these values unchanged.

## USB and display routing

Lengths in millimetres follow the routed centreline from pad to pad.
The USB rows include copper on both sides of each ESD device. Each
contact row of J101 has its own path to the shared pair. The difference
is positive minus negative. Package internals and vertical distances
are excluded. Both lines in a pair use the same number of vias.

| Path | Positive | Negative | Difference | Vias per line |
| --- | ---: | ---: | ---: | ---: |
| USB-C recovery · row A | 27.314 | 26.574 | +0.740 | 2 |
| USB-C recovery · row B | 25.029 | 25.769 | −0.740 | 2 |
| Hub upstream | 50.227 | 50.227 | <0.001 | 2 |
| Hub to J4 | 34.934 | 34.934 | <0.001 | 0 |
| Hub to J5 | 33.745 | 33.745 | <0.001 | 0 |
| Hub to STM32 | 14.593 | 14.593 | <0.001 | 2 |
| DSI clock | 43.423 | 43.423 | <0.001 | 2 |
| DSI data 0 | 41.683 | 41.683 | <0.001 | 2 |
| DSI data 1 | 41.683 | 41.683 | <0.001 | 2 |

The opposite signs for J101 reflect the two connector orientations.
Adding length to one shared line to cancel the offset for one row would
increase the offset for the other. All 22 named USB and DSI signal nets
were checked at same-layer, two-segment junctions. None turns through
90° or more. DSI clock is 1.740 mm longer than either data lane. Check
intra-pair and clock-to-data delay, impedance, coupling and return paths
against the actual stack and device timing constraints.

## Verification and remaining work

The saved PCB has 3,654 trace segments, 975 vias and 286 references.
An independent reconstruction of the six Gerber copper layers subtracted
the drilled holes and linked copper at the plated bore walls. All 514
named PCB nets are connected with no unintended inter-net overlaps.
JP4, JP5, JP6 and NT301 carry intentional etched links. All 1,076 drill
and slot coordinates match the PCB within 0.0005 mm per axis. This count
includes 94 plated component holes and seven non-plated holes. Three other
keyboard locating cutouts are in Edge.Cuts.

The main PCB and schematic agree on the U901 package and the saved
schematic update proposes no changes. C121 is on VBUS. R203 is the
33 Ω series resistor between U201.B12 and the SD clock via. The redundant
DDR_CA1_1 overlay was removed with the underlying copper retained.
The unused single-ended USART stubs were removed. The frozen DDR route
geometry matches the post-cleanup snapshot on all 66 DDR nets, including
1,246 segments and 89 vias. The old migration snapshot predates these
changes and has not been regenerated.

- **DRC** found zero errors and zero unconnected items. Of 272 board
  warnings, 199 concern U14 mask bridges, 22 concern plated keyboard holes
  inside BT2’s courtyard and 51 concern library differences. The dome
  openings expose their intended pairs of contacts. Both battery land
  clearances were checked independently of mask. The 211 parity warnings
  comprise 196 missing filter fields, three missing Assembly fields and
  12 footprint filter mismatches. No waivers were added.
- **ERC** found 10 errors and 119 warnings. U201.AG11 and U701.24 are
  open, and CLK32K only reaches R715.2 with no matching sheet pin.
  U201.J27, U201.J28 and U1.2 are open. The four power-input errors
  concern VBUS, GND, VCC_WIFI and +5V. Verify the sources and hierarchy
  before changing power flags. U901.3 already appears on +5V in the
  exported netlist.
- **Electrical sign-off** still requires checking the PMIC factory profile,
  power sequencing, USB and DDR timing and impedance, and bypass population.
  The saved VDD_DNR circuit has two 2.2 µF capacitors, C241 and C243.
  The historical [SoC generator](../capture/soc.py) also expects C242 and
  C244. Reconcile that difference with the selected reference design.
  There has been no powered prototype or functional validation.
