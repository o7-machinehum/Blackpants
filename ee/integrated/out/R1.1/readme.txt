Blackpants R1.1   |   D3-02 integrated board   |   2R engineering quote

Upload fab/gerbers.zip for the PCB and fab/bom.csv with fab/pos.csv for
double-sided assembly. The larger blackpants_R1.1.zip bundles the whole fab folder.
Review part matches, rotations, pin 1 and origin offsets in the quote.

U201 is customer supplied. Confirm consignment of Allwinner A523H00X0000
with JLCPCB before ordering. Keep its bottom-side placement.
Fit DS801 (W395HDC001-A) and the other parts listed in fab/asm/secondary.csv
after reflow.
The keyboard, RAM module and cells are separate. Check current stock.

Use this set together. The revised U1 is LQFP-48. U922 now drives both
inputs of U923 separately. C33 and C34 have a positive polarity bar.
U910-U912 use TPS259474LRPWR with a circuit breaker after startup.
Test turn-on, load steps, overload latch and recovery, charger interlock
and bay transfer with current-limited emulators before installing cells.
Keep the cells out during assembly and bring-up.

Fit both 6.2 nH clock inductors L306/L307 and both 7.5 nH CK1 links
L304/L305 on this 2R build. C342 is 18 pF C0G. C344 is 10 nF C0G.
Qualify the DDR3L clock at the receivers, socket currents and VTT
transients before clearing this revision for production.

90 x 153 mm, 8-layer FR-4, 1.60 mm nominal, ENIG, controlled impedance.
Confirm the stack, 0.0762 mm escape rules, 0.35/0.15 mm through vias,
0.40 mm slots and A523 mask registration before manufacture.
Finished copper L1/L8 40.64 um, L2/L3/L6/L7 15.24 um, L4/L5 30.48 um.
Engineering review remains open. Do not order production boards from a quote.
