#!/usr/bin/env python3
"""Read-only incoming module screen for the Blackpants A523 carrier.

Use a binary DDR3 SPD image captured with a dedicated reader, or obtained
by boot code before using DRAM. This tool never accesses hardware. Matching
the profile cannot establish signal integrity or qualify a module for use.
"""

import argparse
import binascii
import hashlib
import json
import math
import sys
from fractions import Fraction
from pathlib import Path


class Incompatible(ValueError):
    """A property outside the board's proposed module profiles."""


def require(condition, message):
    if not condition:
        raise Incompatible(message)


def check_header(raw):
    require(len(raw) in (128, 256), "Expected 128 or 256 raw SPD bytes")
    require(raw[2] == 0x0B, "Expected DDR3 SDRAM")
    coverage = 117 if raw[0] & 0x80 else 126
    stored = int.from_bytes(raw[126:128], "little")
    computed = binascii.crc_hqx(raw[:coverage], 0)
    require(stored == computed, f"Invalid SPD CRC, expected {stored:04X}, computed {computed:04X}")
    require(raw[0] & 0x7F in (0x11, 0x12, 0x13), "Unknown DDR3 SPD length encoding")
    require(raw[1] >> 4 == 1, "Unsupported SPD encoding revision")
    return {"crc16": f"{computed:04X}", "crc_bytes": coverage,
            "sha256": hashlib.sha256(raw).hexdigest(), "dump_bytes": len(raw)}


def geometry(raw, expect):
    # JESD21-C, DDR3 SPD Annex K, base configuration and UDIMM supplement.
    require(raw[3] == 0x03, "Expected an unbuffered 64-bit SO-DIMM")
    require(raw[6] & 2 and not raw[6] & 0xF8, "Module must support 1.35 V operation")
    require(raw[8] == 0x03, "Expected x64 without a bus extension or ECC")
    require(not raw[33] & 0x80, "Non-standard devices require a new qualification")
    require(raw[7] & 7 == 1, "This profile requires x8 SDRAM devices")
    require(raw[7] in (0x01, 0x09), "Only one or two standard ranks are in scope")
    ranks = 1 + ((raw[7] >> 3) & 7)
    require(not expect or expect == ranks, f"Expected {expect} rank(s), read {ranks}")
    require(raw[4] == 0x04, "Expected 4 Gbit devices with eight banks")
    require(raw[5] == 0x21, "Expected 16 row and 10 column address bits")
    require(raw[63] in (0, 1), "Unsupported rank addressing")
    require(ranks == 2 or raw[63] == 0, "Unexpected mirroring on a single-rank stick")
    # Byte 60 gives a size band. The actual outline and thickness still need gauging.
    require((raw[60] & 31) <= 15, "Height code exceeds the 30 mm nominal assembly")
    require((raw[61] & 15) <= 1 and raw[61] >> 4 <= 1,
            "Oversize components on the module")
    full_rank_mib = (1 << (16 + 10)) * 8 * 64 // (8 * 2**20)
    return {
        "profile": f"{4 * ranks} GB {ranks}Rx8 PC3L-12800S",
        "ranks": ranks, "device_bits": 8, "banks": 8, "row_bits": 16,
        "column_bits": 10, "rank1_mirrored": bool(raw[63]),
        "module_mib": full_rank_mib * ranks, "carrier_mib_per_rank": full_rank_mib // 2,
        "target_mib": full_rank_mib * ranks // 2, "module_bus_bits": 64, "wired_bits": 32,
        "reference_card_code": f"0x{raw[62]:02X}",
    }


# Micron 4 Gb DDR3L, Rev Q, Table 55, -125. This deliberately narrows the
# choices in SPD to CL and CWL combinations defined for this speed grade.
# Each tuple gives MT/s, shortest tCK in ps, CWL and valid CL at that tCK.
BINS = ((800, 2500, 5, (6,)), (1066, 1875, 6, (7, 8)),
        (1333, 1500, 7, (9, 10)), (1600, 1250, 8, (11,)))


def timings(raw):
    require(raw[10] and raw[11], "Invalid medium timebase")
    mtb = Fraction(1000 * raw[10], raw[11])  # ps
    fine = raw[1] >= 0x11
    if fine:
        require((raw[9] >> 4) and (raw[9] & 15), "Invalid fine timebase")
        ftb = Fraction(raw[9] >> 4, raw[9] & 15)
    else:
        require(not any(raw[34:39]), "Fine offsets on a pre-1.1 SPD")
        ftb = 0

    def delay(ticks, fine_byte=None):
        offset = 0
        if fine_byte is not None:
            offset = int.from_bytes(raw[fine_byte:fine_byte + 1], "little", signed=True)
        return ticks * mtb + offset * ftb

    t = {
        "tCK": delay(raw[12], 34), "tAA": delay(raw[16], 35), "tWR": delay(raw[17]),
        "tRCD": delay(raw[18], 36), "tRRD": delay(raw[19]), "tRP": delay(raw[20], 37),
        "tRAS": delay((raw[21] & 15) * 256 + raw[22]),
        "tRC": delay((raw[21] >> 4) * 256 + raw[23], 38),
        "tRFC": delay(raw[24] + 256 * raw[25]), "tWTR": delay(raw[26]),
        "tRTP": delay(raw[27]), "tFAW": delay((raw[28] & 15) * 256 + raw[29]),
    }
    require(all(time > 0 for time in t.values()), "Zero or negative timing minimum")
    require(t["tCK"] == 1250, "Expected the PC3L-12800S speed bin (tCKmin = 1250 ps)")
    require(t["tRC"] >= t["tRAS"] and t["tRFC"] >= 260_000,
            "Review the cycle or refresh recovery timing of this 4 Gbit device")
    bitmap = raw[14] | (raw[15] << 8)
    require(not bitmap & 0x8000, "Unexpected reserved bit in CAS mask")
    cas = [i + 4 for i in range(15) if bitmap & (1 << i)]
    require(11 in cas and max(t[key] for key in ("tAA", "tRCD", "tRP")) <= 11 * 1250,
            "Expected the CL11, 11-11-11 grade at 1600 MT/s")

    # These are standard DDR3 data-rate bins. Do not use SPD-derived
    # cycle counts as A523 half-rate register encodings.
    bins = {}
    for rate, period, cwl, valid in BINS:
        choices = [cl for cl in valid if cl in cas and t["tAA"] <= period * cl <= 20_000]
        if choices:
            bins[str(rate)] = {"tCK_ps": period, "cas": choices, "cwl": cwl,
                               "tRFC_min_nCK": math.ceil(t["tRFC"] / period)}
    return {"minimum_ps": {k: math.ceil(v) for k, v in t.items()},
            "cas_supported": cas, "timing_candidates_MT_s": bins,
            "extended_temperature": bool(raw[31] & 1),
            "extended_temperature_1x_refresh": raw[31] & 3 == 3,
            "temperature_sensor": bool(raw[32] & 0x80)}


def a523_pll(mhz):
    """Frequency fields using the A523 U-Boot clock tree and a 24 MHz crystal.

    Compare these numbers to CCU readback, never write them as a register.
    User Manual v1.4, Table 2-10, 2.5.6.1, 2.5.6.74. Keep the undivided
    oscillator in its stable band. Bit 0 is the output divider. Keep bit 1
    clear. The mainline sun55i driver uses four for DRAM_CLK's divisor.
    """
    require(isinstance(mhz, int) and 312 <= mhz <= 792 and mhz % 12 == 0,
            "Expected an A523 clock in 12 MHz steps from 312 to 792 MHz")
    out = 2 * mhz
    div = 2 if out < 1180 else 1
    vco = out * div
    n, rem = divmod(vco, 24)
    require(not rem and 1180 <= vco <= 2520 and out < 2500 and 12 <= n <= 255,
            "DDR PLL frequency outside the proposed range")
    return {"oscillator_MHz": 24, "oscillator_times_N_MHz": vco,
            "PLL_N_field": n - 1, "PLL_OUTPUT_DIV2_bit": div - 1,
            "PLL_DDR_output_MHz": out, "DRAM_DIV1_field": 3,
            "DRAM_CLK_MHz": out // 4, "expected_CK_MHz": mhz}


def check_ccu(mhz, pll, dram):
    """Screen two 32-bit values recorded after lock and DRAM clock update."""
    expected = a523_pll(mhz)
    require(all(isinstance(v, int) and 0 <= v < 2**32 for v in (pll, dram)),
            "CCU readbacks must be unsigned 32-bit words")
    require(pll & 0xF8000000 == 0xF8000000, "Check PLL enable, LDO, lock and gate")
    require(not pll & ((1 << 24) | 2), "Check spread spectrum and input divider")
    require((pll >> 8) & 255 == expected["PLL_N_field"], "Unexpected PLL multiplier")
    require(pll & 1 == expected["PLL_OUTPUT_DIV2_bit"], "Unexpected PLL output divider")
    require(dram & 0x8F000000 == 0x80000000, "Check DRAM gate, update and clock source")
    require(dram & 31 == expected["DRAM_DIV1_field"], "Unexpected DRAM divider")
    return {"PLL_DDR_CTRL_REG": f"0x{pll:08X}", "DRAM_CLK_REG": f"0x{dram:08X}",
            "status": "fields agree, measure CK at the module"}


def device_waits(t, period, rate, wr):
    """Command intervals in full CKs, with conservative speed-bin floors.

    Micron 4 Gb DDR3L Rev Q, tables 55 and 58, x8 devices, 1 KiB pages.
    The module can raise any minimum. Use integer rounding in the safe
    direction. Add oscillator tolerance and controller margin separately.
    """
    def ck(ps):
        return math.ceil(ps / period)

    rrd_ps, faw_ps = {800: (10000, 40000), 1066: (7500, 37500),
                      1333: (6000, 30000), 1600: (6000, 30000)}[rate]
    row = ck(max(35000, t["tRAS"]))
    precharge = ck(max(13750, t["tRP"]))
    return {
        "tRCD": ck(max(13750, t["tRCD"])), "tRP": precharge, "tRAS": row,
        "tRC": max(row + precharge, ck(max(48750, t["tRC"]))),
        "tRRD": max(4, ck(max(rrd_ps, t["tRRD"]))),
        "tFAW": ck(max(faw_ps, t["tFAW"])), "tCCD": 4,
        "tWR": wr, "tWTR": max(4, ck(max(7500, t["tWTR"]))),
        "tRTP": max(4, ck(max(7500, t["tRTP"]))),
        "tXPR": max(5, ck(t["tRFC"] + 10000)), "tMRD": 4,
        "tMOD": max(12, ck(15000)), "tZQinit": 512, "tDLLK": 512,
        "tCKSRX": max(5, ck(10000)),
    }


def clock_limits(record, mhz):
    """Screen one PLL setting. Values here are in DRAM clocks at the module.

    The host PHY and DFI timing must be derived separately. Leave margin
    for clock tolerance and jitter. All limits assume DLL-enabled DDR3.
    """
    a523_pll(mhz)
    period = Fraction(1_000_000, mhz)
    # JESD21-C Annex K uses the next shorter standard period for CL and WR.
    rate, standard, cwl, _ = next(row for row in BINS if row[1] <= period)
    profile = record["timing_candidates_MT_s"].get(str(rate), {})
    choices = [cl for cl in profile.get("cas", []) if cl * period <= 20_000]
    require(choices, f"No valid CL/CWL combination at {mhz} MHz")
    t = record["minimum_ps"]
    wr = next((k for k in (5, 6, 7, 8, 10, 12, 14, 16) if k * standard >= max(15_000, t["tWR"])), None)
    require(wr is not None, "No valid MR0 write recovery")
    return {
        "clock_MHz": mhz, "data_MT_s": 2 * mhz, "reference_bin_MT_s": rate,
        "cas": choices, "cwl": cwl, "MR0_write_recovery_nCK": wr,
        "tRFC_min_nCK": math.ceil(t["tRFC"] / period),
        "reference_waits_nCK": device_waits(t, period, rate, wr),
        "tREFI_max_nCK_1x": math.floor(7_800_000 / period),
        "tREFI_max_nCK_2x": math.floor(3_900_000 / period),
    }


def mrs_at_socket(bank, address, mirrored):
    """Return BA[2:0], A[15:0] at J301 for an intended DRAM MRS command.

    Only apply the transform once. A controller that handles mirroring
    itself receives the original words. Do not remap ordinary data.
    """
    if not 0 <= bank < 8 or not 0 <= address <= 0xFFFF:
        raise ValueError("Bank or address out of range")

    def swap(word, bit):
        if (word >> bit ^ word >> (bit + 1)) & 1:
            word ^= 3 << bit
        return word

    if mirrored:
        bank = swap(bank, 0)
        for bit in (3, 5, 7):
            address = swap(address, bit)
    return bank, address


def mode_registers(limits, cas):
    """Logical DDR3 MRS for comparing socket waveforms during initial bring-up.

    Normal temperature. BL8, sequential, DLL on, fast precharge power-down
    exit, AL=0, TDQS off, one 60 ohm RTT_NOM per signal, RZQ/7 output,
    dynamic ODT off, write leveling off. This emits no bus or register I/O.
    """
    require(cas in limits["cas"] and 5 <= cas <= 11, "Unsupported CAS latency")
    cwl = limits["cwl"]
    require(5 <= cwl <= 8, "Unsupported CAS write latency")
    # Micron 4 Gb DDR3L Rev Q, Figures 54, 56, 58. A2 is zero for CL5..11.
    wr_code = {16: 0, 5: 1, 6: 2, 7: 3, 8: 4, 10: 5, 12: 6, 14: 7}
    wr = limits["MR0_write_recovery_nCK"]
    require(wr in wr_code, "Invalid tWR")
    mr0 = (1 << 12) | (wr_code[wr] << 9) | (1 << 8) | ((cas - 4) << 4)
    mr1 = (1 << 2) | (1 << 1)
    mr2 = (cwl - 5) << 3
    return (mr0, mr1, mr2, 0)


def mrs_reference(record):
    """Expected MRS payloads at J301 during initialization, by rank.

    Keep RESET, CKE, CS, ODT, ZQCL, tXPR, tMRD, tMOD, tDLLK, tZQinit and
    any controller-generated commands under separate review. MR0 here
    resets the DLL. Never replay that command for a normal mode update.
    """
    limits = record["device_clock_limits"]
    # Choose the largest supported CL in the specified bin for this comparison.
    cas = max(limits["cas"])
    mode = mode_registers(limits, cas)
    result = []
    for rank in range(record["ranks"]):
        mirror = bool(rank and record["rank1_mirrored"])
        commands = []
        for index in (2, 3, 1, 0):
            bank, word = mrs_at_socket(index, mode[index], mirror)
            commands.append({"MR": index, "chip_word": f"0x{mode[index]:04X}",
                             "J301_BA": bank, "J301_A": f"0x{word:04X}"})
        result.append({"selected_rank": rank, "mirrored": mirror, "commands": commands})
    return {"cas": cas, "cwl": limits["cwl"], "nominal_rtt_ohm": 60, "drive": "RZQ/7",
            "scope": "Normal-temperature MRS comparison only. No controller setup or training.",
            "ranks": result}


def inspect(raw, expect=None, mhz=None):
    record = check_header(raw)
    record.update(geometry(raw, expect))
    record.update(timings(raw))
    if mhz is not None:
        record["device_clock_limits"] = clock_limits(record, mhz)
        record["ccu_frequency_fields"] = a523_pll(mhz)
        record["mrs_reference"] = mrs_reference(record)
    if len(raw) == 256 and raw[0] & 15 >= 2:
        pn = raw[128:146].strip(b" \x00\xff")
        if pn and all(32 <= byte < 127 for byte in pn):
            record["part_number_unverified"] = pn.decode("ascii")
    record["status"] = "profile match only"
    record["qualified"] = False
    return record


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("image", type=Path, help="128 or 256 raw SPD bytes from address 0x50")
    parser.add_argument("--expect", type=int, choices=(1, 2), help="required rank count")
    parser.add_argument("--clock-mhz", type=int, help="screen a DRAM clock in 12 MHz steps")
    parser.add_argument("--ccu", nargs=2, type=lambda x: int(x, 0), metavar=("PLL", "DRAM"),
                        help="screen saved CCU words at +0x10 and +0x800 against --clock-mhz")
    args = parser.parse_args()
    if args.ccu is not None and args.clock_mhz is None:
        parser.error("--ccu needs --clock-mhz")
    try:
        result = inspect(args.image.read_bytes(), args.expect, args.clock_mhz)
        if args.ccu is not None:
            result["ccu_readback"] = check_ccu(args.clock_mhz, *args.ccu)
    except (Incompatible, OSError) as exc:
        print(f"Rejected {args.image} ({exc})", file=sys.stderr)
        return 1
    print(json.dumps(result, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
