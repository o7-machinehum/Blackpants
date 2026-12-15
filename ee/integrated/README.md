# Blackpants hardware

Open **blackpants.kicad_pro** for the active A523 schematic and PCB. It replaces
the A33 hierarchy and uses AXP717C + AXP323 with 2GB LPDDR4.

- [Schematic review PDF](capture/review.pdf)
- [Battery terminals, keyboard routing and mechanical checks](layout/battery-and-models.md)
- [Fitted board STEP](blackpants.step) and [3D model assignments](layout/models.csv)
- [Capture status and interface mapping](capture/README.md)
- [Six-layer layout status and previews](layout/README.md)
- [RAM sourcing](LPDDR4/sourcing.md)
- [Source documents](../../docs/a523/README.md)

**Engineering review, 15 December 2026. Keep F2 unpopulated and BT2 empty.**
The saved board has zero unrouted connections. Schematic errors, battery safety,
mechanical fit, DDR timing and signal and power integrity remain open.
