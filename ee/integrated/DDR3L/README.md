# DDR3L SO-DIMM on Blackpants D3-02

**Engineering target, pending bring-up.** J301 is the rear-mounted
[TE 2-2013289-1](https://datasheet.lcsc.com/datasheet/pdf/0512ca6c88f14976227c7fd47fc8a6ba.pdf?productCode=C306045),
a 5.2 mm, 204-contact socket. The [assembly model](../blackpants.step)
includes a seated module. The carrier connects four bytes of a normal
64-bit, non-ECC laptop module. It requires no changes to the stick.
There is no second access path to the remaining bytes.

| Build | Required module | Wired capacity before reservations | Initial CK for measurement |
| --- | --- | ---: | ---: |
| `1r-bench` | 4 GB 1Rx8 PC3L-12800S | 2 GiB | 324 MHz |
| `2r`, baseline | Same 4 GB stick, both CK1 inductors fitted | 2 GiB | 324 MHz |
| `2r`, target | 8 GB 2Rx8 PC3L-12800S | 4 GiB | 336 MHz |

See [assembly variants](../assembly/README.md) and the [electrical limits
and simulation results](channel/README.md). Use power-off insertion only.
The label 1600 MT/s identifies the module grade. The initial experiments
run at 648 or 672 MT/s. None of these configurations has passed a
physical training or retention test.

## Select and identify the module

Require an unbuffered 1.35 V x64 SO-DIMM with standard 4 Gbit x8 DRAMs,
eight banks, 16 row bits and 10 column bits. Each rank then covers
2 GiB over a 32-bit bus. Exclude x16, ECC, 8 Gbit chips, single-rank
8 GB, 16 GB and 1.5 V-only sticks. Check the mechanical envelope and
record the full module, PCB revision, die and lot. Parts with the same
marketing number can have different routing and DRAM populations.

Require DDR3-1600 11-11-11 and **CL6 support** in the SPD for these low
clock rates. The [4 GB](https://www.digikey.com/es/products/detail/hagiwara-solutions/FN12N004GL-M414CC0/17634928)
and [8 GB](https://www.digikey.com/en/products/detail/hagiwara-solutions-us/FN12N008GL-M414CC0/17634926)
Hagiwara listings match the capacity and geometry. Their summaries only
list CL7, CL9 and CL11. Obtain the actual SPD before ordering a lot.
They are sourcing leads only. No plug-in module is in the fitted BOM.

Four published SPD images matched the proposed CL6 screen, including
the checksum over the first 117 bytes. The table describes those
particular samples. All four reported normal rank addressing. These
are possible bench parts, with no confirmed new stock at DigiKey,
Mouser or LCSC during this review. Read every replacement stick.

| Example and source of SPD bytes | Nominal | Byte 62 | CRC16 |
| --- | --- | --- | --- |
| [SK hynix HMT451S6BFR8A-PB](https://www.trojaner-board.de/195257-immer-blue-screens.html) | 4 GB 1Rx8 | `61` | `E68A` |
| [Innodisk M3ST-4GMSCLPC-P](https://stackoverflow.com/questions/73396613/unable-to-access-spd-information-on-amd-epyc) | 4 GB 1Rx8 | `41` | `077C` |
| [SK hynix HMT41GS6AFR8A-PB](https://www.bleepingcomputer.com/forums/t/723305/looking-to-upgrade-ram-not-sure-what-would-be-compatible-need-help/) | 8 GB 2Rx8 | `65` | `EB41` |
| [Kingston KHX1600C9S3L/8G](https://osxinfo.net/konu/asus-tp500l-sierra-kurulum-sonrasi-ses-wi-fi-tanitmak.2176/) | 8 GB 2Rx8 | `65` | `21B3` |

Read the EEPROM before bringing up external RAM, either in a separate
reader or from SRAM code. J301.197 and .201 are grounded, so use 7-bit
address `0x50`. Pin 199 and pull-ups R319/R320 use 3.3 V. TWI4 uses
PB13/L28 for SCL on contact 202 and PB14/L29 for SDA on 200. Keep the
pins idle until both sides have power. Preserve a binary dump for each
sample. The following tools operate offline.

```bash
python3 -B spd.py 4gb.bin --expect 1 --clock-mhz 324
python3 -B spd.py 8gb.bin --expect 2 --clock-mhz 336
python3 -B -m unittest -v test_spd test_init_trace test_refresh_trace
```

For copper integration tests set `GERBER_JOB_DIR` to the directory of
fresh X2 plots and run `python3 -B -m unittest -v test_copper`.

The screen checks 128 or 256 bytes, the declared CRC coverage, geometry,
nominal voltage, timing minima, supported CLs and address mirroring.
The optional part string is outside CRC coverage. A matching SPD cannot
identify the internal bit permutations. Capture full data and reject
unrecognized modules before enabling a write path.

### Capture from A523 SRAM

[d3_spd.c](d3_spd.c) and [the interface](d3_spd.h) provide a bench
routine for the first boot stage. Link them into code that already
runs entirely from SRAM, including the stack, record and any reference
bytes. It does not initialize the DRAM controller. Use the
[A523 register manual](../../../docs/a523/A523_User_Manual_V1.4.pdf)
sections 2.5 and 8.13, the PB port table and the
[SPD EEPROM read sequence](https://www.st.com/resource/en/datasheet/m34e02-f.pdf)
to check the actual silicon and memory assembly.

First check the [power sequence](../capture/power.md), both pull-ups,
VCC-IO and SPD supply at J301.199. Keep DDR RESET# asserted and CKE low.
Use one AArch64 core, physical addresses with device attributes for
peripheral registers, an accessible running 24 MHz physical counter,
and undivided 24 MHz HOSC on APB1. Disable concurrent pin, clock and
bus changes. Start with TWI4 reset and gated, PB13/14 disabled and
internal pulls off. Leave the alternate TWI4 pins unselected. No
external reader may be connected. The code temporarily selects
function 2 and runs TWI4 at 80 kHz. It uses an offset-only write and a
repeated START before each 256-byte read. It releases the bus and
restores the port and gate settings. It has no GPIO bus recovery.

```c
struct d3_capture capture;
enum d3_status status = d3_capture_spd(&capture, 1, NULL);
```

Use 1 for the 4 GB baseline and 2 for the 8 GB target. Verify both CK1
inductors visually on the target. Only `D3_CAPTURED` is a successful
initial read. Save all 256 bytes from `capture.bytes`. The two reads
must agree, including the bytes outside CRC coverage. The routine
screens geometry and basic grade with the common 125 ps medium
timebase. Run the complete `spd.py` check above on the saved dump.
For a repeat comparison, pass a separate reviewed 256-byte buffer in
place of `NULL` and require `D3_IDENTICAL`. This deliberately compares
the entire sample, including serial number. It identifies a change of
image but cannot identify a PCB or DRAM revision by itself. Neither
result authorizes programming or training.

Stop on failure. Inspect `pass`, `offset`, `want`, `got` and
`stop_failed`. A timeout includes up to 1 ms of polling per transfer
step. Treat any incomplete buffer as invalid. With the defaults the
two transfers require about 58 ms of bus time plus software overhead.
Allow for this in the boot watchdog and reset sequencing.

The two 4.7 kΩ pull-ups are R319 and R320. The extracted SCL and SDA
planar paths total 53.24 and 51.50 mm including the pull-up branches.
An isolated-line estimate from the [cross sections](../layout/impedance.py)
gives about 7.65 and 7.40 pF for those tracks. Add pads, vias, socket,
devices, module and probe capacitance. With 2% total resistance allowance,
40 pF gives about 162 ns rise time. The 1 µs Standard-mode limit
corresponds to about 246 pF under this assumption. Use the
[TI pull-up calculation](https://www.ti.com/lit/an/slva689/slva689.pdf)
and measure rise time from 30% to 70% of the rail at both ends.

```bash
work=$(mktemp -d)
cc -std=c11 -O2 -Wall -Wextra -Wconversion -Werror -Wpedantic -DD3_TEST \
  d3_spd.c test_spd_bus.c -o "$work/test-spd"
"$work/test-spd"
clang --target=aarch64-none-elf -mcpu=cortex-a55 -mgeneral-regs-only \
  -mstrict-align -ffreestanding -Oz -fstack-usage -c d3_spd.c -o "$work/d3_spd.o"
```

The [host test](test_spd_bus.c) checks the two transfer sequences,
each possible data mismatch, timeouts and unexpected status at all
522 steps, arbitration loss, stuck lines, incompatible pin and clock
settings, both CRC lengths, rank geometry and cleanup. The separate
object build checks compilation for AArch64. Physical TWI and the
actual memories still need testing.

## Wiring and power

| CPU byte | CPU DQ | Module byte | Module DQ | J301 DQS / DQS# | DM |
| ---: | --- | ---: | --- | --- | ---: |
| 0 | 0–7 | 4 | 32–39 | 137 / 135 | 136 |
| 1 | 8–15 | 5 | 40–47 | 154 / 152 | 153 |
| 2 | 16–23 | 3 | 24–31 | 64 / 62 | 63 |
| 3 | 24–31 | 2 | 16–23 | 47 / 45 | 46 |

Use the **DDR3 column** of the [Allwinner reference schematic](<../../../docs/a523/A523_hwref/原理图/标案原理图/a523_std_axp717c_axp323_lpddr4_240712.pdf>).
The package's generic SA names and IBIS labels can describe different
functions in another memory mode. [Carrier routing](routes.csv) lists
balls, physical contacts and spans. [Independent connection checks](../capture/design_checks.py)
cover all 204 socket contacts. CS0#/CS1# and ODT0/ODT1 are separate.
AH27 drives both CKE branches, so use shared power states. Both clock
pairs derive from the same source. AC19 drives RESET# at J301.30.
U25 has 120 Ω to ground. The module carries the DRAM ZQ resistors.

Bytes 0, 1, 6 and 7 have open DQ, DM high, DQS low and DQS# high with
100 Ω bias on DM and both strobe legs. Every x8 chip still sees commands,
refresh and training. The bias scheme is an engineering extrapolation
from the unused-byte guidance for x16 devices. Obtain approval for these
x8 parts. Test write masking, inactive strobe currents during reads and
turnaround. The model assumes one 60 Ω termination on writes, none at
the module on reads and no extra ODT on the other rank. Two terminations
at once change the bias margin.

The [8 GB module data sheet](https://www.mouser.com/datasheet/2/671/mict_s_a0001162580_1-2290703.pdf#page=16)
gives 2.024 A for refresh with the other rank in power-down. Shared CKE
prevents that combination. The [current study](../capture/socket.md)
uses 2.40 A at J301 and checks 18 VDD and 52 VSS contacts. Keep the
other rank quiet throughout each refresh during characterization.
U302 (TPS628304A) supplies VCC_DRAM from VSYS, nominally
1.391 V at the regulator. Check at the A523 and J301 over 1.283–1.450 V
including load steps and distribution losses. U303 (TPS51206) senses
this rail and generates VTT. The [termination circuit](../capture/termination.md)
feeds contacts 203 and 204 through separate resistors. U305 corrects
the average socket voltage. U306 controls startup and discharge.
Check VTT at 203/204 and VREFDQ/VREFCA at 1/126 separately. Do not
treat the reference dividers as current sources.

## Boot and trace comparison

Start with current-limited supplies and empty cell holders. The following
checks refer to the [A523 manual](../../../docs/a523/A523_User_Manual_V1.4.pdf)
and [Micron 4 Gbit Rev. Q](https://mm.digikey.com/Volume0/opasdata/d220001/medias/docus/943/MT41K_DDR3L_4Gb_Rev.Q_Dec2017_DS.pdf#page=135).
Use the actual DRAM's stricter limits where applicable.

1. With power removed, locate the [16 front-side measurement points](probe-map.svg).
   The coordinates are pad centres in board millimetres, X right and
   Y down. Contact assembled parts at accessible terminations. Measure
   the effect of probe loading. The map covers carrier points only.
   Capture VSYS, TP304 (PMIC 1.8 V), TP302 (DRAM), TP301 (combined
   power good), the 3.3 V rails, VTT, the references and TP305 (AP reset).
   Use TP303 for ground. TP904 is the analog DRAM monitor, pulled low
   during a U7 fault. Follow the [probe guidance](../capture/power.md).
   Check for early output drive or backfeed at startup and
   collapse. U304 qualifies AP reset. Measure DDR RESET# separately.
   PH16 and PH17 are low. R213/R214 select about 608 mV on GPADC1,
   parameter slot 2 in the Allwinner hardware guide, figure 2-22.
   Program the D3 profile explicitly. The strap cannot create it.
2. Select the DDR3 PHY pin map and 32-bit controller width. Use the
   measured rank count. For the 24 MHz oscillator the proposed VCOs are
   1296 and 1344 MHz at CK 324 and 336. PLL_N fields are 53 and 55,
   respectively. Divide PLL output by two, then use DRAM_DIV1 field 3.
   Verify lock, effective controller ratio and measured CK. Compare
   recorded CCU words at offsets 0x10 and 0x800 using `spd.py` with
   `--ccu PLL_READBACK DRAM_READBACK`. These tools emit no register writes.
3. Meet the specified supply ramp and rail tracking. After power is
   stable hold RESET# low for at least 200 µs. Drive CKE low at least
   10 ns before releasing RESET# and keep it low for at least 500 µs
   after release. Drive CKE actively throughout that interval. R309
   alone cannot maintain a valid LOW. During the wait, start CK/CK#
   early enough to allow 50 µs of continuous clocks **plus** at least
   five clean periods and 10 ns before CKE rises. The extra 50 µs
   is a provisional [clock settling allowance](channel/README.md).
   It does not replace any of the device timing requirements in
   [Micron 4 Gb Rev. Q, p. 135](https://mm.digikey.com/Volume0/opasdata/d220001/medias/docus/943/MT41K_DDR3L_4Gb_Rev.Q_Dec2017_DS.pdf#page=135).
   Keep ODT inactive. Leave automatic clock stopping disabled during
   characterization. Qualify suspend and resume separately.
4. After CKE rises, wait tXPR, then issue MR2, MR3, MR1 and MR0 in
   order to each rank. Respect tMRD and tMOD. Issue ZQCL with A10
   high and wait for both ZQ initialization and DLL lock. For the
   normal-temperature reference, use BL8, CL6, CWL5, AL0, tWR6,
   RZQ/7 drive, 60 Ω RTT_NOM and dynamic ODT off. MR0 here includes
   the initial DLL reset. Apply mirroring exactly once.

| MRS | Normal J301 BA, A | Mirrored rank 1 BA, A |
| --- | --- | --- |
| MR2 | 2, `0x0000` | 1, `0x0000` |
| MR3 | 3, `0x0000` | 3, `0x0000` |
| MR1 | 1, `0x0006` | 2, `0x0006` |
| MR0 | 0, `0x1520` | 0, `0x14C0` |

When SPD byte 63 bit 0 is set, the module exchanges BA0/1, A3/4, A5/6
and A7/8 for rank 1. Check the physical socket values on that rank.
For a 260 ns tRFC part, example minimum tRFC/tXPR in full DRAM clocks
are 85/88 at 324 MHz and 88/91 at 336 MHz. Allow tMRD ≥ 4 CK,
tMOD ≥ 12 CK, tDLLK ≥ 512 CK and tZQinit ≥ 512 CK. Use the measured
clock tolerance and actual SPD to round all minima up. Round maximum
refresh intervals down from 7.8 µs at normal temperature and 3.9 µs
where doubled refresh is required. Convert to the controller's clock
domain and register granularity separately.

Compare consecutive rising CK samples after RESET# rises through the
quiet period following ZQCL. Include the settling interval before CKE.
At nominal CK the minimum capture is 16,205 preceding periods at
324 MHz or 16,805 at 336 MHz. Extend it for positive frequency error.
Use decimal pin values or `0x` integers, active-low signals as probed,
a monotonically increasing CK count and one packed BA and A field
per edge. Align both ranks by launch cycle.

```text
ck,reset_n,cke0,cke1,cs0_n,cs1_n,ras_n,cas_n,we_n,odt0,odt1,ba,a
```

```bash
python3 -B init_trace.py 8gb.bin capture.csv --expect 2 --clock-mhz 336 --check-settling
```

The comparator checks command order, payloads and timing intervals for
this profile. Without `--check-settling`, a capture containing only the
last five pre-CKE clocks can check the commands. Inspect
`covers_settling_window` in the result. The checker counts samples
at nominal frequency. Oscilloscope measurements are needed to establish
clock continuity, elapsed time since RESET#, ODT setup, levels and edge
timing. A successful comparison does not establish memory training.
The reviewed [U-Boot A523 driver](https://github.com/u-boot/u-boot/blob/master/arch/arm/mach-sunxi/dram_sun55i_a523.c)
uses fixed DDR3 PHY values and writes `0x1f14`, `4`, `0x20` and `0`
for MR0 through MR3 with a common rank mask. Its two-rank ODT map is
`0x0303`. The [timing routine](https://github.com/u-boot/u-boot/blob/master/arch/arm/mach-sunxi/dram_timings/a523_ddr3.c)
derives tREFI from 11350 ns and clears the tRFC field. Obtain the exact
controller semantics and replace the fixed assumptions before using a
boot image. Verify automatically generated commands too.

## Refresh and current sharing

For a separate capture at normal operating CKE, record the same columns
after initialization and training. Start with all banks precharged,
outside pending reads, writes and refresh. Include at least two refreshes
per fitted rank and finish after the last tRFC interval. Capture both
ranks on the same timebase. Record current and voltage synchronously as
described in the [J301 load study](../capture/socket.md).

```bash
python3 -B refresh_trace.py 8gb.bin run.csv --expect 2 --clock-mhz 336 --rate 1 --ppm 100
python3 -B refresh_trace.py 8gb.bin hot.csv --expect 2 --clock-mhz 336 --rate 2 --ppm 100
```

Select 1× or 2× according to the device and measured case temperature.
Replace the example ±100 ppm frequency bound with the actual one. Count
minimum waits at the fast clock and maximum intervals at the slow clock.
For the four sample SPDs above, tRFC is 260 ns. At ±100 ppm the targets
are as follows.

| CK | Minimum tRFC | Maximum interval per rank at 1× | At 2× |
| ---: | ---: | ---: | ---: |
| 324 MHz | 85 CK | 2526 CK | 1263 CK |
| 336 MHz | 88 CK | 2620 CK | 1310 CK |

[refresh_trace.py](refresh_trace.py) compares a **quiet refresh trial**
for the 2.40 A load allocation. Keep both ranks precharged during
each refresh. Issue REF to only one rank at a time and wait until
that refresh ends before accessing either rank. Use no posted refresh
and leave eight CK from the last high ODT sample before REF during
this test. The [Micron command description](https://www.micro-processor.com/parts-file/a2-mt41k512m8da-107-p.pdf#page=123)
allows more scheduling flexibility. A mismatch with the trial identifies
traffic to investigate on the bench. It need not be a protocol error.

The checker uses BL8, AL0 and the specified CL, CWL and write recovery.
It follows the eight banks of each rank in socket coordinates. A10
retains its precharge function under rank mirroring. It checks ordinary
ACT, PRE, read, write and auto-precharge around REF, the per-rank
intervals, and the limit of 16 refreshes in two intervals. Use separate
captures for self-refresh, power-down, calibration or mode changes.
It cannot infer the initial bank state, prove continuous temperature
coverage, check every bus turnaround or verify actual power use.

## Leveling and address tests

Train every lane and rank. Verify which bit supplies write-leveling and
MPR feedback. On these examples the chip's prime DQ0 appears at different
CPU pins, even across ranks of a single module.

| Example module PCB | Rank | A523 DQ indices in lane order 0, 1, 2, 3 |
| --- | ---: | --- |
| [Micron 1092](https://datasheet.lcsc.com/datasheet/pdf/7901a710bc86147e9ad3f658307ab3f3.pdf?productCode=C22411039), table 8 | 0 | 2, 13, 21, 30 |
| [Micron 0900](https://www.mouser.com/datasheet/2/671/mict_s_a0001162580_1-2290703.pdf), table 7 | 0 | 2, 13, 21, 26 |
| Micron 0900, table 8 | 1 | 5, 10, 18, 29 |

Check the vendor map for the actual assembly. Use a supported per-rank
feedback selector, validated byte-wide detection or calibrated software
training. A hardwired test on CPU DQ0 of each byte can fail. Record
write leveling, gate, read and write limits per byte and rank. The
[delay study](channel/level.py) estimates differences of more than
1 ns between some target delays. Its ideal launch times are unsuitable
as PHY register settings.

Check all 32 data bits, masked byte writes, burst boundaries, every
row, column, bank and rank select, multi-rank turnaround, retention and
warm and cold restarts. Verify no alias at the proposed 2 GiB boundary
and at physical address `0x100000000`. The A523 DRAM address window
starts at `0x40000000` and reaches `0x13FFFFFFF` with both ranks.
Use 64-bit physical addresses and keep firmware, secure, DMA and frame
buffer reservations out of destructive tests. Confirm actual accessible
RAM in the OS and check each DMA master's address limits. Require
repeatable results over voltage, traffic and temperature before release.
