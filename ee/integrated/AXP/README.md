# A523 companion PMIC parts

`AXP:AXP717C` has 52 perimeter pins plus exposed pad 53, split into charger/control,
buck and LDO units. `AXP:AXP323` has 20 perimeter pins plus exposed pad 21.
The regulator units have enough pin spacing to draw their inductors and capacitors
directly alongside them. [review.pdf](review.pdf) shows the captured circuits.

Pin numbers and names were checked against X-Powers datasheets V1.1, PDF pages
7–8 for AXP717C and page 7 for AXP323, in [docs/a523](../../../docs/a523/README.md).
Every physical pin is explicit. Switching nodes are passive in the ERC model;
the schematic marks the regulated side of each output inductor with a power flag.
AXP717C FB3 is a power input because it also supplies CPUSLDO.

The footprints use Allwinner’s 0.4 mm pitch and 0.63 × 0.20 mm rounded
perimeter lands. AXP717C has a 4.6 × 4.6 mm exposed pad with 16 paste
openings covering 61.93%. AXP323 has a 1.65 × 1.65 mm exposed pad with
four openings covering 60.18%. The integrated board places the thermal
holes in the gaps. Recheck their alignment if reusing these footprints.
The earlier `layout/pmic-thermal-proposal.json` is historical.

The project includes the [AXP717C model](../step/AXP717C-QFN52.step) and
[AXP323 model](../step/AXP323.step). See the
[stencil checks](../layout/battery-and-models.md#thermal-pads-and-stencil)
before agreeing the stencil and via process with the assembler.

These generic part names do **not** specify the required factory configuration.
Procurement must obtain the A523 voltage/sequence profile and AXP323 EN/parallel
mode. See [capture status](../capture/README.md) before using this design.

Regenerate with `python3 ee/integrated/AXP/generate.py` from the repository root.
`capture/validate.py` checks pin tables, KiCad symbol round-trips, numbered pad
counts, orientation anchors and the critical captured nets.
