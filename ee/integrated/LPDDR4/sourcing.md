# Archive · U301 purchasing and substitution review

This study predates D3-01. Use the [current DDR3L design](../DDR3L/README.md)
and [assembly BOM](../assembly/bom.csv) for the integrated board.

**This price study selected SK hynix H9HCNNNBKUMLXR-NEE, 2 GB, for the earlier LPDDR4 board.** The
least expensive 2 GB alternative I found saves $2.47 per unit, and the
distributor listed one piece. I found no cheaper 4 GB part in stock with
a verified electrical match. The first choice for a **4 GB evaluation**
is **Micron MT53E1G32D2FW-046 IT:C** if supply and pricing improve.

## One-board comparison

Distributor results checked 15 December 2026. USD per unit at quantity
one, before tax and freight. Listing counts and prices can change. A zero
or unverified count is excluded from purchase planning. No parts reserved.

| Order code | Capacity | Distributor | Listed quantity | USD | Screening result |
| --- | --- | --- | ---: | ---: | --- |
| SK hynix H9HCNNNBKUMLXR-NEE | 2 GB | [LCSC C21912322](https://www.lcsc.com/product-image/C21912322.html) | 1,382 | 62.73 | Selected. Single rank, 200/200 assignments match. Allwinner names the family. |
| Rayson RS512M32LX4D2BNR-53BT | 2 GB | [LCSC C22394080](https://www.lcsc.com/product-image/C22394080.html) | 1 | 60.27 | 200/200 assignments match. Supports 1.1 V I/O. Different suffix from Allwinner’s Rayson entry. |
| SK hynix H9HCNNN8KUMLHR-NME | 1 GB | [LCSC C2912103](https://www.lcsc.com/product-image/C2912103.html) | 102 | 25.27 | 200/200 assignments match. Lower capacity and speed bin. Assess the OS memory requirement and boot profile first. |
| Micron MT53E1G32D2FW-046 IT:C | 4 GB | [DigiKey](https://www.digikey.com/en/products/detail/micron-technology-inc/MT53E1G32D2FW-046-IT-C/22041121) | 0 | — | 200/200 assignments match. Single rank. Check land geometry, height and boot code. |
| FORESEE FLXC2004G-30 | 4 GB | [LCSC C18199807](https://www.lcsc.com/product-image/C18199807.html), [DigiKey](https://www.digikey.com/en/products/detail/lexar-enterprise/FLXC2004G-30/23567825) | 0 | — | Listed by Allwinner. Exact ball map and rank need a manufacturer drawing. |
| Rayson RS1G32LV4D2BDS-53BT | 4 GB | [LCSC C52145900](https://www.lcsc.com/product-image/C52145900.html) | 0 | — | Listed by Allwinner. Obtain and verify the exact revision before substitution. |
| Nanya NT6AN1024F32AV-J2 | 4 GB | [Manufacturer](https://myntc.nanya.com/CDRM/CDRM_00ProductQueryDetail.aspx?PartNo=NT6AN1024F32AV-J2) | Unverified | — | Listed by Allwinner. No confirmed distributor stock. |
| SK hynix H9HCNNNCPMMLXR-NEE | 4 GB | [LCSC C19192462](https://www.lcsc.com/product-image/C19192462.html) | 26 | 87.33 | Reject. Two chip selects per channel, 0.6 V I/O. |
| Micron MT53E1G32D2FW-046 AUT:B | 4 GB | [LCSC C5128897](https://www.lcsc.com/product-image/C5128897.html) | 1 | 315.23 | Reject. The Z42M drawing shows a second rank and second ZQ connection. |

The 2 GB Nanya NT6AN512T32AV-J2 from the original design remains in the
library. Stock was unconfirmed at DigiKey, Mouser and LCSC. Its
[ball comparison](hynix-pin-comparison.csv) covers the original and selected devices.

## What the routing supports

U301 has two independent x16 channels, one chip select per channel and one
ZQ resistor. DDR_CS0/H4 and DDR_CS1/R4 select **different channels**.
DDR_CKE0/J4 and DDR_CKE1/P4 are the associated enables. H3, J5, R3 and
P5 are unconnected. VDD1 uses 1.8 V, and both VDD2 and VDDQ use the
1.1 V DRAM rail. LPDDR4X-only parts that require 0.6 V I/O cannot be fitted.

The [A523 support list](<../../../docs/a523/Allwinnertech A523 DRAM Support List V1.3.xls>)
includes H9HCNNNBKUMLXR-NEX at 1200 MHz. The last character distinguishes
temperature grades. It also lists the separate Rayson RS512M32LM4D2BDS-53BT
and Micron SM-series parts. A family or vendor match alone does not establish
compatibility. The [Hynix package drawing](../../../docs/a523/H9HCNNNBKUMLXR-NEE_LPDDR4_V1.0.pdf#page=7)
shows a 10 × 15 mm body, 0.80 × 0.65 mm pitch and 1 mm maximum height.
The Micron FW package is 10 × 14.5 mm, up to 1.10 mm high. Verify its land,
paste and mask requirements against the 0.30 mm PCB lands with the assembler.

## Reproduce the check

Use `python3 verify_hynix.py` from this directory. Pass the XML from
`kicad-cli sch export netlist --format kicadxml` as the first argument to
check the selected part, all 200 symbol pins, reserved positions, power,
chip selects and enables. The three additional PDF options use these drawings.

- `--micron` reads figure 9, page 31 of [Micron Z42N Rev C](https://datasheet.lcsc.com/datasheet/pdf/8ab6cfcd76e49ce2eb4f8f7841fce945.pdf?productCode=C20450999#page=31). Pages 1–3 define the 1G32D2FW IT:C option, its 1.1 V mode and die organization. Keep the entire order suffix.
- `--rayson` reads page 6 of [Rayson 16 Gb Rev 1.0](https://datasheet.lcsc.com/datasheet/pdf/80986e638991fbddaa5e03065aaf803b.pdf?productCode=C22394080#page=6). Pages 4, 5 and 9 show supplies, rank and body.
- `--one-gb` reads page 6 of [SK hynix 8 Gb Rev 1.1](https://datasheet.lcsc.com/datasheet/pdf/8c6bc79fc4ddd7e4f398b954dcc5c828.pdf?productCode=C2912103#page=6).

The two rejected four-gigabyte alternatives are documented in the
[Hynix 32 Gb specification, pages 3–6](https://uttc.com.tw/wp-content/uploads/2025/12/Consumer_H9HCNNNCPMMLXR1.0-LPDDR4X-32Gb_1ynm.pdf#page=3)
and [Micron Z42M automotive Rev E, table 2 and figures 3 and 5](https://datasheet.lcsc.com/datasheet/pdf/3394c9722b71e8f17b136fc274286f20.pdf?productCode=C20169605#page=2).

**Qualification remains open even for the fitted MPN.** Keep the routed
[swizzle](swizzling.md). Verify density, row and column mapping, drive,
termination, timings and training in the A523 boot parameter set. Confirm
the fitted capacity and full-address operation, including address aliasing,
on hardware at cold and warm reset and across the intended voltage and
temperature range. Record the bootloader and memory test results before
releasing any substitute.

See the [DDR3L SO-DIMM study](ddr3l-study.md) for module capacities,
projected cost, placement conflicts and boot requirements for a new layout.
