# Blackhat D3-02 fit review

Open the [live Onshape assembly](https://cad.onshape.com/documents/6a1c0bed9d7b2185bd681ce7/w/bfe141fd2b901c9fb6331148/e/e46e1d66bc329892300ebf7a)
or [download the complete STEP](Blackhat-D3-02.step). For a quick local
inspection, open [the interactive model](fit.html) in a WebGL browser.
Select [**Front**](fit.html#front) to check the centred screen,
**Exploded** to see the stack or **Service** for both cell bays.
The interactive model omits some contacts and small details.
Use the STEP for dimensions.

The R1.1 board is one composite in Onshape, including its screen,
KeebDeck, socket and SO-DIMM. The PCB is fixed at the origin and the
covers share its datum in one rigid group. Hide a cover with its
eye icon to see inside. The local STEP includes the insulating supports,
face seals and screw gauges. Use the [insert drawing](insert-locations.pdf)
for the [rear part](Backpanel-Integrated.step). Order plain holes. Fit
the M2 inserts separately after printing.

[![Exploded enclosure, screen, keyboard, carrier and socketed memory](exploded.png)](fit.html)

**First article required.** The window, display contacts and flex are
based on catalogue dimensions and a reference carrier. Confirm them on
an exact W395HDC001-A sample. Use inert gauge cylinders for the holder
study and keep both bays empty during electrical qualification.

## Files and datums

All five STEP groups are already aligned at the board origin. Insert with
Z up and identity transforms. X points right, KiCad Y increases toward the
bottom of the keyboard and becomes negative Y in CAD. Do not apply the
D3-01 cover offsets. The assembled file already includes the screen,
rubber keys, dome sheet and memory module.

| Input | Solids | What it contains |
| --- | ---: | --- |
| [KiCad export](../../../ee/integrated/blackpants.step) | 2,910 | Board and all fitted component models |
| [Front](Frontpanel-LCD.step) | 1 | Raised display frame and the original KeebDeck key openings |
| [Rear](Backpanel-Integrated.step) | 1 | Full back, twin bays, board seats and four M2 insert bosses |
| [Supports and seals](LCD-Allowances.step) | 12 | Eight insulating supports and four face seals at assembled thickness |
| [Fastener gauges](Fastener-Gauges.step) | 4 | Shank, countersink and length checks |
| [Separate inert gauges](Bay-gauges.step) | 2 | One cylinder per bay, excluded from the assembly |
| [Screen locator](Screen-locator.step) | 1 | Removable assembly tool, excluded from the assembly |
| [M2 test coupon](M2-insert-test.step) | 1 | H2 corner for an insert trial, excluded from the assembly |

Run `python3 assemble_step.py` in this folder after updating the fitted
KiCad STEP. The [packer](assemble_step.py) checks the five AP214 headers
and reference numbers, then places each group at the common origin.
The exported assembly has 2,928 solids. On readback the solid counts,
face and edge counts, bounding boxes and individual volumes matched
each of the five source groups at the displayed precision.

## Editable Onshape covers

Open [Enclosure · D3-02](https://cad.onshape.com/documents/6a1c0bed9d7b2185bd681ce7/w/bfe141fd2b901c9fb6331148/e/2238ffaeb92b0cc40d3147a2)
and edit **Blackhat D3-02 housing 1**. The default builds both parts
on the KiCad datum. The [housing source](Blackhat-D3-02-Housing.fs)
matches the [Feature Studio](https://cad.onshape.com/documents/6a1c0bed9d7b2185bd681ce7/w/bfe141fd2b901c9fb6331148/e/706bcda3357cbd3f4eae8066).
Generate the locator separately for assembly. It occupies space needed
by the cover. The [fit gauges](Blackhat-D3-02.fs) in
[the fit studio](https://cad.onshape.com/documents/6a1c0bed9d7b2185bd681ce7/w/bfe141fd2b901c9fb6331148/e/d9f3105fb30db8d7a2f8e0e9) provide simple
packaging envelopes, pocket tools or the insulating stack. Use them
separately from the populated board.

| Mode | Defaults in mm | Onshape volume, mm³ | STEP volume, mm³ |
| --- | --- | ---: | ---: |
| Front | 3.15 support, 0.35 seal, 0.355 optical margin | 18,091.406 | 18,091.128 |
| Rear | 25.50 at the cells, Ø2.60 pilot bores | 44,995.168 | 44,995.118 |
| Locator | 0.10 side play, Ø2.60 locating pins | 6,328.311 | 6,328.311 |

The default housing feature produces both covers and a composite
of the eight display supports and four seals. Only the nominal stack
was checked against the components. Both cover volumes agree with
their STEP exports to within 0.002%.
Use the STEP group for reference dimensions.
Match the support height, compressed seal and **Left tray edge to active
image** in both features. The last parameter defaults to 1.45 mm and
accepts 1.45–2.20 mm. It moves the image, window and face seals together
in X while keeping the pocket, tray, cable and connector in place.
Changing these values requires rechecking the bend, connector
and fasteners. Use the locator only with the front removed.

## Rear cover and inserts

The covers share a **93.60 × 156.60 mm** outline with R4.30 corners.
The extents are X 28.20–121.80 and Y 25.20–181.80. The antenna jack
projects to X 22.95. The case is 34.175 deep at its thickest, with 12.00
behind the radio and memory and 25.50 behind the cells. The back covers
the full board. There are openings for the antenna, USB, card and power
button. The front has no indicator hole and the back has no BOOT0
opening. J3 remains accessible with the rear cover off. The round H6 peg and X-relieved H7 peg are Ø2.30 at
their widest point. They project 1.00 from the rear seat.

**Keep the four M2 locations.** Use the [quote drawing](M2-insert-quote.pdf)
to ask PCBWay whether it can supply and install the specified brass inserts.
Confirm its process and pilot dimensions before ordering. For a print-only
order, use the [empty-bore drawing](insert-locations.pdf) instead. The four compact bosses
fall outside [JLC3DP's standard insert service](https://jlc3dp.com/help/article/threaded-insert-service).
Use a heat-set compatible thermoplastic and install the brass inserts
separately, with the PCB removed. Verify the material, bore size, retention
and resistance to splitting on the [M2 test coupon](M2-insert-test.step).

The coupon is a separate 12 × 12 × 12 mm sample of the H2 corner.
It keeps the curved exterior, web, pilot and floor of the released
rear STEP. Use the same material, print orientation and finishing
process as the rear cover. Reject splitting, a raised rim or an insert
that turns with the fastener. Repeat these checks on an actual cover.
The sample cannot reproduce the thermal mass of the whole case.
Keep it out of the assembly.

Use four **M2 × 0.4 inserts, 4.00 long and 2.80 outside diameter**.
See the [2.8 mm OD series and pilot chart](https://www.3dprintergear.com.au/m2-brass-threaded-heat-set-insert).
Check that exact size before ordering. A different OD needs a new pilot.
Each Ø2.60 × 5.50 blind bore sits in Ø8.80 of material to a depth of
8.85. The nominal radial wall is 3.10, with at least 3.35 below the
flat bottom. Require at least 3.00 around the finished pilot. Gauge
each bore before installation. Seat the insert flush on the PCB side,
clear of the plated board and free of raised plastic.

All four bores passed a solid comparison on the exported STEP.
An Ø8.80 × 8.85 cylinder minus the Ø2.60 × 5.50 recess fit entirely
within the plastic at each location. The pilot itself was clear.
These checks describe the nominal model. Measure the printed wall.

The [A4 drawing](insert-locations.pdf) gives offsets from the projected
upper-left corner of the cover. These coordinates use the PCB datum.

| PCB holes | X, mm | Y, mm | Screw including head | Penetration | Tip to blind floor |
| --- | --- | ---: | --- | ---: | ---: |
| H1 and H2, display end | 33.00 and 117.00 | 30.00 | 2 × M2 × 12 | 3.475 | 2.025 |
| H4 and H3, keyboard end | 32.90 and 117.10 | 177.10 | 2 × M2 × 8 | 3.675 | 1.825 |

The front has Ø2.40 through holes and 90° countersinks, Ø4.10 at the
mouth and 0.85 deep. The [M2 countersunk head gauge](https://engineeringhardware.com/guide/size/m2-phillips-countersunk-screws/)
uses a Ø3.80 head seated 0.15 below the face. Check the actual screw
profile, thread runout, length tolerance and installed insert before
tightening. The STEP has four screw gauges and empty insert holes.

All four screws pass through the existing Ø2.70 plated PCB holes.
At H4 and H3 the paired bores and countersinks are shifted outward by
0.10 in X and 0.10 in Y to gain space for BT1. The screw shanks clear
the hole walls by 0.350 at the display and 0.209 at the keyboard.
Test the entire pattern on a print. Centre the board on the pegs and
start all four screws by hand. Reject a tight fit or bent board.
The front bears on the mounting annuli, with a nominal seam gap of
0.20. Verify the gap, thread engagement, clamp load and key return
with the actual assembled PCB. Remove the locating jig before closing.

With the board supported on its seats, bring each cover straight in
along Z. A continuous sweep against the populated board, using a
0.009 mm mesh deflection, found no obstruction over the last 60 mm
of travel. The front meets the four compressed seals and U14 at the
seated position. The rear clears both inert gauges. The countersinks
also passed a separate solid intersection check with the four heads
seated and at twelve lifts up to 12 mm. These checks assume straight
insertion, nominal parts and no loose wires in the closing path.

The top two insulating bosses partly cover the unsoldered FID4 and FID5
mask openings after assembly. The nearer soldered opening at J701
clears the H1 cylinder by 0.745 in plan. Check the antenna joint and
the holder against the printed surfaces before applying torque.

## Screen, fold and connector

![Panel mounting plan and a section through the right-hand flex](fit.svg)

Dimensions are in mm. The board solid spans Z = 0 to 1.49332. The rear and
front component seating planes are −0.09064 and +1.58396. Confirm the
finished board thickness and bow with the fabricator. DS801 uses the
[74.83 × 78.98 × 2.10 catalogue outline](https://lcddisplay.co/wp-content/uploads/2024/05/Fengxiao-production.pdf#page=4).
The 78.98 direction runs left to right. The panel model and the
[pin map](../../../ee/integrated/capture/display.md) assume that the
flex exits at the right and returns under the module.

| Feature | Nominal geometry |
| --- | --- |
| Tray | X 37.585–116.565, KiCad Y 34.085–108.915. Back at Z 4.73396 |
| Active area | 71.93 square about (75.000, 71.50). Face at Z 6.83396 |
| Opening | X 38.680–111.320, Y 35.180–107.820. Radius 0.58, outer chamfer 0.63 at 45° |
| Pocket | X 37.085–117.065, Y 33.585–109.415, lip at Z 7.18396 |
| Upper face | Z 8.58396. Aperture wall 1.40 above the gasket |
| J801 | (94.055, 71.50), slide lock, upper contacts, 0.50 pitch |
| Cable | Assumed 15.50 wide, 0.12 flex, 0.30 stiffened tip, 6.00 stiffener, 3.00 exposed |
| Fold | Modelled neutral radius 1.395. Rightmost extent X 118.250 |
| Datum | Optical centre X 75.000, tray centre X 77.075. Both centres use Y 71.500 |

The [WHY2025 tray footprint](https://gitlab.com/why2025/team-badge/Hardware/-/blob/1877103408e0efcd2d6a4a5df5e9a98804151181/Carrier/libs/W395HDC001-A.pretty/W395HDC001-A.kicad_mod)
and [active opening](https://gitlab.com/why2025/team-badge/Hardware/-/blob/1877103408e0efcd2d6a4a5df5e9a98804151181/Frontpanel/frontpanel.pretty/W395HDC001-A_cutoutAA.kicad_mod)
locate the lit image off centre. Rotating that reference by 180° to
put the cable on the right gives a 1.45 inset at the left, top and
bottom, with 5.60 at the right. The image centre sits 2.075 left of
the tray centre. The reference 3D mesh is smaller than the footprint
and catalogue. Measure the tray and lit pixels before cutting the cover.

Use the [window clearance check](window.html) to compare the sample
with the nominal cover. Each straight edge has 0.355 clearance. The
rounded corners reduce the shortest gap to 0.262. A simultaneous shift
of just 0.185 along both axes consumes that corner margin. The aperture
has 0.77 of straight wall above the seal before the chamfer starts.
The 0.50 side clearance exceeds the 0.355 optical margin. Locate from
the **lit image** in a fixture before bonding. A panel pushed up against
a pocket wall can hide part of the last row or column. Include image
registration, cover tolerances, adhesive spread and off-axis clipping
in the inspection. The eight supports are 3.15 high and the seals are
0.35 thick after compression. Check that the stepped pocket cannot load
the glass and that the tray clears nearby parts as the cover flexes.

Check stiffener thickness, exposed side, insertion depth and the actual
minimum static bend radius before folding a cable. Insert with the latch
open before seating the module. A dry-fit assembly should allow removal
without pulling the copper over a component edge. All 30 modelled fingers
touch their assigned contacts. The exact cable drawing remains outstanding.

### Inserting the flex

The [insertion check](insertion.html) uses a 6 mm approach at 60° followed
by a 120° roll. It assumes 27.43 mm of free length, including the stiffener.
Allow 48 mm to the right of the board and 82 above its front face, plus
space for fingers and tools. Across 2,521 samples the minimum projected
tray gap was 0.50 to U701, 1.15 to J801, 1.53 to J4 and 1.75 to the switch.
Subtract up to 0.036 for interpolation. At 0° the simplified J4 envelope
leaves just 0.008 horizontally. The detailed J4 solid clears by 2.345
at that pose. Try the tilted sequence first with a nonconductive gauge.
Verify full latch travel and actual bend limits before fitting the LCD.

C501 and C553 sit under the end of the 6.00 stiffener when seated.
C502 passes under it as the tip advances. The 0.33 thick tip case
leaves 0.23 above C501 and C553, and only **0.13** above C502 at the
assumed maximum assembled heights of 0.80 and 0.90. Check cable sag,
solder thickness and board bow. Each of the eight insulating supports
has at least 1.05 in plan to the closest front solder mask opening and
1.14 to the closest component body.

## Centre the display

The [removable locator](fit.html#jig) uses a round pin at H1 and an
X-relieved pin at H2, spaced 84.00 apart. Both are 2.60 across the
locating diameter and project 1.26 below three Ø4.20 feet at H1, H2
and H6. H7 is clear of the tray. Nominal radial play in a 2.70 bore is
0.05. Measure the holes and pins. Make the tool from smooth insulating
material and deburr the flex relief. Reject tight or rocking fits.

The eight insulating strips bond the rigid back of the tray to the board.
Use [the support outlines](LCD-Allowances.step) as templates. For a
first fit, a 2.85 mm insulating spacer with 0.15 mm adhesive on each face
gives 3.15 mm overall. Measure the assembled stack before bonding.
Keep adhesive off the flex and components. The four soft seals sit
between the face and the front lip at 0.35 mm compressed thickness.
Verify compression and adhesive compatibility with the panel supplier.

1. Leave the covers and screws off. Dry-fit the eight supports.
   Connect the flex with power disconnected. Keep it clear of the right
   edge of the tool and lower the module onto its supports.
2. Lower the locator squarely over the module with the slot to the right.
   Its 79.18 × 75.03 window has 0.10 nominal play per side. Stop if it
   catches the flex or bears on a component. The model cleared the
   display at six lift heights from zero to 3.0.
3. Hold the tray in place and lift the tool straight off. Check placement
   with the temporary seals and cover. After the electrical tests
   in [display.md](../../../ee/integrated/capture/display.md), show the
   [720 × 720 test pattern](../../../ee/integrated/capture/panel-720.png)
   at native resolution. Verify that the white perimeter and all four
   corners are visible straight on. Repeat at the required viewing angles.
4. Power down before adjusting. Mark the accepted position, bond to the
   supports following the adhesive specification, then repeat the optical
   check with the cover secured. Keep the outer white line visible. The
   cyan, yellow and magenta lines lie 2, 4 and 8 pixels in from the edge.

Nominal edge clearance in the locator does not account for registration
of the image within the tray, tool tolerances or movement of the cover on
its screws. Inspect those on a sample before making production tooling.

## Fit results

The case check tested the component models, seals, inert cell gauges,
screws and board against each cover. There were 121 groups
within 2 mm of the front and 16 within 2 mm of the back. No positive
intersection volume was measured between the board assembly and
the covers. The keymat flange, support faces and seals
seat intentionally. Mechanical results are nominal CAD values.

| Check | Gap, mm | Qualification |
| --- | ---: | --- |
| Seated tail to C501, C553 / C502 | 0.56 / 0.44 | 0.26 / 0.34 with a 0.30 tip, maximum MLCC envelopes and 0.10 solder |
| Tray to U701 | 0.80 | 0.50 with a 12.35 × 12.35 × 2.65 envelope |
| Front to J701 and C703 | 0.45 and 0.55 | Check protruding leads, fillets and antenna engagement |
| Moving keymat to openings | 0.173 | Sampled at 0.2, 0.4 and 0.6 downward travel. Verify individual keys and return |
| Dome sheet to cover | 0.295 | Inspect adhesive and backing flatness |
| BT2 post tip to dome backing | 0.0746 | Upper projection tolerance can raise the backing by 0.1254 |
| USB-A shells to rear wall | 0.450 | Check plug mouldings and both ports together |
| F1 and F2 to rear | 2.605 and 2.655 | Check service access and clearance to hardware |
| BT1 and BT2 to rear | 0.312 and 2.310 | Check corners of BT1 against the new bosses and verify retention finger travel |
| Locating pegs to H6/H7 | 0.20 radial | Check finished hole and printed pin diameters |
| Rear to J701 and J301 | 0.50 and 1.17 | Confirm antenna and tool access |
| Seated SO-DIMM | 204 of 204 | Each finger meets one spring at the same X. Check insertion and latch motion |

Keep both locating posts. Gauge the **soldered** holder before bonding
the sheet and reject an assembly with a proud post. Verify Fn, A, left
Shift, Z and all remaining keys with the cover torqued. See the
[locator section and contact clearances](../../../ee/integrated/layout/battery-and-models.md#bt2-locating-hole).

Use Ø18.6 × 65.3 inert cylinders. At 12.80 behind the rear seat each
clears the lid by 1.40. At 13.32 each clears it by 0.88. In each case
the intersections are confined to two undeformed contacts and four
flexing fingers. Check force, wrapper clearance, lead routing, sensor
retention and lid closure with both bays occupied by gauges.

Free sensor wires, adhesives, screw tolerances and board bow still need a physical build.
