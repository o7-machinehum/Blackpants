# D3-02 schematic review

Open [the project](../blackpants.kicad_pro) or the [28-sheet PDF](review.pdf).
The main board has an A523, two PMICs, a rear DDR3L SO-DIMM, two removable
cell bays and a KeebDeck. [Board drawings](../layout/README.md),
[parts](../assembly/README.md) and [reference documents](../../../docs/a523/README.md)
supplement the schematic. The engineering build is on hold. Keep the bays
empty. Use current-limited emulators for electrical qualification.

## Signals to follow

| PDF sheets | Connections |
| --- | --- |
| [1](review.pdf#page=1), [4–7](review.pdf#page=4), [28](review.pdf#page=28) | U501 AXP717C manages the system input. U502 AXP323 supplies the big cores. The two fused, switched branches join at VBAT. U913 and U914 have separate temperature inputs and charge paths. Review the [USB-C interlock](cc-interlock.md) and [per-bay sensing](charge-sense.md). |
| [3](review.pdf#page=3), [8–11](review.pdf#page=8), [17](review.pdf#page=17) | A523 straps, bypass, oscillators and power. Verify both PMIC factory settings, voltage at the load and the wired reset conditions using the [power procedure](power.md) and [capacitor and inductor review](bypass.md). |
| [12–15](review.pdf#page=12) | J301 has four wired data bytes, independent rank selects and ODT controls, two clock branches and two CKE branches. U302 supplies [J301 and the memory rail](socket.md). U303, U305 and U306 control the [termination supply](termination.md). PB13/PB14 carry SPD on TWI4 at 0x50. Read the [module and firmware requirements](../DDR3L/README.md). |
| [18](review.pdf#page=18), [23](review.pdf#page=23) | SDC0 uses PF0–PF5. U201.B12 drives R203, 33 Ω, then J105.5. PF6 detects the card. J105.4 is on VCC_3V3. |
| [16](review.pdf#page=16), [22](review.pdf#page=22) | W395HDC001-A at J801. DSI0 has D0+/− on 17/18, CK+/− on 11/12 and D1+/− on 14/15. U802 drives reset on pin 20, PB8 controls the backlight. CLDO2 and CLDO4 feed pins 22 and 23. See the [display checks](display.md) and [flex and panel](../../../mech/dual-18650/D3-02/README.md). |
| [19](review.pdf#page=19), [1](review.pdf#page=1) | J101 is the USB0 and 5 V input. C121, U101, D124 and U501.49 share VBUS. R123/R124 and C122 feed U102, then R125 feeds PB11. The two REXT returns use R209 and R210. |
| [2](review.pdf#page=2), [21](review.pdf#page=21), [25](review.pdf#page=25) | USB1 feeds U3. Downstream ports 1 and 3 go to J4 and J5 via U6 and U5. Port 2 connects to the STM32. Check the port numbering against the hub pins. U901 generates +5V and U7 generates +3V3 from VSYS. |
| [20](review.pdf#page=20), [24](review.pdf#page=24) | SDC1 uses PG0–PG5. R208 sits between U201.R1 and U701.17. PG6–PG9 carry UART1. PH0–PH4 control Wi-Fi and Bluetooth. See the [FCS950R notes](radio.md) for flow control, supply measurements and the unused sleep clock. |
| [25–27](review.pdf#page=25) | U1 scans the [keyboard matrix](../layout/key-matrix.csv). R33 holds BOOT0 low. Use J3 for SWD and reset during recovery. Power cycling starts the installed firmware. |

The similar rail names matter. VCC_3V3 runs the SD card and reset sensing.
VCC_LCD feeds the panel at 3.3 V and VDDI_LCD supplies logic at 1.8 V.
+3V3 runs the hub, keyboard MCU and radio I/O. VCC_WIFI is the filtered
module supply. Check sequencing before enabling I/O. U201.AG11, J27 and J28
and U701.24 are intentionally unused. The former console and expansion
headers are absent.

## Probe map

| Pad | Purpose |
| --- | --- |
| TP201, TP202, TP204 | UART0 TX (PB9), RX (PB10), GND. Directions are from the processor. Verify the I/O voltage before connecting an adapter. |
| TP203, TP205 | FEL_N, GND |
| TP301, TP302, TP303 | Combined DRAM power-good, actual VCC_DRAM, GND |
| TP304, TP305 | VCC_PM_1V8, AP_RESET_N |
| TP901, TP902, TP903 | +5V, GND, +3V3 |
| TP904 | 3V3_PG sense node. See the [reset margins](power.md#reset-margins) before loading it. |

## Repeat the checks

[verify_exports.py](verify_exports.py) compares the schematic XML netlist,
IPC-2581 and X2 pin attributes. [design_checks.py](design_checks.py) tests
specific pin connections, values and population options. The saved
project has 662 nets, 2,414 logical pins and 2,396 matching on-board pin
assignments. Nine extra two-pin keys exist only in the schematic. Duplicate
physical lands and mechanical holes also account for differences in counts.

The [KiCad ERC report](erc.json) records six pin-type warnings on the
unused USB port strap at U3 and the VSYS and ground selections at U306.
Review these connections alongside the [layout checks](../layout/README.md#r11-verification).

From `ee/integrated`, keep the private `work` directory from the
[assembly export steps](../assembly/README.md#prepare-a-matching-set).

```bash
kicad-cli sch export netlist --format kicadxml -o "$work/schematic.xml" blackpants.kicad_sch
export SCHEMATIC_XML="$work/schematic.xml" IPC_2581="$work/board.xml" GERBER_JOB_DIR="$work/plots"
python3 -B capture/verify_exports.py "$SCHEMATIC_XML" "$IPC_2581" "$GERBER_JOB_DIR"
(cd capture && python3 -B -m unittest discover)
```

To recalculate contact matrices, processor supply resistance and static
voltage estimates, keep the same exports. These scripts use NumPy, SciPy
and Shapely 2. Allow several GB of RAM and run them one at a time.

```bash
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
mkdir -p "$work/dc"
python3 -B capture/input_drop.py "$GERBER_JOB_DIR"
python3 -B capture/cell_extract.py "$GERBER_JOB_DIR" "$SCHEMATIC_XML" --pitch 0.061 --ground 0.28 > "$work/dc/cells.json"
python3 -B capture/ldo_drop.py "$GERBER_JOB_DIR" "$SCHEMATIC_XML" "$work/dc"
python3 -B capture/core_extract.py "$GERBER_JOB_DIR" "$SCHEMATIC_XML" "$work/dc/core_paths.csv"
python3 -B capture/carrier_drop.py "$GERBER_JOB_DIR" "$SCHEMATIC_XML" "$work/dc"
(cd capture && DC_RESULTS="$work/dc" python3 -B -m unittest test_distribution)
```

The final command checks the cell, core, socket, memory and peripheral
results against the saved values. The LDO test uses the original plots
and schematic XML. Check the
load cases, assumptions and measured stack before adopting new results.
The individual maximum current tests are independent. Adding the peaks
would imply a different operating point.

Use the [layout checks](../layout/README.md) for the copper itself.
Check the [memory paths](../DDR3L/routes.csv) and [receiver margins](../DDR3L/channel/README.md)
before bringing up either rank. None of these checks establishes a working
boot sequence or cell safety.

The September generators `soc.py`, `power.py`, `memory.py`, `peripherals.py`,
`review.py` and their old `validate.py` describe the former LPDDR4 system.
Do not run them over the current sheets.
