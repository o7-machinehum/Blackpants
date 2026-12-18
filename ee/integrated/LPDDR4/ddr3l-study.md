# Archive · Can a laptop SO-DIMM reduce the cost of Blackpants?

This study predates D3-01. Use the [current DDR3L design](../DDR3L/README.md)
and [assembly BOM](../assembly/bom.csv) for the integrated board.

**Yes on component price, subject to a new board and a successful boot test.**
The [2 GB LPDDR4 build](sourcing.md) was the price baseline. For a socket
prototype, first test a 4 GB 1Rx8 DDR3L stick, then an 8 GB 2Rx8 stick
using the same density of chips. Both fit the same 204-pin socket.
Only accept specific modules, hardware revisions and SPD profiles that
pass the full test. No module has been qualified on this board.

## Capacity with an unmodified module

The [A523, section 3.3.3 and tables 5-2 and 5-55](../../../docs/a523/A523_Datasheet_V1.4.pdf#page=20)
has **32 data bits and a 4 GB ceiling**. Each rank on these unbuffered
non-ECC laptop modules presents 64 bits at a time. A rank is a group
of chips selected together. Using one 32-bit half of each selected
rank makes half that rank's bytes accessible. A second rank reuses
the same data pins under a separate chip select. The capacity on the
label describes the whole module.

| Example, 1.35 V PC3L-12800S | Ranks × chip width | Accessible with rank 0 alone | Accessible with both ranks |
| --- | --- | ---: | ---: |
| [Kingston KVR16LS11/4, 4 GB](https://www.kingston.com/datasheets/kvr16ls11_4.pdf) | 1Rx8 | 2 GB | — |
| [Micron MT16KTF51264HZ, 4 GB](https://www.mouser.com/datasheet/2/671/mict_s_a0001162580_1-2290703.pdf#page=2) | 2Rx8 | 1 GB | 2 GB |
| [Kingston KVR16LS11/8, 8 GB](https://www.kingston.com/datasheets/kvr16ls11_8.pdf) or [Micron MT16KTF1G64HZ](https://www.mouser.com/datasheet/2/671/mict_s_a0001162580_1-2290703.pdf#page=2) | 2Rx8 | 2 GB | 4 GB |
| [Transcend TS2GSK64W6Q, 16 GB](https://us.transcend-info.com/About/press/10931) or [Micron MT16KTF2G64HZ](https://www.micron-electronic.com/pdf-c4/mt16ktf2g64hz-1g6a1.pdf#page=2) | 2Rx8 | 4 GB | Exceeds SoC limit |

These are **addressable capacities if the selected ranks train**. Boot can
fail altogether. The OS also reserves some memory. The 8 GB Micron
example has four usable 512 MiB chips per rank. Its 16 GB counterpart
uses four 1 GiB chips per connected half, requiring 11 column bits
instead of 10. It adds no usable capacity over a working 8 GB 2Rx8
stick. The 4 GB examples show why firmware must identify the actual
module organization. No cutting or rewiring a stick is assumed.

DDR3L is legacy laptop memory. [Kingston lists the 8 GB example as
discontinued](https://www.kingston.com/unitedkingdom/en/memory/search/discontinuedmodels?partId=KVR16LS11%2F8)
and [DigiKey marks one Micron revision obsolete](https://www.digikey.com/en/products/detail/micron-technology-inc/MT16KTF1G64HZ-1G6E1/4316739).
[Transcend still documents industrial products](https://us.transcend-info.com/embedded/product/module/ddr3/ts1gsk64w6h).
Used sticks are an option for prototypes. A stable production supply
needs separately qualified vendors and revisions.

## Component price screen

USD at small quantity, 15 December 2026. For sticks, add a
[$4.33 TE 2-2013310-2 socket](https://www.digikey.com/en/products/detail/te-connectivity-amp-connectors/2-2013310-2/2300136)
and a [$1.03 TPS51200DRCR termination regulator](https://www.digikey.com/en/products/detail/texas-instruments/TPS51200DRCR/1907875).
The totals omit freight, tax, passives, clock conditioning, power changes,
PCB area, assembly, enclosure rework, returns and engineering. Prices
are listing snapshots. These experimental sticks are outside the
approved distributors for the fitted BOM.

| Memory | Potential usable capacity | USD subtotal | Saving vs fitted 2 GB |
| --- | ---: | ---: | ---: |
| [Fitted SK hynix LPDDR4](https://www.lcsc.com/product-image/C21912322.html) | 2 GB | 62.73 | — |
| [SK hynix 1 GB LPDDR4](https://www.lcsc.com/product-image/C2912103.html) | 1 GB | 25.27 | 37.46 |
| [2 × SK hynix H5TC4G63EFR-RDAR DDR3L](https://www.lcsc.com/product-image/C37953994.html) | 1 GB | 24.85 | 37.88 |
| [4 × the same 4 Gbit ×16 chip](https://www.lcsc.com/product-image/C37953994.html), two ranks | 2 GB | 49.71 | 13.03 |
| [Used 4 GB MT8KTF51264HZ-1G6N1](https://www.ebay.com/p/1887007650) at 7.99 plus socket and VTT | 2 GB | 13.35 | 49.38 |
| [8 GB MT16KTF1G64HZ-1G6](https://ram-index.net/en-us/part/mt16ktf1g64hz-1g6/) at 18.60 plus socket and VTT | 4 GB | 23.96 | 38.77 |
| [8 GB HMT41GS6BFR8A-PB](https://www.impactcomputers.com/memory/hynix-8gb-1600mhz-hmt41gs6bfr8a-pb) at 32.99 plus socket and VTT | 4 GB | 38.35 | 24.38 |
| [2 × H5ANAG6NCJR-XNC DDR4](https://www.lcsc.com/product-image/C2960662.html), [16 Gbit ×16](https://www.onwaytech.com/static/upload/file/20231012/1697075025619697.pdf#page=4) | 4 GB | 123.66 | Costs 60.93 more |

The indexed $18.60 offer showed $10 shipping. A [completed Swiss
sale](https://www.ricardo.ch/de/a/sk-hynix-8gb-2rx8-pc3l-12800s-hmt41gs6bfr8a-pb-no-aa-1303431430/)
at CHF 9 illustrates secondhand pricing. Sold listings cannot supply a
build. New 4 GB DDR3L with four 8 Gbit ×16 parts was expensive.
[DigiKey's IS43TR16512BL-125KBL](https://www.digikey.com/en/products/detail/issi-integrated-silicon-solution-inc/IS43TR16512BL-125KBL/9091972)
showed inconsistent availability and above $78 each. The four-device
option also requires two working ranks.

## What would have to change

![Rear socket placement and data lanes on an 8 GB module](sodimm-site.svg)

- **Layout.** The rear position near the top edge, centred on X 77.80 mm,
  puts the 71.30 mm wide socket across U901, L901, C910–C914 and
  R910–R911. The left latch reaches R715. This estimate uses bounding
  boxes from the PCB STEP, a third-party [5.2 mm socket model](https://www.lcsc.com/product-image/C306045.html)
  and Micron’s 67.75 × 30.15 × 3.80 mm maximum module envelope. At that
  height the estimated 1.21 mm beneath a fully loaded stick clashes
  with L501 and L503. Model the exact 9.2 mm connector before using it.
  Check latch travel, insertion angle, case, CPU cooling, fasteners and
  battery clearance. The diagram omits U301 for the hypothetical swap.
- **Rail changes.** Use the [A523 hardware guide, sections 2.1–2.2 and table 2-1](../../../docs/a523/A523_hwref/设计指南/硬件设计指南/A523硬件设计指南_V1.6-240712.pdf).
  DDR3L requires a 1.35 V startup profile and 120 Ω 1% SoC ZQ to ground.
  Provide tracked references and 0.675 V source/sink VTT. Micron specifies
  ±600 mA for VTT and 3.0–3.6 V for SPD. Ordinary DDR4 needs a separate
  design with 1.2 V and 2.5 V VPP. Neither uses the active LPDDR4 land
  pattern, power plan or route map.
- **Clock and control.** Use the DDR3 column of the [A523 reference
  schematic](../../../docs/a523/A523_hwref/原理图/标案原理图/a523_std_axp717c_axp323_lpddr4_240712.pdf).
  For the [8 GB Micron example, tables 2 and 5 and block diagram](https://www.mouser.com/datasheet/2/671/mict_s_a0001162580_1-2290703.pdf#page=10),
  A15 comes from AH24 to pin 78. Two selects and two ODT outputs exist.
  The DDR3 mode drawing shows one differential clock pair on AH26/AJ26
  and one CKE on AH27. The stick exposes CK0± on 101/103, CK1± on
  102/104 and CKE0/1 on 73/74. Verify fanout, skew, loading, power-down
  and self-refresh behavior with Allwinner before committing to both
  ranks. Sharing an enable constrains independent rank control.
- **Bus and training.** Evaluate DQ0–31 with DQS0–3 and DM0–3.
  DQ32–63 cannot be tied to the lower lanes. The unconnected chips still
  load the shared signals and draw power. Verify permitted states of
  their data strobes and masks, rank mirroring, termination and fly-by
  timing. Run signal integrity analysis for the actual stackup and
  populated module before layout release.
- **Boot.** [A523 U-Boot](https://github.com/u-boot/u-boot/blob/master/arch/arm/mach-sunxi/dram_sun55i_a523.c)
  has DDR3 mode, [rank and geometry detection](https://github.com/u-boot/u-boot/blob/master/arch/arm/mach-sunxi/dram_dw_helpers.c)
  and [fixed timing parameters](https://github.com/u-boot/u-boot/blob/master/arch/arm/mach-sunxi/dram_timings/a523_ddr3.c).
  The latter come from an X96QPro+ profile. They do not establish SO-DIMM
  support. Read and check the module SPD before initializing DRAM,
  limit operation to tested profiles, start at a conservative supported
  clock and verify rank selection and full-address operation, including
  aliasing, refresh, suspend, temperature and repeated cold and warm boots.

### Can a switch or FPGA recover the other half?

Both 32-bit halves respond to the same commands. A passive interconnect
cannot turn them into independently addressed ranks. A [TS3DDR4000
switch](https://www.ti.com/lit/ds/symlink/ts3ddr4000.pdf#page=6) has fast
through propagation, but its path selection takes tens of nanoseconds.
A BL8 burst at 1600 MT/s occupies 5 ns. Selection alone does not preserve
the inactive half during writes or translate the command and strobe timing.

An [iCE40 HX](https://www.latticesemi.com/api/document/download?id=49312#page=18)
lacks the needed SSTL135 interface. The SoC's I²C controller can handle
SPD. Even a device with a [DDR3L controller interface such as ECP5](https://www.latticesemi.com/api/document/download?id=50467#page=33)
would still need to emulate boot memory toward the A523 with fixed
latency. This removes the simplicity and much of the price advantage of
a used module.
