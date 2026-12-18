"""Synthetic SPD records for unit tests only. No EEPROM writes or I2C access."""

import binascii
import unittest

import spd


def checksum(data):
    end = 117 if data[0] & 0x80 else 126
    data[126:128] = binascii.crc_hqx(data[:end], 0).to_bytes(2, "little")
    return data


def sample(ranks=1, mirror=False, full_crc=False):
    data = bytearray(256)
    data[:16] = bytes([0x12 if full_crc else 0x92, 0x12, 0x0B, 3, 4, 0x21, 2,
                       1 + (ranks - 1) * 8, 3, 0x11, 1, 8, 10, 0, 0xFE, 0])
    # 13.125 ns minimum tAA, tRCD, tRP. tRC = 48.125 ns and tRFC = 260 ns.
    data[16:30] = bytes([105, 120, 105, 48, 105, 0x11, 24, 129, 32, 8, 60, 60, 1, 64])
    data[60:64] = bytes([15, 0x11, 0, int(mirror)])
    data[128:146] = b"SYNTHETIC".ljust(18)
    return checksum(data)


class ScreenTest(unittest.TestCase):
    def test_one_rank(self):
        report = spd.inspect(sample(), 1)
        self.assertEqual(report["target_mib"], 2048)
        self.assertEqual(report["module_mib"], 4096)
        self.assertEqual(report["crc_bytes"], 117)
        self.assertEqual(report["part_number_unverified"], "SYNTHETIC")
        self.assertFalse(report["qualified"])
        self.assertFalse(report["rank1_mirrored"])

    def test_both_dual_rank_mappings(self):
        for mirror in (False, True):
            record = spd.inspect(sample(2, mirror, full_crc=True)[:128], 2)
            self.assertEqual(record["rank1_mirrored"], mirror)
            self.assertEqual(record["target_mib"], 4096)
            self.assertEqual(record["module_mib"], 8192)
            self.assertEqual(record["crc_bytes"], 126)
            self.assertNotIn("part_number_unverified", record)
            self.assertFalse(record["qualified"])

    def test_crc_coverage(self):
        for extended in (False, True):
            raw = sample(full_crc=extended)
            for i in range(128):
                changed = bytearray(raw)
                changed[i] ^= 0x04
                if extended or i < 117 or i >= 126:
                    with self.subTest(i=i, coverage=extended), self.assertRaises(spd.Incompatible):
                        spd.inspect(changed)
                else:
                    spd.inspect(changed)

    def test_incompatible(self):
        for i, value in [(0, 0x90), (1, 0x20), (2, 0x0C), (3, 2), (4, 5), (4, 0x14),
                         (5, 0x19), (6, 0), (7, 2), (7, 0x11), (8, 0x0B), (8, 2),
                         (9, 0x10), (9, 0), (10, 0), (11, 0), (12, 12), (14, 0x7E),
                         (15, 128), (16, 111), (18, 126), (22, 0xFE), (25, 6), (33, 128),
                         (34, 1), (60, 17), (61, 2), (61, 32), (63, 1), (63, 2)]:
            raw = sample()
            raw[i] = value
            with self.subTest(index=i, value=value), self.assertRaises(spd.Incompatible):
                spd.inspect(checksum(raw))
        for invalid_length in (0, 10, 116, 127, 129, 255, 257, 512):
            with self.assertRaises(spd.Incompatible):
                spd.inspect(bytes(invalid_length))
        with self.assertRaises(spd.Incompatible):
            spd.inspect(sample(), 2)
        with self.assertRaises(spd.Incompatible):
            spd.inspect(sample(2), 1)

    def test_fine_timebase_and_ratings(self):
        raw = sample()
        raw[35], raw[36], raw[37], raw[38] = 0xF0, 0x10, 0x80, 0xFF
        result = spd.inspect(checksum(raw))
        t = result["minimum_ps"]
        self.assertEqual(t["tAA"], 13109)
        self.assertEqual(t["tRCD"], 13141)
        self.assertEqual(t["tRP"], 12997)
        self.assertEqual(t["tRC"], 48124)
        self.assertEqual(t["tRFC"], 260000)
        bins = result["timing_candidates_MT_s"]
        self.assertEqual(bins["1600"]["cas"], [11])
        self.assertEqual(bins["1600"]["tRFC_min_nCK"], 208)
        self.assertEqual(bins["1333"]["cas"][0], 9)
        self.assertEqual(bins["800"]["cas"], [6])
        self.assertEqual(bins["800"]["cwl"], 5)

    def test_controller_clock(self):
        # The component's -125 speed grade table excludes other modes
        # even if the SPD CL bitmap advertises those CAS values.
        for mhz, data, cwl, wr in [(360, [6], 5, 6), (396, [6], 5, 6),
                                  (408, [7, 8], 6, 8), (528, [7, 8], 6, 8),
                                  (540, [9, 10], 7, 10), (660, [9, 10], 7, 10),
                                  (672, [11], 8, 12), (792, [11], 8, 12)]:
            value = spd.inspect(sample(), mhz=mhz)["device_clock_limits"]
            self.assertEqual(value["cas"], data)
            self.assertEqual(value["cwl"], cwl)
            self.assertEqual(value["MR0_write_recovery_nCK"], wr)
        limits = spd.inspect(sample(), mhz=360)["device_clock_limits"]
        self.assertEqual(limits["tREFI_max_nCK_1x"], 2808)
        self.assertEqual(limits["tREFI_max_nCK_2x"], 1404)
        self.assertEqual(limits["tRFC_min_nCK"], 94)
        for bad in (0, -12, 300, 400, 800, 804):
            with self.assertRaises(spd.Incompatible):
                spd.inspect(sample(), mhz=bad)

    def test_dividers(self):
        for mhz in range(312, 793, 12):
            config = spd.a523_pll(mhz)
            pll_n = config["PLL_N_field"]
            half = config["PLL_OUTPUT_DIV2_bit"]
            vco = 24 * (pll_n + 1)
            self.assertTrue(1180 <= vco <= 2520)
            self.assertEqual(vco, 2 * mhz * (half + 1))
            self.assertEqual(config["DRAM_CLK_MHz"] * 2, mhz)
            pll = 0xF8000000 | (pll_n << 8) | half
            self.assertEqual(spd.check_ccu(mhz, pll, 0x80000003)["PLL_DDR_CTRL_REG"],
                             f"0x{pll:08X}")
        self.assertEqual(spd.a523_pll(324)["PLL_N_field"], 53)
        self.assertEqual(spd.a523_pll(588)["PLL_OUTPUT_DIV2_bit"], 1)
        self.assertEqual(spd.a523_pll(600)["PLL_OUTPUT_DIV2_bit"], 0)
        self.assertNotIn("ccu_frequency_fields", spd.inspect(sample()))

    def test_clock_readback(self):
        # Typical capture after the self-clearing update bit returns to zero.
        pll, dram = 0xF8003501, 0x80000003
        spd.check_ccu(324, pll, dram)
        for bit in (0, 1, 8, 15, 24, 27, 28, 29, 30, 31):
            with self.assertRaises(spd.Incompatible):
                spd.check_ccu(324, pll ^ (1 << bit), dram)
        for bit in (0, 1, 2, 3, 4, 24, 25, 26, 27, 31):
            with self.assertRaises(spd.Incompatible):
                spd.check_ccu(324, pll, dram ^ (1 << bit))
        for wrong in (0xF8001A00, -1, 0x1F8003501):
            with self.assertRaises(spd.Incompatible):
                spd.check_ccu(324, wrong, dram)

    def test_bring_up_delays(self):
        t = spd.inspect(sample(2, True), 2, 324)["device_clock_limits"]
        self.assertEqual(t["reference_waits_nCK"], {
            "tRCD": 5, "tRP": 5, "tRAS": 12, "tRC": 17,
            "tRRD": 4, "tFAW": 13, "tCCD": 4, "tWR": 6, "tWTR": 4,
            "tRTP": 4, "tXPR": 88, "tMRD": 4, "tMOD": 12,
            "tZQinit": 512, "tDLLK": 512, "tCKSRX": 5,
        })
        self.assertEqual(t["tRFC_min_nCK"], 85)
        self.assertEqual(t["tREFI_max_nCK_1x"], 2527)
        self.assertEqual(t["tREFI_max_nCK_2x"], 1263)
        data = sample()
        data[24:26] = (350 * 8).to_bytes(2, 'little')
        limits = spd.inspect(checksum(data), mhz=324)["device_clock_limits"]
        self.assertEqual(limits["tRFC_min_nCK"], 114)
        self.assertEqual(limits["reference_waits_nCK"]["tXPR"], 117)

    def test_clock_limits(self):
        data = sample()
        data[14] &= ~(1 << (6 - 4))
        with self.assertRaises(spd.Incompatible):
            spd.inspect(checksum(data), mhz=360)
        data[16] = 110  # tAA of 13.75 ns excludes CL7 at 1066 MT/s
        data[17] = 121  # WR must round up to the next valid encoding
        limits = spd.inspect(checksum(data), mhz=528)["device_clock_limits"]
        self.assertEqual(limits["cas"], [8])
        self.assertEqual(limits["MR0_write_recovery_nCK"], 10)
        data[17] = 255
        with self.assertRaises(spd.Incompatible):
            spd.inspect(checksum(data), mhz=792)

    def test_mrs_trace(self):
        report = spd.inspect(sample(2, True), 2, 360)
        ref = report["mrs_reference"]
        pairs = [[(c["J301_BA"], c["J301_A"]) for c in t["commands"]] for t in ref["ranks"]]
        self.assertEqual(pairs[0], [(2, "0x0000"), (3, "0x0000"), (1, "0x0006"), (0, "0x1520")])
        self.assertEqual(pairs[1], [(1, "0x0000"), (3, "0x0000"), (2, "0x0006"), (0, "0x14C0")])
        self.assertEqual(ref["cas"], 6)
        self.assertEqual(ref["cwl"], 5)
        self.assertNotIn("mrs_reference", spd.inspect(sample(2, True)))
        unmapped = spd.inspect(sample(2), 2, 396)["mrs_reference"]["ranks"]
        self.assertEqual(unmapped[0]["commands"], unmapped[1]["commands"])
        self.assertEqual(len(spd.inspect(sample(), 1, 360)["mrs_reference"]["ranks"]), 1)

    def test_mrs_speed_grade(self):
        for freq, mr0, mr2 in [(360, 0x1520, 0), (528, 0x1940, 8),
                               (648, 0x1B60, 16), (792, 0x1D70, 24)]:
            report = spd.inspect(sample(2, True), 2, freq)
            limits = report["device_clock_limits"]
            self.assertEqual(spd.mode_registers(limits, max(limits["cas"])), (mr0, 6, mr2, 0))
            for group in report["mrs_reference"]["ranks"]:
                self.assertEqual([c["MR"] for c in group["commands"]], [2, 3, 1, 0])
                for c in group["commands"]:
                    word = int(c["J301_A"], 16)
                    self.assertEqual(spd.mrs_at_socket(c["J301_BA"], word, group["mirrored"]),
                                     (c["MR"], int(c["chip_word"], 16)))
            with self.assertRaises(spd.Incompatible):
                spd.mode_registers(limits, 15)

    def test_mrs(self):
        self.assertEqual(spd.mrs_at_socket(1, 0x00A8, True), (2, 0x0150))
        self.assertEqual(spd.mrs_at_socket(2, 0x0150, True), (1, 0x00A8))
        for bank in range(8):
            for address in [0, 0xFFFF, 0x1F14, 4, 0x20] + [1 << i for i in range(16)]:
                normal = bank, address
                self.assertEqual(spd.mrs_at_socket(*normal, False), normal)
                mirrored = spd.mrs_at_socket(*normal, True)
                self.assertEqual(spd.mrs_at_socket(*mirrored, True), normal)
        for bad in ((-1, 0), (8, 0), (0, 0x10000), (0, -1)):
            with self.assertRaises(ValueError):
                spd.mrs_at_socket(*bad, True)


if __name__ == "__main__":
    unittest.main()
