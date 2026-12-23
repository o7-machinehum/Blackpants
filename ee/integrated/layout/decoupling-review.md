# Bypass paths on D3-02

The [measurements](bypass-paths.csv) cover 149 shunt capacitors on
the processor, memory, bias, regulator and lighting rails. The September
[placement review](decoupling-2026-09-09.md) and its JSON file refer
to an earlier revision which used soldered memory.

## CPU and SYS bank changes

Six capacitors moved. C222 and C223 stayed in place and share the new
CPU-B feed. All dimensions are in mm. Each pair gives the previous
and present length. The land listed is the nearest destination in
the new layout.

| Ref | Rail | Land | Projected | Supply access | Ground access |
| --- | --- | --- | ---: | ---: | ---: |
| C206 | SYS | U201.K10 | 3.66 → 3.18 | 1.20 → 0.81 | 1.48 → 0.77 |
| C207 | SYS | U201.L10 | 3.43 → 0.21 | 2.60 → 0.58 | 0.70 → 0.62 |
| C210 | SYS | U201.K19 | 5.48 → 1.63 | 1.17 → 0.73 | 0.71 → 1.10 |
| C211 | SYS | U201.K10 | 3.06 → 3.07 | 0.87 → 0.71 | 1.10 → 1.02 |
| C212 | SYS | U201.K10 | 5.00 → 4.99 | 2.03 → 0.56 | 0.55 → 0.58 |
| C222 | CPUB | U201.N19 | 3.39 → 3.39 | 2.66 → 0.77 | 1.47 → 1.47 |
| C223 | CPUB | U201.N19 | 3.95 → 3.95 | 1.74 → 1.70 | 1.14 → 1.14 |
| C224 | CPUB | U201.N19 | 2.95 → 2.94 | 3.86 → 0.51 | 0.49 → 0.50 |

* C207 is directly across the board from the video engine supply
  group. C210 moves toward K19 and uses a closer via. The old via
  stays because it also connects internal SYS copper.
* The extra SYS connection beside C212 shortens the access to the
  plane even though the nearest SYS ball is still about 5 mm away.
* C224 moves just enough to take a new 0.35/0.15 mm via and
  0.38 mm connection. It also shortens the feed to C222.
* Some ground connections are longer. C210 increases by about
  0.39 mm on the ground side. Confirm the impedance of the assembled
  network and measure ripple under load. See [resistive estimates](../capture/power.md#current-sharing-at-u201)
  for the separate DC check.

## Follow-up

Eleven of the 149 surface approaches exceed 2 mm. Use this threshold
to select locations for inspection. No electrical limit follows from
it. The [processor comparison](core-feeds.svg) shows the revised via
patterns at L501, L502, L505 and L506. The following distances are
in mm. The first column traces power and the second traces ground.

| Position | Supply | Ground | Copper path |
| --- | ---: | ---: | --- |
| C284 | 3.59 | 0.78 | The local via serving W6 and W7 replaces a 10.25 mm surface run. C240 moved and C244 rotated to free this path. |
| C280 / C256 | 3.17 / 2.20 | 0.63 / 0.93 | AVCC via at (66.40, 50.686). |
| C401 / C402 | 1.71 / 2.68 | 0.61 / 0.61 | Direct to J801.23 on the front. C401 is the 100 nF part nearest the connector. |
| C804 | 1.60 | 0.57 | Direct to J801.22, down from 3.84 mm. C803 bypasses U802 separately. |
| C501 / C553 | 0.85 / 0.60 | 0.78 / 0.78 | Each 4.7 µF input capacitor reaches a separate VBUS barrel. The two returns share a new 0.40/0.20 barrel at (99.275, 68.610). Verify the effective input capacitance and [USB inrush](../capture/bypass.md#usb-c-connection). |
| C532 / C534 | 0.91 / 0.74 | 0.94 / 1.74 | Separate CLDO2 and CLDO4 feeds to the panel. |
| C44 / C802 | 3.09 / 2.28 | 1.19 / 1.23 | Keyboard and display output capacitors reach their diode lands on the same face. |
| C515 / C517 | 0.91 / 2.23 | 0.90 / 0.72 | Both reach the lower SYS via near L502. |
| C543 / C544 | 1.24 / 1.24 | 0.92 / 0.92 | CPU-B banks on the L506 and L505 sides. |

The detector and gate bypasses are on the front.
C921 goes directly to U922.1 and C925 to U923.5. Their power and
ground distances are 2.60 / 0.67 and 1.70 / 0.66 mm respectively.
C10 and C11 have supply connections of 0.59 and 0.61 mm near the
new STM32 LQFP.

The other approaches over 2 mm are C504, C508 and C516.
C508 reaches the IC directly and C516 reaches L503.2. Probe ripple
at the destination and the capacitor with short ground connections.
See [the capacitance estimates](../capture/bypass.md) and
[display power routing](display-supply.svg).

## How to read the results

1. Map the parts to their destination reference in
   [bypass_paths.py](bypass_paths.py). Measure from terminal 1 to
   the nearest land of that reference on the same net in XY. This
   projected distance ignores the board thickness and the route.
2. Follow the plotted surface copper from terminal 1 to an accessible
   plated hole centre or a destination land on that face. For terminal 2
   find a ground hole. These are separate measurements in the plane
   of the board, before subtracting the holes.
3. Exclude a 35 µm border from each patch. Test the direct line, then
   use a visibility graph with corners from a 42 µm inset simplified
   to 4 µm. Dijkstra's algorithm finds the shortest available path on
   that graph. Every leg has to stay inside the 35 µm inset.

The result estimates surface access. It omits current distribution,
barrels, internal planes, package routing, the rest of each return loop
and capacitor characteristics. A shorter approach alone does not
establish a lower loop inductance.
