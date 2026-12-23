# Blackhat enclosure

Use [D3-02](D3-02/README.md) for the **W395HDC001-A** board. Its
[combined assembly](D3-02/Blackhat-D3-02.step), [interactive model](D3-02/fit.html)
and [screen placement tool](D3-02/Screen-locator.step) use a shared
datum. The translations below apply only to the older enclosure.

## D3-01 holder, keyboard and display fit (archive)

Use the [D3-01 rear cover](D3-01/Backpanel-Integrated.step) and one
[D3-01 front for keyboard fit](D3-01/Frontpanel-KeebDeck.step) or
[D3-01 front for the LCD](D3-01/Frontpanel-LCD.step). The similarly
named covers in this directory are earlier design studies. Their
battery depth, keyboard relief or USB openings differ. Use the D3-01
supports for the display option.

Fit both fuses on the [main PCB](../../ee/integrated/blackpants.kicad_pcb).
**Keep the bays empty during board qualification.** Use inert gauges
for the fit study and current-limited emulators for electrical tests.
The [holder notes](../../ee/integrated/layout/battery-and-models.md)
cover the post holes, terminals and protection circuits.

## Assembly coordinates

Start with [blackpants.step](../../ee/integrated/blackpants.step)
at its exported origin. Coordinates below are millimetres. Apply
rotations in order about the fixed global origin with the right-hand
rule, then translate. KiCad Y becomes negative Y in the STEP export.

| Part | Rotation | Translation (X, Y, Z) |
| --- | --- | --- |
| Either D3-01 front | None | (0, −0.04970, +3.28456) |
| D3-01 rear | +90° around X, then +180° around Z | (75, −103.5, −0.09064) |
| [Display and tail](Z34017-P20-771S-Y1.step) | None | (0, 0, 0) |
| [D3-01 supports and seals](D3-01/LCD-Allowances.step) | None | (0, 0, 0) |

The board solid spans Z = 0 to 1.49332. The rear and front seating
planes are −0.09064 and +1.58396. The STEP export omits detailed
copper geometry. Size tooling from the fabricator's finished stack.

## Depth and retention

![Section through the rear holder with a cell gauge and two lid depths](D3-01/holder-depth.svg)

The earlier 9.94 mm axis estimate put the cylinder through both
fixed walls of the holder. The minimum nominal axis depth for an
18.6 mm gauge in the supplier model is 8.36 + √(9.30² − 8.392²),
about **12.37 mm**. The D3-01 rear now has a 23.50 mm deep well.
The extra 3 mm lies below the ports and reliefs. The geometry down
to 17 mm below the rear seating plane is unchanged. Check fastener
and insert engagement against this deeper part.

Use two Ø18.6 × 65.3 mm gauges with their axes parallel to X. For
a seating depth `h` the centres are (74.995, −163.700, −0.09064 − h)
and (75.025, −139.027278, −0.09064 − h). At h = 12.8 the old cover
cuts into the cylinder by 1.60 mm. The new one clears it by 1.40 mm.
Both bays clear the lid by 0.88 mm at h = 13.32.

The model shows **undeformed** clips and contacts. At the three
depths in the figure, the only holder intersections with the gauge
are the four flexible fingers and two end contacts. This identifies
where deflection is needed. Verify travel, insertion and removal
force, retention, both terminal contact patches, wrapper clearance,
the two insulated sensor leads and the space between loaded holders.
Test with the lid closed and with both bays occupied by gauges.

## Clearances to check on samples

The fitted assembly omits DNP parts, fasteners, loose cells, wires and
the free ends of sensor leads. The solid checks include a seated
SO-DIMM. All 204 modeled fingers meet their socket contacts. Check
the exact module, key, latch travel and service access before tooling.

| Pair | Minimum gap, mm |
| --- | ---: |
| BT2 post tip to dome backing | 0.075 |
| BT2 post to hole wall | 0.415 |
| Keycap to KeebDeck aperture, through 0.6 mm travel | 0.173 |
| J701 to either front | 0.275 |
| Dome sheet to either front | 0.295 |
| C540 to rear | 1.332 |
| C549 and C550 to rear | 1.000 and 1.011 |
| U306 and R351 to upper LCD support | 2.810 and 0.730 |
| R212 to upper LCD support | 0.500 |
| USB-A shells to rear | 0.446 |
| U701 to KeebDeck or LCD front | 0.450 or 0.500 |
| C703 to either front | 0.550 |
| Q905, R996 and D909 to either front | 0.600, 1.450 and 0.690 |
| R960 to rear | 0.570 |
| BT1 and BT2 bodies to rear | 0.780 and 0.760 |
| F1 and F2 bodies to rear | 0.755 and 0.805 |
| LCD to U701, J801 and U802 | 0.800, 1.150 and 2.300 |

Keep both locating posts intact. Each holder has a Ø2.40 mm
non-plated hole. The 1.60 mm post and its ±0.20 mm tolerance leave
a potential interference with the dome backing even though the
nominal STEP clears. Measure the tip after soldering and before
bonding the sheet. Test every key, especially Fn, A, left Shift and Z.
Check for free return with the front secured. The keymat flange
seats against the cover. The revised front relief clears the
components below the keyboard. Verify switch travel, card removal,
USB plug housings, screw heads and driver clearance on a mock-up.

## Rear wall and upper display support

![Sections through C549, R351 and U306](D3-01/clearances.svg)

The rear crosswall spans Y = 77 to 79 in the PCB frame. Its 3.00 mm
deep recess runs from X = 44.225 to 71.500. The earlier step at
70.225 crossed the body of C549. The revised cut also clears a
1.90 × 0.96 mm gauge projecting 0.76 mm from the board by 0.55 mm
at C549 and C550. Check actual solder fillets before clamping.

The upper LCD support is 41.00 × 1.25 × 3.15 mm. Put its footprint
at X = 54.50–95.50, Y = 41.20–42.45. This moves the right edge
clear of U306 and R351. The closest front mask opening belongs to
R212, 0.43 mm from the support. The remaining four supports and
the four front seals retain their positions. Use insulating
supports. Check adhesive spread, compression and registration on
samples. The reduced bearing area needs a load and flex check.

## Clearance for cell monitoring

![Lower front cavity through Q905 and D909](D3-01/sensor-pocket.svg)

Both D3-01 front covers include the same pocket under the lower edge.
Continue the 1.80 mm deep cavity over X = 70.25–79.75 from Y = 174.65
to 178.35 with 0.80 mm corner radii. Retain a 1.00 mm roof and a
1.65 mm rim. The extra space keeps the case off Q905, R996 and D909
when the first cell is monitored. Their nominal clearances are in
the table above. An enlarged gauge extending each body 0.23 mm in
X and 0.31 mm in Y on each side, with at least 0.22 mm added to the
height, still clears the cover by 0.38 mm or more. Check assembled
height, case deflection and clamping force on the real parts.

## Upper cover and screw fit

Both fronts use the same six PCB holes. The top left screw goes at
H1 (33, 30) in PCB coordinates. **Do not drill at (33, 42).** That
opening in the earlier cover sits over the antenna feed. The new
corner covers the SO-DIMM termination components and has a 1.53 mm
roof above the SMA pins. The SMA recess clears Ø1.52 × 2.45 mm
solder joint gauges by at least 0.15 mm. Inspect actual protrusion,
hand-solder fillets and cover alignment. The adjacent relief extends
to Y = 54.65 to clear L701, D702 and the input capacitors. It
preserves a 1.00 mm sidewall. A 1.55 mm tall C703 leaves 0.25 mm.

The following are interference gauges, pending hardware selection.
The front holes have a 2.70 mm bore and a 90° countersink. A 2.50 mm
shank with a 4.60 mm flush head clears all six nominal bores.
Lengths measured from the top of the head were 10 mm for H1–H4 and
12 mm for H6 and H7. There is just 0.10 mm nominal radial clearance
at the PCB. Gauge the full tolerances before cutting tooling.

* The rear shell starts at Y = 77. H1 and H2 need separate rear
  retention. Check the nuts and access with the actual antenna.
  The Ø5.40 mm rear nut envelope at H1 clears J701 by 2.975 mm.
  A Ø6 mm driver clears it by 2.675 mm.
* The four lower posts have Ø3.60 mm insert cavities with 6.50 mm
  straight depth. Confirm insert geometry, pull-out, engagement
  and torque on the selected material. Do not allow bottoming.

The KeebDeck front has a 13.30 mm square corner relief above U701
with a 2.80 mm cavity and a local minimum roof of 0.50 mm at the
window bevel. An oversized 12.35 × 12.35 × 2.65 mm radio envelope
leaves 0.15 mm to that cover and 0.20 mm to the LCD cover. Check
moulding or printing capability, flex and tolerance on both parts.

## Display option

![Display seating and cable path](display-fold.svg)

The LCD front uses the supports and seals above. The seal interfaces
and the keymat flange intentionally touch. The 20 modeled tail fingers
meet their contacts on a 0.50 mm pitch. J801 pin 1 mates with LCD
pad 20. Check [clock polarity and startup](../../ee/integrated/capture/display.md)
against the supplier's release drawing. Confirm the allowable flex
bend radius, tail length, contact exposure and latch access with
samples before folding any production parts.

![Radio and charge indicator relief](display-rail.svg)

These gaps are nominal. Include case shrinkage, board bow, connector
and component tolerances, solder height and seal compression in the
tooling review.
