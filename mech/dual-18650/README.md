# Blackpants dual-holder fit study

**Leave F2 unpopulated and BT2 empty. Use inert gauges for test fitting.**
This revision pairs the [integrated PCB](../../ee/integrated/blackpants.kicad_pcb)
with the KeebDeck and two rear battery holders. The original
[R2 mechanical files](../r2) remain available. The
[board notes](../../ee/integrated/layout/battery-and-models.md) cover the
electrical limitations and the [BT2 locating hole](../../ee/integrated/layout/battery-and-models.md#bt2-locating-hole).

## What changed

- [Backpanel-Integrated.step](Backpanel-Integrated.step) extends the well
  24.672722 mm toward the upper board and increases its internal depth by
  1.50 mm to 20.50 mm. The original rear wall intersected the second
  holder. The revised part clears the PCB ledge and provides switch,
  BOOT0 and card access. The upper PCB remains partially open.
- [Frontpanel-KeebDeck.step](Frontpanel-KeebDeck.step) provides a 2.00 mm
  cavity above the keyboard seating plane, with relief for the radio,
  lights and keypad. Nominal contact between the silicone and panel is
  intentional. The dome sheet and keymat are separate parts.
- [blackpants.step](../../ee/integrated/blackpants.step) is the fitted PCB.
  It includes both empty holders. The optional F2 body appears only in
  the all-positions fit study. Fasteners, leads, cells, wiring and
  inserts are outside the fitted PCB model.

## Assembly coordinates

Dimensions are millimetres. The board STEP uses KiCad X and negative
KiCad Y. The board solid spans Z = 0 to 1.49332. Its component seating
planes are Z = −0.09064 on the rear and +1.58396 on the front. This
export excludes detailed copper thickness geometry.

Start with the PCB at its exported origin. Apply each rotation in order
about the fixed global origin, using the right-hand rule, then translate.

| Part | Rotation | Translation (X, Y, Z) |
| --- | --- | --- |
| Frontpanel-KeebDeck | None | (0, −0.04970, +3.28456) |
| Backpanel-Integrated | +90° around X, then +180° around Z | (75, −103.5, −0.09064) |

For a clearance study, use two Ø18.6 × 65.3 mm cylinders parallel to X.
The centres are (74.995, −163.700, −10.03064) at BT1 and
(75.025, −139.027278, −10.03064) at BT2. These dimensions are assumptions.
Check wrapped-cell dimensions, welds, end insulators and contact travel
against production samples.

## Nominal fit

The check used the exported solids including the six optional DNP
positions. Both revised panels reopened as valid single solids. They
had zero mutual overlap volume. No positive-volume collision appeared
between rigid parts in the checked assembly.

| Clearance | Minimum, mm |
| --- | ---: |
| BT2 locator tip to dome backing | 0.075 |
| BT2 locator to wall of Ø2.40 mm hole | 0.415 |
| Keycap to front aperture wall | 0.173 |
| Keyboard LEDs to dome sheet | 0.188 |
| USB-A bodies to rear panel | 0.196 |
| BT1 housing to panel | 0.564 |
| BT2 housing to panel | 0.544 |
| F1 and F2 body envelopes to panel | 0.400 and 0.550 |
| Cell gauge to inside of lid | 1.260 |

Keep both locating posts intact. At BT2, the modeled seating planes
are 1.6746 mm apart and the post projects 1.60 mm. Its ±0.20 mm
drawing tolerance exceeds the nominal height margin. Verify a recessed
tip on the assembled board before applying the dome sheet. Check Fn, A,
left Shift and Z for free travel and return.

The two cylinder gauges each intersect the relaxed holder clips and
spring contacts by 26.254 mm³. Check the actual deflection, retention,
side loading, insertion path and clearance to solder tails with the two
holders installed. Check all keys for free travel and return, especially
the four contacts without through holes. Verify the USB plug overmoulds,
card insertion and ejection, front flex bend, screw heads and driver
access on a physical mock-up. The nominal clearances exclude manufacturing
tolerances, material shrinkage, board flex, temperature rise and wear.
