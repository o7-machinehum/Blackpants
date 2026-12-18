# Archive · A523 LPDDR4

This study predates D3-01. Use the [current DDR3L design](../DDR3L/README.md)
and [assembly BOM](../assembly/bom.csv) for the integrated board.

The former U301 was **SK hynix H9HCNNNBKUMLXR-NEE**, 16 Gb (2 GB).
The [sourcing review](sourcing.md) covers stock, the lower-cost options,
the proposed 4 GB part and the qualification steps.

The original Nanya NT6AN512T32AV-J2 and selected Hynix symbols use the
same [200-ball map](pinout.csv). Each symbol has six units for channel A
data, channel B data, command and clock, power, ground and reserved balls.
P and N distinguish the true and complementary strobes and clocks.
The [data swizzle](a523-swizzle.json) follows the routed board.

U301 uses a 10 × 15 mm footprint with 0.80 × 0.65 mm pitch, 0.30 mm
lands, 0.05 mm radial mask expansion and A1 at the upper left when
viewed from the package top. NC and DNU balls must stay free of tracks,
vias and pours. The [Hynix STEP](../step/SK-hynix-H9HCNNNBKUMLXR-FBGA200.step)
uses the manufacturer's nominal dimensions and ball grid. The internal
layers and corner detail are illustrative.

Run `python3 verify_hynix.py` to check the manufacturer drawing against
the saved pin table. The original `generate.py` describes the Nanya
capture only. Regenerating it over the active library would discard the
Hynix symbol. Keep legacy generation separate from the live project.
See [reference documents](../../../docs/a523/README.md) and
[the assembly review](../README.md) for outstanding checks.

See the [DDR3L SO-DIMM study](ddr3l-study.md) for module capacities,
projected cost, placement conflicts and boot requirements for a new layout.
