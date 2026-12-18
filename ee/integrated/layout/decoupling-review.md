# Bypass paths on D3-01

The [measurements](bypass-paths.csv) cover 131 shunt capacitors on
the processor, memory, bias and regulator rails. The September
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

Seven measured supply approaches exceed 2 mm, down from eleven.
Two millimetres is a way to sort the list for review. No electrical
limit follows from it. C284 needs attention first. Its AVCC land is
2.76 mm from W6 in projection, but the front copper reaches a via
only after 10.25 mm. C280 and C256 share that via. The others are
C504, C508, C516 and C517. C508 reaches its IC without a via.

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
