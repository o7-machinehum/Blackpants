# Blackpants D3-01

Open [blackpants.kicad_pro](blackpants.kicad_pro) in KiCad 10. The active
design uses an Allwinner A523, AXP717C and AXP323, an eight-layer
90 × 153 mm board and a 204-contact DDR3L SO-DIMM socket on the rear.
The two empty 18650 holders have independent fuses and switched paths
to a common system rail. Fit F1 and F2 for this revision.

**Engineering build on hold.** Start electrical tests with current-limited
cell emulators and empty bays. The unmodified module interface needs
board-specific initialization, training, timing and power validation.
Confirm PMIC factory programming, qualify the cell circuits and obtain
stack and assembly approvals before manufacturing a production lot.

| Review | Project files |
| --- | --- |
| Schematics | [28-sheet PDF](capture/review.pdf) and [connections](capture/README.md) |
| Power | [Startup and readback](capture/power.md), [capacitor review](capture/bypass.md) and [PMIC preflight](capture/pmic_readback.h) |
| Radio | [FCS950R wiring and supply checks](capture/radio.md) and [SDIO measurements](layout/sdio.csv) |
| Display | [Panel connections, power and clock polarity](capture/display.md) |
| Memory | [Module and firmware requirements](DDR3L/README.md), [SRAM reader](DDR3L/README.md#capture-from-a523-sram), [carrier lengths](DDR3L/routes.csv) and [channel estimates](DDR3L/channel/README.md) |
| Board | [Routing and stack](layout/README.md), [battery and keyboard](layout/battery-and-models.md) and [key map](layout/key-matrix.csv) |
| Mechanical | [Assembled STEP](blackpants.step) and [model sources](layout/models.csv), [D3-01 enclosure](../../mech/dual-18650/README.md) |
| Assembly | [Build options and order of work](assembly/README.md), [BOM](assembly/bom.csv) and [sourcing](assembly/sources.csv) |
| References | [A523 documents](../../docs/a523/README.md) |

Use a 4 GB 1Rx8 PC3L-12800S module for initial characterization.
The 8 GB 2Rx8 target would provide 4 GiB before software reservations
if both ranks train. Only four of the eight byte lanes are connected.
The extra chips still consume power. The production target and bench
population options share the same bare board.

The LPDDR4 library, sketches and September migration scripts document
earlier layouts. Running those generators over D3-01 would replace
current work. The integrated project is independent of the older A33 board.
