"""D3-02 pin checks independent of the route extraction and CAD net names.

U201 follows the DDR3 column of the Allwinner A523 standard schematic V2.4.
J301 uses the non-ECC 204-pin SO-DIMM pin assignments for 4 Gbit x8 devices.
Tests cover electrical connections. They cannot validate a firmware image.
"""

# For each data byte, DQ0..DQ7 in bit order, DM, DQS, DQS#.
MODULE = (
    (5, 7, 15, 17, 4, 6, 16, 18, 11, 12, 10),
    (21, 23, 33, 35, 22, 24, 34, 36, 28, 29, 27),
    (39, 41, 51, 53, 40, 42, 50, 52, 46, 47, 45),
    (57, 59, 67, 69, 56, 58, 68, 70, 63, 64, 62),
    (129, 131, 141, 143, 130, 132, 140, 142, 136, 137, 135),
    (147, 149, 157, 159, 146, 148, 158, 160, 153, 154, 152),
    (163, 165, 175, 177, 164, 166, 174, 176, 170, 171, 169),
    (181, 183, 191, 193, 180, 182, 192, 194, 187, 188, 186),
)
CPU = (
    "AA24 AA23 AC28 AD29 AA26 Y28 AA27 Y29 AA29 AB28 AB29",
    "W23 W24 W26 W27 U29 U27 U24 U23 W28 V28 V29",
    "AH21 AJ21 AD19 AF19 AG19 AH18 AJ17 AC17 AH20 AH19 AJ19",
    "AC15 AD15 AF15 AG15 AH17 AG17 AF17 AD17 AJ16 AH15 AJ15",
)
BYTE_MAP = (4, 5, 3, 2)
# A0..15, BA0..2, RAS#, CAS#, WE#, CS0#, CS1#, ODT0, ODT1.
CONTROL = "AF29 AH29 AE29 AG21 AC25 AC26 AJ23 AJ22 AF21 AE27 AJ25 AE28 AH23 AF25 AE21 AH24 AD21 AG23 AF23 AG25 AG27 AE23 AJ28 AH28 AG28 AG29"
CONTACT = (
    98,
    97,
    96,
    95,
    92,
    91,
    90,
    86,
    89,
    85,
    107,
    84,
    83,
    119,
    80,
    78,
    109,
    108,
    79,
    110,
    115,
    113,
    114,
    121,
    116,
    120,
)
VDD = (75, 76, 81, 82, 87, 88, 93, 94, 99, 100, 105, 106, 111, 112, 117, 118, 123, 124)
VSS = (
    2,
    3,
    8,
    9,
    13,
    14,
    19,
    20,
    25,
    26,
    31,
    32,
    37,
    38,
    43,
    44,
    48,
    49,
    54,
    55,
    60,
    61,
    65,
    66,
    71,
    72,
    127,
    128,
    133,
    134,
    138,
    139,
    144,
    145,
    150,
    151,
    155,
    156,
    161,
    162,
    167,
    168,
    172,
    173,
    178,
    179,
    184,
    185,
    189,
    190,
    195,
    196,
)


def check_module(b):
    checked = set()

    def socket(pin):
        if pin in checked:
            raise ValueError(f"Duplicate SO-DIMM check {pin}")
        checked.add(pin)
        return f"J301.{pin}"

    for group, slot in enumerate(BYTE_MAP):
        for ball, pin in zip(CPU[group].split(), MODULE[slot], strict=True):
            b.link("U201." + ball, socket(pin), only=True)
    for index, slot in enumerate((0, 1, 6, 7)):
        *bits, mask, p, n = MODULE[slot]
        b.nc(*(socket(pin) for pin in bits))
        for pin, num, rail in (
            (mask, 310 + index, "VCC_DRAM"),
            (p, 324 + 2 * index, "GND"),
            (n, 323 + 2 * index, "VCC_DRAM"),
        ):
            r = f"R{num}"
            b.value(r, "100")
            b.link(socket(pin), r + ".2", only=True)
            b.named(rail, r + ".1")
    for ball, pin in zip(CONTROL.split(), CONTACT, strict=True):
        b.link("U201." + ball, socket(pin), only=True)
    b.nc("U201.AE26")
    b.value("R301", "120 / 1%")
    b.link("U201.U25", "R301.1", only=True)
    b.named("GND", "R301.2", "R302.2", "R309.2", "C340.2")
    b.link("U201.AC19", "R302.1", socket(30), only=True)
    b.link("U201.AH27", "R307.1", "R308.1", "R309.1", "C340.1", only=True)
    b.value("C340", "3.9pF")
    for r in ("R302", "R309"):
        b.value(r, "4.7k")
    for i in range(2):
        r = f"R{307 + i}"
        b.value(r, "0")
        b.link(r + ".2", socket(73 + i), only=True)
    for i, ball in enumerate(("AH26", "AJ26")):
        trunk = f"L{306 + i}"
        b.value(trunk, "6.2nH")
        b.link("U201." + ball, f"C339.{1 + i}", trunk + ".1", only=True)
        b.link(
            trunk + ".2", f"C338.{1 + i}", f"L{302 + i}.1", f"L{304 + i}.1", only=True
        )
        for rank in range(2):
            l = f"L{302 + i + 2 * rank}"
            b.value(l, "7.5nH" if rank else "6.8nH")
            b.link(l + ".2", socket(101 + 2 * i + rank), only=True)
    b.value("C338", "4.0pF")
    b.value("C339", "2.7pF")
    for pin in VDD:
        b.named("VCC_DRAM", socket(pin))
    for pin in VSS:
        b.named("GND", socket(pin))
    b.nc(*(socket(pin) for pin in (77, 122, 125, 198)))
    b.named("GND", socket(197), socket(201))
    b.named("VCC_3V3", socket(199), "R319.1", "R320.1", "U201.J12")
    for pin, net, ball, r in [
        (200, "SPD_SDA", "L29", "R320"),
        (202, "SPD_SCL", "L28", "R319"),
    ]:
        b.named(net, socket(pin), "U201." + ball, r + ".2", only=True)
        b.value(r, "4.7k")
    for pin, rail, c, top, bottom in [
        (1, "DDR_VREFDQ", "C334", "R317", "R318"),
        (126, "DDR_VREFCA", "C335", "R321", "R322"),
    ]:
        b.named(rail, socket(pin), c + ".1", top + ".2", bottom + ".1", only=True)
        for r in (top, bottom):
            b.value(r, "100")
        b.named("VCC_DRAM", top + ".1")
        b.named("GND", bottom + ".2", c + ".2")
    # The module joins the contacts. Keep the two carrier paths distinct.
    for pin, feed, cap, series, sense, sample in [
        (203, "R336", "C331", "R346", "R338", "R341"),
        (204, "R337", "C336", "R347", "R339", "R342"),
    ]:
        b.link(feed + ".2", cap + ".1", series + ".1", only=True)
        b.link(socket(pin), series + ".2", sense + ".1", sample + ".1", only=True)
        b.named("GND", cap + ".2")
    check_termination(b)
    if checked != set(range(1, 205)):
        raise ValueError("Incomplete module coverage")


def check_termination(b):
    """Trace both feedback paths, the delay and the switched discharge."""
    b.named(
        "DDR_VTT",
        "U303.3",
        "C329.1",
        "C330.1",
        "C342.1",
        "R336.1",
        "R337.1",
        "R350.1",
        only=True,
    )
    b.named("VTT_SENSE", "U303.5", "R338.2", "R339.2", "R340.1", "C342.2", only=True)
    b.link("R341.2", "R342.2", "C343.1", "U305.3", only=True)
    b.named("VCC_DRAM", "R343.1")
    b.link("R343.2", "R344.1", "R345.1", "C344.1", "U305.4", only=True)
    b.link("U305.1", "R345.2", "C344.2", "R340.2", only=True)

    # The switch selects VSYS or ground. Neither output drives a buck
    # enable directly, and R351 must hold VDD during VTT discharge.
    b.named("VSYS", "U305.6", "C345.1", "U306.2", "U306.7", "U306.8", "C346.1")
    b.named(
        "GND",
        "U305.2",
        "U306.3",
        "U306.4",
        "U306.9",
        "C343.2",
        "C345.2",
        "C346.2",
        "C347.2",
        "R344.2",
        "Q301.2",
    )
    b.link("U306.10", "R348.1", only=True)
    b.named("VTT_EN", "R348.2", "U305.5", "U303.7", "U303.9", "R351.1", only=True)
    b.named("DRAM_EN", "R351.2", "C347.1", "U302.8", only=True)
    b.link("U306.6", "R349.1", only=True)
    b.link("Q301.1", "R349.2", only=True)
    b.link("R350.2", "Q301.3", only=True)

    # Compare the symbol to DBV0006A and DQA0010A, including enable polarity.
    for ref, names in (
        ("U305", "OUT V- IN+ IN- EN V+"),
        ("U306", "SEL1 S1A GND S2A SEL2 D2 S2B VDD S1B D1"),
    ):
        for pin, name in enumerate(names.split(), 1):
            if b.names[ref, str(pin)].removesuffix(f"_{pin}") != name:
                raise ValueError(f"Check {ref} pin {pin} against the data sheet")
    # Check gain, matching, discharge rating and package identity.
    for mpn, value, refs in [
        ("OPA334AIDBVR", "OPA334AIDBVR", "U305"),
        ("TMUX1136DQAR", "TMUX1136DQAR", "U306"),
        ("AO3400A", "AO3400A", "Q301"),
        ("PE0603FRM070R01L", "0.010", "R336 R337"),
        ("PE0805FRM070R025L", "0.025", "R346 R347"),
        ("RT0402BRD072K2L", "2.2k", "R338 R339 R341 R342"),
        ("PTFR0402Q2K00N9", "2k", "R343 R344"),
        ("0402WGF1002TCE", "10k", "R340"),
        ("RE0402BRE071ML", "1M", "R345"),
        ("0402WGF1200TCE", "120 / 1%", "R348 R349"),
        ("SR1206JR-7T1R5L", "1.5", "R350"),
        ("0402WGF3002TCE", "30k", "R351"),
    ]:
        for ref in refs.split():
            b.value(ref, value)
            if b.parts[ref].findtext("fields/field[@name='MPN']") != mpn:
                raise ValueError(f"Review {ref} and the VTT limits after substitution")


def check_memory_power(b):
    for ball in "T20 T21 T22 U21 V21 W21 Y14 Y15 Y16 Y17 Y19 Y21".split():
        b.named("VCC_DRAM", "U201." + ball)
    b.named(
        "VCC_PM_1V8",
        "U501.19",
        "U502.14",
        "U201.AC7",
        "U302.3",
        "U306.1",
        "U306.5",
        "U304.4",
        "TP304.1",
        "R331.1",
        "R333.1",
    )
    b.named("VCC_AVCC", "U201.AA21", "R211.1", "R213.1")
    b.named("VSYS", "U302.1", "U303.10")
    b.link("U302.7", "L301.1", only=True)
    b.named("VCC_DRAM", "L301.2", "R314.1", "U302.5", "U303.1", "U303.2", "TP302.1")
    b.link("R314.2", "R315.1", only=True)
    b.link("U302.4", "R315.2", "R316.1", only=True)
    b.named(
        "GND", "U302.2", "U303.4", "U303.8", "U303.11", "U304.2", "R316.2", "TP303.1"
    )
    b.named("VCC_3V3", "R334.1")
    b.link("U304.1", "R334.2", "R335.1", only=True)
    b.link("U304.5", "C341.1", only=True)
    b.named("GND", "R335.2", "C341.2")
    b.link("U302.6", "U304.3", "TP301.1", "R331.2", "R927.2", only=True)
    b.link("U304.6", "R333.2", "R332.1", only=True)
    b.link(
        "U201.AC11",
        "U501.1",
        "U502.13",
        "R332.2",
        "TP305.1",
        "C259.1",
        "R504.2",
        only=True,
    )
    for digi in range(2):
        loss = "R" + str(204 + digi)
        up = "R" + str(206 + digi)
        b.link(("U201.A5", "U201.B5")[digi], loss + ".1", up + ".2", only=True)
        b.named("GND", loss + ".2")
        b.named("VCC_3V3", up + ".1")
        b.value(loss, "1k")
    b.link("U201.W2", "R211.2", "R212.1", only=True)
    b.link("U201.W3", "R213.2", "R214.1", only=True)
    b.named("GND", "R212.2", "R214.2")
    for ref, value in {
        "R211": "10k / 1%",
        "R212": "3.9k / 1%",
        "R213": "10k / 1%",
        "R214": "5.1k / 1%",
        "R314": "19.6k",
        "R315": "19.6k",
        "R316": "22k",
        "L301": "470nH",
        "R332": "0",
    }.items():
        b.value(ref, value)


def check_power(b):
    """A523 standby option, AXP717C and two-phase AXP323. Check against terminal numbers."""
    b.value("U501", "AXP717C")
    b.value("U502", "AXP323")
    b.named("GND", "U501.8", "U501.53", "U502.9", "U502.21")
    b.named(
        "VSYS",
        "L504.2",
        *("U501." + p for p in "9 15 20 25 31 32 43 44".split()),
        "U502.2",
        "U502.17",
        "U502.20",
    )
    b.named("PMIC_VMID", "U501.47", "U501.48", "C502.1", only=True)
    b.link("U501.7", "C508.1", only=True)
    # X-Powers AXP323 V1.1 §7.2, separate from the AXP717C interrupt.
    b.link("U502.7", "C551.1", "R506.1", only=True)
    b.link("U502.11", "R506.2", only=True)
    b.value("R506", "4.7k")
    if b.parts["R506"].findtext("fields/field[@name='MPN']") != "0402WGF4701TCE":
        raise ValueError("Unexpected R506 interrupt pull-up")
    for pin, cap in [(8, 552), (12, 550), (15, 549)]:
        b.link(f"U502.{pin}", f"C{cap}.1", only=True)
    b.named("GND", *(f"C{c}.2" for c in [502, 508, 509, 516, 549, 550, 551, 552]))
    b.nc(
        *("U501." + p for p in "2 3 13 14 18 21 22 36 38 40".split()),
        "U502.10",
    )
    # Keep the two switch nodes distinct. The coil outputs and feedback are shared.
    for coil, terminals in enumerate(
        [
            "U501.10 U501.11",
            "U501.33",
            "U501.30",
            "U501.45 U501.46",
            "U502.18",
            "U502.19",
            "U502.3",
        ],
        start=501,
    ):
        b.link(f"L{coil}.1", *terminals.split(), only=True)
        b.value(f"L{coil}", "1uH")
    b.link("L503.2", "U501.29", "C516.1", only=True)
    b.link("U201.M19", "U502.1", "U502.16", only=True)
    b.link("U201.W10", "U502.4", only=True)
    b.link("U201.V16", "U501.12", only=True)
    b.link("U201.L15", "U501.34", only=True)
    for net, source, balls in [
        ("VDD_CPUL", "L501.2", "T16 T18 U16 U18"),
        ("VDD_CPUB", "L505.2 L506.2", "N16 N18 N19 P15 P16 P18 P19"),
        ("VDD_SYS", "L502.2", "K10 K19 L10 L18 L19 M12 M14 M15 N10 N8 P10 P9"),
        ("VDD_DNR", "L507.2", "U9 U10 V9 V10"),
        ("VCC_RTC", "U501.35 R503.1 R504.1 C509.1", "AA10"),
        ("VCC_PL", "U501.16 R501.1 R502.1", "AA9 H17 H18"),
        ("VCC_AVCC", "U501.17", "AA12 AA21 AB13 W6 W7"),
        ("VCC_1V8", "U501.23", "AG3 H10 J7 K21 N23"),
        ("VCC_3V3", "U501.26", "AA5 J12 J23 N22"),
        ("VDD_CPUS", "U501.28", "H15 Y12"),
        ("+3V3", "U701.22", "J6 N6"),
    ]:
        b.named(net, *source.split(), *("U201." + ball for ball in balls.split()))
    b.link("U201.AJ7", "R501.2", "U501.52", "U502.6", only=True)
    b.link("U201.AH7", "R502.2", "U501.51", "U502.5", only=True)
    b.link("U201.AD11", "U501.37", "C258.1", "R503.2", only=True)
    b.link("U501.6", "PWR_BUTTON1.1", "PWR_BUTTON1.3", "C510.1", "D123.1", only=True)
    b.named("GND", "PWR_BUTTON1.2", "C510.2", "C258.2", "C259.2", "D123.2")
    b.value("U304", "TPS389001QDSERQ1")
    b.value("C341", "15nF")
    for ref, value in [
        (501, "2.2k 1%"),
        (502, "2.2k 1%"),
        (503, "10k"),
        (331, "47k"),
        (333, "47k"),
        (334, "19.6k"),
        (335, "11.8k"),
    ]:
        b.value(f"R{ref}", value)


def check_charge_enable(b):
    """PD21, insertion-qualified latch, VBUS supervisor and external charger feed."""
    b.nc("U201.A28")
    b.named("CHARGE_EN", "U201.G29", "R937.1", "R938.1", "R939.1", only=True)
    b.link("R938.2", "U917.1", "U918.1", only=True)
    b.link("R939.2", "U917.3", "C987.1", only=True)
    b.link("U917.5", "R930.1", only=True)
    b.link("R930.2", "U910.1", "R931.1", only=True)
    b.link("U910.2", "R932.2", "R933.1", only=True)
    b.link("U910.9", "R934.1", only=True)
    b.link("U910.7", "C931.1", only=True)
    b.link("U918.5", "C984.1", "R935.2", "R936.1", only=True)
    b.named("VBUS", "R935.1", "R932.1", "U910.5")
    b.named("VCC_3V3", "U917.2", "U917.4", "U917.10", "U917.14", "U918.6")
    b.named(
        "GND",
        "U917.7",
        "U917.11",
        "U917.12",
        "U917.13",
        "U918.2",
        "U910.8",
        "C931.2",
        "C984.2",
        "C987.2",
        "R931.2",
        "R933.2",
        "R934.2",
        "R936.2",
        "R937.2",
    )
    b.nc("U917.6", "U917.8", "U917.9", "U918.4", "U910.3", "U910.4", "U910.10")
    for i, value in enumerate(
        ["1k", "10k", "38.3k", "10k", "3k", "100k", "10k", "10k", "10k", "10k"], 930
    ):
        b.value(f"R{i}", value)
    b.value("C984", "1nF")
    b.value("C987", "10nF")
    b.value("U917", "SN74HCS74PWR")
    b.value("U918", "TPS3808EG01DBVR")
    b.value("U910", "TPS259474LRPWR")


def check_cc_interlock(b):
    """Trace both CC inputs through the wired comparator pairs and reset gate."""
    b.named(
        "VCC_3V3",
        *"C988.1 C989.1 C994.1 R990.1 R994.1 R995.1 U919.3 U920.3 U920.5".split(),
    )
    b.named(
        "GND",
        *"R988.2 R989.2 R993.2 C988.2 C989.2 C990.2 C991.2 C993.2 C994.2 U919.12 U920.2 U921.2".split(),
    )
    b.nc("U921.3")
    b.named("/CC_REF", "R990.2", "U921.1", "C993.1", "R991.1", only=True)
    b.named("/CC_HI", "R991.2", "R992.1", "U919.4", "U919.8", only=True)
    b.named("/CC_LO", "R992.2", "R993.1", "U919.7", "U919.11", only=True)
    b.named("/CC_S1", "R986.2", "R988.1", "C990.1", "U919.5", "U919.6", only=True)
    b.named("/CC_S2", "R987.2", "R989.1", "C991.1", "U919.9", "U919.10", only=True)
    # OUT1 and OUT4 release for CC1 high with CC2 open. OUT2 and OUT3
    # release for the opposite orientation. A high selects Y = B OR C.
    b.link("U919.2", "U919.13", "R994.2", "U920.1", only=True)
    b.link("U919.1", "U919.14", "R995.2", "U920.6", only=True)
    b.named("CC_GATE", "U920.4", "U918.3", only=True)
    for mpn, val, parts in [
        ("RT0402BRD07100RL", "100", "R121 R122"),
        ("RT0402BRD0771K5L", "71.5k", "R986 R987"),
        ("RT0402BRD07200KL", "200k", "R988 R989"),
        ("0402WGF4702TCE", "47k", "R990 R991 R994 R995"),
        ("0402WGF1003TCE", "100k", "R992"),
        ("RT0402BRD0719K6L", "19.6k", "R993"),
        ("CL05B104KO5NNNC", "100nF", "C988 C989 C993"),
        ("CL05A105KA5NQNC", "1uF", "C994"),
        ("0402B102K500NT", "1nF", "C990 C991"),
        ("TLV9024QDYYRQ1", "TLV9024QDYYRQ1", "U919"),
        ("SN74LVC1G97DCKR", "SN74LVC1G97DCKR", "U920"),
        ("REF1112AIDBZR", "REF1112AIDBZR", "U921"),
    ]:
        for r in parts.split():
            b.value(r, val)
            if b.parts[r].findtext("fields/field[@name='MPN']") != mpn:
                raise ValueError(
                    f"Review CC thresholds and leakage before changing {r}"
                )


def check_interfaces(b):
    # A523 reference design leaves all three unused domains isolated.
    b.named(
        "GND", "U201.B14", "U201.C14", "R209.2", "R210.2", "D121.2", "D122.2", "D124.2"
    )
    b.nc(
        *(
            "U201." + pin
            for pin in "J15 E16 H12 H14 H20 H21 B17 C17 D16 A16 B16 B15 C15 E14".split()
        )
    )
    for number, pin, cc, rext, sense in [
        (121, 4, "A5", "E18", "R986.1"),
        (122, 5, "B5", "D18", "R987.1"),
    ]:
        b.link(f"J101.{cc}", f"R{number}.2", f"D{number}.1", only=True)
        b.link(f"U501.{pin}", f"R{number}.1", sense, only=True)
        b.link(f"U201.{rext}", f"R{number + 88}.1", only=True)
        b.value(f"R{number + 88}", "200 / 1%")
    b.named("VBUS", "D124.1")
    # Only the Schmitt buffer drives the A523 VBUS detection input.
    b.named("VBUS", "R123.1")
    b.link("R123.2", "R124.1", "C122.1", "U102.2", only=True)
    b.named("VCC_3V3", "U102.5", "C123.1")
    b.named("GND", "C122.2", "C123.2", "R124.2", "U102.3")
    b.nc("U102.1")
    b.link("U102.4", "R125.1", only=True)
    b.named("/USB0_VBUS_DET", "R125.2", "U201.L26", only=True)
    b.value("U102", "SN74LVC1G17DCKR")
    b.value("R123", "10k")
    b.value("R124", "30k")
    b.value("C122", "1nF")
    b.value("R125", "1k")
    b.value("C123", "100nF")
    b.named("VCC_3V3", "J105.4")
    b.link("U201.B12", "R203.1", only=True)
    b.link("R203.2", "J105.5")
    b.link("U201.R1", "R208.2", only=True)
    b.link("R208.1", "U701.17")
    b.value("R203", "33")
    b.value("R208", "33")
    for ball, pin in zip(
        "A12 B13 C13 B11 C11 C12".split(), [3, 7, 8, 1, 2, 9], strict=True
    ):
        b.link("U201." + ball, f"J105.{pin}")
    for ball, pin in zip(
        "R2 P3 P2 T3 T2 U3 R5 R4 F10 E10 D10 B10 A10".split(),
        [16, 18, 19, 14, 15, 42, 43, 44, 12, 13, 34, 6, 7],
        strict=True,
    ):
        b.link("U201." + ball, f"U701.{pin}")
    b.link("U201.U4", "R719.1", only=True)
    b.link("R719.2", "U701.41", only=True)
    check_radio(b)
    b.named(
        "VBUS",
        "C121.1",
        "U101.5",
        "J101.A4",
        "J101.A9",
        "J101.B4",
        "J101.B9",
        "U501.49",
        "U501.50",
        "U910.5",
    )
    b.named(
        "GND",
        "C121.2",
        "U101.2",
        "J101.A1",
        "J101.A12",
        "J101.B1",
        "J101.B12",
        "J101.SH",
    )
    for pin, esd_in, esd_out, ball in [(6, 3, 4, "A18"), (7, 1, 6, "B18")]:
        b.link(f"J101.A{pin}", f"J101.B{pin}", f"U101.{esd_in}", only=True)
        b.link(f"U101.{esd_out}", "U201." + ball, only=True)
    b.link("U201.E20", "U3.30", only=True)
    b.link("U201.D20", "U3.31", only=True)


def check_display(b):
    """30-contact upper-contact connector, two data lanes, separate logic and panel rails."""
    # The reference carrier has a lower-contact connector on the reverse.
    # J801 is on the front. Its pad index is 31 minus the reference contact.
    for ball, ref_pin, lane in [
        ("A24", 14, "D0P"), ("B24", 13, "D0N"),
        ("A25", 17, "D1P"), ("B25", 16, "D1N"),
        ("A26", 20, "CKP"), ("B26", 19, "CKN"),
    ]:
        b.named("/A523 Display DSI/DSI." + lane, "U201." + ball,
                f"J801.{31 - ref_pin}", only=True)
    b.nc("U201.J29", "U802.1", *(f"J801.{i}" for i in (21, 25, 26, 27, 28, 29)))
    b.named("/LCD_RST", "U201.K27", "U802.2", "R803.1", only=True)
    b.link("U802.4", "J801.20", "R804.1", only=True)
    b.named("VDDI_LCD", "U501.24", "J801.22", "C532.1", "C803.1",
            "C804.1", "U802.5", only=True)
    b.named("VCC_LCD", "U501.27", "J801.23", "C534.1", "C401.1",
            "C402.1", only=True)
    b.named("VSYS", "U501.25")
    b.nc("U501.40")
    b.named("GND", "J801.MP", "U802.3", "U801.2",
            *(f"J801.{i}" for i in (4, 5, 6, 7, 8, 9, 10, 13, 16, 19, 24, 30)),
            *(f"C{i}.2" for i in (401, 402, 532, 534, 801, 802, 803, 804)),
            *(f"R{i}.2" for i in (801, 802, 803, 804)))
    b.named("/LCD_PWM", "U201.K28", "U801.4", "R801.1", only=True)
    b.named("+5V", "C801.1", "U801.6", "L801.1", "L3.1", "U15.6", "C32.1")
    b.link("U801.1", "L801.2", "D801.2", only=True)
    b.link("U801.5", "D801.1", "C802.1", "J801.3", only=True)
    b.link("U801.3", "J801.1", "J801.2", "R802.1", only=True)
    b.link("U15.1", "L3.2", "D13.2", only=True)
    b.named("+13v", "U15.5", "D13.1", "C44.1", "D15.2", "D19.2", only=True)
    for start in (15, 19):
        for i in range(start, start + 3):
            b.link(f"D{i}.1", f"D{i + 1}.2", only=True)
    b.link("U15.3", "D18.1", "D22.1", "R23.1", only=True)
    b.link("U15.4", "U1.39", "R22.1", only=True)
    b.named("GND", "R22.2", "R23.2", "C32.2", "C44.2", "U15.2")
    for mpn, value, refs in [
        ("W395HDC001-A", "W395HDC001-A", "DS801"),
        ("AFC07-S30ECA-00", "AFC07-S30ECA-00", "J801"),
        ("SN74LVC1G34DBVR", "SN74LVC1G34", "U802"),
        ("AP3032KTR-G1", "AP3032", "U801 U15"),
        ("1N5819WS", "1N5819WS", "D801 D13"),
        ("MNR4018T6R8MT", "6.8uH", "L801 L3"),
        ("RC0402FR-075R62L", "5R62", "R802"),
        ("0402WGF100JTCE", "10", "R23"),
        ("0402WGF2201TCE", "2.2k 1%", "R801 R501 R502"),
        ("0402WGF1002TCE", "10k", "R803 R804"),
        ("CL31B225KBHNNNE", "2.2uF 50V", "C802 C44"),
        ("CL10A106KO8NQNC", "10uF", "C801 C32"),
        ("LTW-010DCG-PM-HP8", "LED", "D15 D16 D17 D18 D19 D20 D21 D22"),
        ("CL05B104KO5NNNC", "100nF", "C401 C803 C804"),
        ("CL05A475KP5NRNC", "4.7uF", "C402 C532 C534"),
    ]:
        for ref in refs.split():
            b.value(ref, value)
            if b.parts[ref].findtext("fields/field[@name='MPN']") != mpn:
                raise ValueError(f"Check display and lighting parts at {ref}")


def check_cells(b):
    """Trace each power path from its holder, including both MOSFETs and NTCs."""
    b.named("VBAT", "U911.6", "U912.6", "U501.41", "U501.42", "C948.1", "C968.1")
    b.link(
        "U910.6",
        "C932.1",
        "U913.1",
        "U914.1",
        "U915.5",
        "U916.5",
        "C944.1",
        "C964.1",
        "R956.2",
        "R957.2",
        "R976.2",
        "R977.2",
        "C981.1",
        "C983.1",
        "R981.1",
        "R984.1",
        "D909.2",
        "D910.2",
        only=True,
    )
    b.link("TH901.1", "U501.39")
    b.named("GND", "BT1.2", "BT2.2", "TH901.2", "TH902.2", "TH903.2")
    for i in range(2):
        cell = f"BT{i + 1}"
        fuse = f"F{i + 1}"
        switch = f"U{911 + i}"
        charger = f"U{913 + i}"
        comparator = f"U{915 + i}"
        sensor, bias, diode = f"Q{905 + i}", f"R{996 + i}", f"D{909 + i}"
        detector, series = (f"Q{901 + 2 * i + j}" for j in range(2))
        zener, clamp, red, green = (f"D{901 + 4 * i + j}" for j in range(4))
        r = [f"R{940 + 20 * i + j}" for j in range(18)]
        c = [f"C{940 + 20 * i + j}" for j in range(9)]
        level, enable, pull = (f"R{980 + 3 * i + j}" for j in range(3))
        filt = f"C{980 + 2 * i}"
        b.value(fuse, "5A")
        for ref, val in zip(
            r,
            [
                "0.027",
                "1M",
                "499k",
                "499k",
                "187k",
                "1k",
                "0.22",
                "750",
                "24k",
                "82k",
                "140k",
                "100",
                "100k",
                "100k",
                "0.47",
                "1M",
                "3k",
                "3k",
            ],
            strict=True,
        ):
            b.value(ref, val)
        for ref, val in zip(
            c,
            ["22uF", "22uF", "10uF", "1nF", "10uF", "10uF", "1nF", "100nF", "10uF"],
            strict=True,
        ):
            b.value(ref, val)
        for ref, val in (
            (switch, "TPS259474LRPWR"),
            (level, "20k"),
            (sensor, "AO3401A"),
            (bias, "140k"),
            (diode, "9V1"),
            (enable, "10k"),
            (pull, "30k"),
            (filt, "1nF"),
            (detector, "AO3401A"),
            (series, "AO3401A"),
            (zener, "9V1"),
            (clamp, "1N5819WS"),
        ):
            b.value(ref, val)

        # Only the outputs of the two reverse-blocking switches may meet.
        b.link(cell + ".1", fuse + ".2", only=True)
        b.link(fuse + ".1", r[0] + ".1", only=True)
        b.link(
            r[0] + ".2",
            switch + ".5",
            sensor + ".3",
            r[11] + ".2",
            r[14] + ".2",
            *(r[j] + ".1" for j in (1, 3, 6)),
            *(c[j] + ".1" for j in (0, 1, 7)),
            only=True,
        )
        b.link(switch + ".1", r[1] + ".2", r[2] + ".1", only=True)
        b.link(switch + ".2", r[3] + ".2", r[4] + ".1", only=True)
        b.link(switch + ".9", r[5] + ".1", only=True)
        b.link(switch + ".7", c[3] + ".1", only=True)
        b.link(r[6] + ".2", c[2] + ".1", only=True)
        b.nc(*(f"{switch}.{j}" for j in (3, 4, 10)))
        b.named(
            "GND",
            switch + ".8",
            sensor + ".1",
            *(c[j] + ".2" for j in range(9)),
            *(r[j] + ".2" for j in (2, 4, 5, 7, 8, 9, 12, 13, 15)),
        )

        # A charger driving OUT can hold up its own enable after a reversal.
        # Sample the fused input through a separate P-channel switch.
        b.link(sensor + ".2", r[10] + ".1", bias + ".1", only=True)
        b.link(bias + ".2", diode + ".1", only=True)
        for ref, mpn in (
            (sensor, "AO3401A"),
            (diode, "BZX384-B9V1,115"),
            (bias, "RP73PF1E140KBTD"),
            (r[10], "RP73PF1E140KBTD"),
            (level, "RT0402BRB0720KL"),
        ):
            if b.parts[ref].findtext("fields/field[@name='MPN']") != mpn:
                raise ValueError(f"Check {ref} in bay {i + 1} charge detection")

        # Charger OUT connects both of the power pair's P-channel sources.
        b.link(
            charger + ".10",
            c[5] + ".1",
            zener + ".1",
            detector + ".2",
            series + ".2",
            only=True,
        )
        b.link(zener + ".2", detector + ".1", r[11] + ".1", only=True)
        b.link(clamp + ".1", detector + ".3", series + ".1", r[12] + ".1", only=True)
        b.link(series + ".3", r[13] + ".1", r[14] + ".1", only=True)
        b.link(charger + ".4", f"TH{902 + i}.1", c[6] + ".1", r[15] + ".1", only=True)
        b.named(
            "GND",
            charger + ".5",
            charger + ".11",
            clamp + ".2",
            comparator + ".2",
            level + ".2",
            pull + ".2",
            filt + ".2",
            f"C{981 + 2 * i}.2",
        )
        for suffix, pin in ((7, 2), (8, 9), (9, 6)):
            b.link(f"{charger}.{pin}", r[suffix] + ".1", only=True)
        b.link(
            r[10] + ".2",
            level + ".1",
            filt + ".1",
            comparator + ".3",
            comparator + ".4",
            only=True,
        )
        b.link(charger + ".3", comparator + ".6", enable + ".2", pull + ".1", only=True)
        b.link(charger + ".7", comparator + ".1", red + ".1", only=True)
        b.link(charger + ".8", green + ".1", only=True)
        b.link(red + ".2", r[16] + ".1", only=True)
        b.link(green + ".2", r[17] + ".1", only=True)


def check_design(b):
    if b.dnp - b.virtual != {"C701", "C702", "D701", "R5", "R206", "R207", "R504"}:
        raise ValueError("Check population of straps and matching components")
    check_module(b)
    check_power(b)
    check_peripheral_power(b)
    check_bypass(b)
    check_hub(b)
    check_charge_enable(b)
    check_cc_interlock(b)
    check_memory_power(b)
    check_interfaces(b)
    check_display(b)
    check_cells(b)
    check_packages(b)


def check_packages(b):
    """Guard changes in lead geometry and output drive at the new order codes."""
    for refs, footprint in (
        ("U1", "Package_QFP:LQFP-48_7x7mm_P0.5mm"),
        ("U102 U923", "Package_TO_SOT_SMD:SOT-353_SC-70-5"),
        ("U922", "Package_TO_SOT_SMD:SOT-23-6"),
        ("L501 L502 L503", "blackpants:L_Cjiang_FTC252012S"),
        ("R336 R337", "blackpants:R_Yageo_PE0603"),
        ("R346 R347", "blackpants:R_Yageo_PE0805"),
    ):
        for ref in refs.split():
            if b.parts[ref].findtext("footprint") != footprint:
                raise ValueError(f"Recheck {ref} lead pattern")

    if {pin for ref, pin in b.pins if ref == "U1"} != set(map(str, range(1, 49))):
        raise ValueError("U1 requires LQFP48 without an exposed pad")
    b.named("GND", "U1.8", "U1.23", "U1.35", "U1.47")
    b.named("+3V3", "U1.1", "U1.9", "U1.24", "U1.36", "U1.48")
    b.link("U1.7", "C6.2", "J3.3", only=True)
    # With the rear boot switch removed, keep a defined boot strap and wired recovery.
    b.value("R33", "1k")
    b.link("U1.44", "R33.2", only=True)
    b.named("GND", "R33.1", "J3.5")
    b.named("+3V3", "J3.1")
    b.link("U1.34", "J3.2", only=True)
    b.link("U1.37", "J3.4", only=True)
    for refs, number, name, kind in (
        ("U910 U911 U912", "3", "PG", "open_collector+no_connect"),
        ("U910 U911 U912", "4", "PGTH", "input+no_connect"),
        ("U922", "2", "OUT1", "output"),
        ("U922", "3", "OUT2", "output"),
        ("U923", "4", "Y", "open_collector"),
    ):
        for ref in refs.split():
            pin = (ref, number)
            if b.names[pin] != name + "_" + number or b.types[pin] != kind:
                raise ValueError(f"Recheck {ref}.{number} ({name}) drive")


def check_peripheral_power(b):
    """VSYS feeds two converters. U922 and U923 qualify the reset request."""
    b.named("VSYS", "C910.1", "L901.1", "U901.10")
    b.link("U901.1", "U901.2", "L901.2", only=True)
    b.link("U901.6", "C911.1", only=True)
    b.link("U901.7", "R910.2", "R911.1", only=True)
    b.named("VCC_3V3", "U901.9")
    b.nc("U901.5", "U901.8")
    b.named(
        "+5V",
        "U901.3",
        "U901.4",
        "C912.1",
        "C913.1",
        "C914.1",
        "R910.1",
        "TP901.1",
        "U4.7",
        "C30.2",
        "U801.6",
        "U15.6",
    )
    b.named("VSYS", "U7.1", "C920.1")
    b.named("VCC_3V3", "U7.8", "R923.1")
    b.link("R920.2", "R922.1", only=True)
    b.link("U7.4", "R922.2", "R921.1", only=True)
    b.link("U7.6", "R924.2", "R928.1", "TP904.1", "U922.4", only=True)
    b.named("VCC_PL", "R925.1")
    b.named("VCC_PM_1V8", "U922.1", "C921.1", "U923.5", "C925.1")
    b.named("GND", "U923.3", "C925.2")
    b.named("VCC_DRAM", "R924.1")
    b.named("GND", "R928.2")
    b.link("U922.6", "R925.2", "R926.1", only=True)
    b.link("U922.2", "U923.2", only=True)
    b.link("U922.3", "U923.1", only=True)
    b.link("U923.4", "R927.1", only=True)
    b.named("IO_PG", "R927.1")
    b.link("U7.7", "L902.1", only=True)
    b.named(
        "+3V3",
        "L902.2",
        "R920.1",
        "U7.5",
        "C922.1",
        "C923.1",
        "C924.1",
        "TP903.1",
    )
    b.named(
        "GND",
        "U901.11",
        "C910.2",
        "C911.2",
        "C912.2",
        "C913.2",
        "C914.2",
        "R911.2",
        "U7.2",
        "U7.3",
        "U922.5",
        "R926.2",
        "C921.2",
        "R921.2",
        "R923.2",
        "C920.2",
        "C922.2",
        "C923.2",
        "C924.2",
        "TP902.1",
    )
    for r, v in {
        "U901": "TPS61230DRCT",
        "U7": "TPS628304ADRLR",
        "U922": "TPS3779ADBVT",
        "U923": "74AUP1G09GW",
        "C925": "100nF",
        "L901": "1uH",
        "L902": "470nH",
        "C911": "10nF",
        "C920": "22uF",
        "C921": "100nF",
        "C922": "22uF",
        "C924": "22uF",
        "C923": "100nF",
        "R910": "88.7k",
        "R911": "22k",
        "R920": "56k",
        "R921": "20k",
        "R922": "56k",
        "R923": "100k",
        "R924": "2.2k",
        "R928": "19.6k",
        "R925": "16.5k",
        "R926": "10k 0.1%",
        "R927": "0",
    }.items():
        b.value(r, v)
    # These order codes determine the tolerance and temperature terms in rail_limits.py.
    for mpn, refs in [
        ("TPS259474LRPWR", "U910 U911 U912"),
        ("74AUP1G09GW,125", "U923"),
        ("TPS3779ADBVT", "U922"),
        ("STM32F042C6T6", "U1"),
        ("SN74LVC1G17DCKR", "U102"),
        ("FTC252012S1R0MGCD", "L501 L502 L503"),
        ("RT0402BRD0738K3L", "R932"),
        ("0402WGF1002TCE", "R933"),
        ("RT0402BRD07187KL", "R944 R964"),
        ("HP06W2F470LT5E", "R954 R974"),
        ("MPD151M1AD19015R", "C33 C34"),
        ("LQG15HN6N8G02D", "L302 L303"),
        ("RT0402BRD0756KL", "R920 R922"),
        ("PTFR0402B16K5N9", "R925"),
        ("RT0402BRD0719K6L", "R314 R315 R334 R928"),
        ("RT0402BRD0711K8L", "R335"),
        ("C0603C153J3GACTU", "C341"),
        ("TPS389001QDSERQ1", "U304"),
        ("RT0402BRD072K2L", "R924"),
        ("RT0402BRB0720KL", "R921"),
        ("RT0402BRB0710KL", "R926"),
        ("RT0402BRD0722KL", "R316"),
    ]:
        for ref in refs.split():
            if b.parts[ref].findtext("fields/field[@name='MPN']") != mpn:
                raise ValueError(
                    f"Recheck feedback and trip limits before changing {ref}"
                )


def check_bypass(b):
    """Keep the inductor and capacitor assumptions of bypass.md on the intended pins."""
    for ref in ("L301", "L902"):
        part = b.parts[ref]
        if (
            part.findtext("fields/field[@name='MPN']") != "FTC201610SR47MBCB"
            or part.findtext("footprint")
            != "blackpants:L_Cjiang_FTC201610S"
        ):
            raise ValueError(
                f"Recheck saturation current, land pattern and DCR of {ref}"
            )
    memory = {f"C{i}" for i in range(301, 328) if i not in (309, 318, 322, 323)} | {
        "C332"
    }
    for name, parts in [
        ("VCC_DRAM", memory),
        ("VBUS", {"C121", "C501", "C553", "C930"}),
        ("DDR_VTT", {"C329", "C330", "C342"}),
    ]:
        actual = {r for r, p in b.nets[name] if r.startswith("C") and r[1:].isdigit()}
        if parts != actual:
            raise ValueError(
                f"Recheck total capacitance on {name} after changes to {sorted(parts ^ actual)}"
            )
        for r in parts:
            b.named(name, r + ".1")
            b.named("VTT_SENSE" if r == "C342" else "GND", r + ".2")
    b.link("C333.1", "U303.6", only=True)
    b.named("GND", "C333.2")
    for net, group in [
        ("VSYS", "323 328 345 346 503 504 505 910 920"),
        ("VCC_PL", "525"),
        ("VCC_AVCC", "526"),
        ("VCC_PM_1V8", "528 921"),
        ("VCC_1V8", "531"),
        ("VCC_3V3", "533"),
        ("VDD_CPUS", "535"),
        ("VDD_CPUL", "514"),
        ("VDD_SYS", "515 517"),
        ("VDD_CPUB", "543 544"),
        ("VDD_DNR", "545"),
        ("+5V", "912 913 914"),
        ("+3V3", "922 923 924"),
    ]:
        for cap in group.split():
            b.named(net, f"C{cap}.1")
            b.named("GND", f"C{cap}.2")
    # A different voltage rating, size or dielectric can lose the effective
    # capacitance needed for stability even if the nominal value matches.
    for mpn, value, refs in [
        ("CL21A226MAQNNNE", "22uF", "C323 C910 C912 C913 C914 C920 C922 C924"),
        (
            "CL10A226MO7JZNC",
            "22uF",
            "C103 C329 C330 C331 C336 C502 C503 C504 C514 C515 C516 C543 C544 C545",
        ),
        ("CL05A475KP5NRNC", "4.7uF", "C328 C517 C525 C533"),
        ("CL10A106KP8NNNC", "10uF 10V", "C310 C324 C325 C326 C327 C706"),
        ("CL10A106KO8NQNC", "10uF", "C505 C801"),
        ("CL05A475MO5NUNC", "4.7uF 16V", "C501 C553"),
        ("CL05B103KB5NNNC", "10nF", "C334 C335 C911 C987"),
        ("CL05A474KP5NNNC", "470nF", "C333"),
        ("C0603C153J3GACTU", "15nF", "C347"),
        ("0402B102K500NT", "1nF", "C343"),
        ("0402CG180J500NT", "18pF", "C28 C29 C250 C251 C342"),
        ("GRM1555C1E103JE01D", "10nF C0G", "C344"),
        (
            "CL05B104KO5NNNC",
            "100nF",
            "C121 C301 C302 C303 C332 C345 C346 C921 C923 C925 C930",
        ),
        ("GRM155R61A106ME44D", "10uF", "C304"),
        ("CL03A225MQ3CRNC", "2.2uF", "C319 C320 C321"),
        (
            "CL05A225KP5NSNC",
            "2.2uF",
            "C305 C306 C307 C308 C311 C312 C313 C314 C315 C316 C317 C526 C528 C531 C535 C551",
        ),
    ]:
        for r in refs.split():
            b.value(r, value)
            if b.parts[r].findtext("fields/field[@name='MPN']") != mpn:
                raise ValueError(f"Recheck the bias curve for {r} before substitution")


def check_hub(b):
    """Embedded host, fixed keyboard on port 2, fourth port strapped off."""
    b.named(
        "+3V3",
        "R6.1",
        "JP5.3",
        "JP4.2",
        "JP6.2",
        "C31.2",
        "U8.3",
        "R27.1",
        "R28.1",
        *(f"U3.{p}" for p in (5, 8, 9, 10, 15, 23, 29, 36)),
    )
    b.named(
        "GND",
        "U4.6",
        "U8.1",
        "C30.1",
        "C31.1",
        "R7.2",
        "JP5.1",
        "U3.11",
        "U3.37",
        "R13.2",
        "R8.2",
        "D8.1",
        "Y1.2",
        "Y1.4",
        "C28.1",
        "C29.1",
    )
    b.nc("U3.16", "U3.20")
    for terminals in [
        "U3.26 U8.2",
        "U3.27 R6.2 R7.1",
        "U3.28 R13.1 R19.2",
        "D8.2 R19.1",
        "U3.33 C28.2 R5.1 Y1.3",
        "U3.32 C29.2 R5.2 Y1.1",
        "U3.35 R8.1",
        "R3.1 R4.1 R10.1 JP5.2",
        "R3.2 U3.24 U1.21",
        "R4.2 U3.22 U1.22",
        "R10.2 U3.25",
        "U3.3 U1.32",
        "U3.4 U1.33",
        "U3.17 JP4.1",
        "U3.21 JP6.1",
        "U3.13 U4.2 R27.2",
        "U3.19 U4.3 R28.2",
    ]:
        b.link(*terminals.split(), only=True)
    b.link("U3.12", "U4.1", "R35.1", only=True)
    b.link("U3.18", "U4.4", "R36.1", only=True)
    b.named("GND", "R35.2", "R36.2")
    b.value("R35", "10k")
    b.value("R36", "10k")
    for r, v in {
        "JP5": "SolderJumper_3_Bridged12",
        "JP4": "SolderJumper_2_Bridged",
        "JP6": "SolderJumper_2_Bridged",
        "R6": "10k",
        "R7": "100K",
        "R8": "12K",
        "R13": "47k",
        "R3": "5.1K",
        "R4": "5.1K",
        "R10": "5.1K",
        "Y1": "24MHz",
        "C28": "18pF",
        "C29": "18pF",
        "U8": "TLV809EA30DBZR",
    }.items():
        b.value(r, v)
    for j, esd, bulk, pwr, dminus, dplus in [
        ("J4", "U6", "C33", "U4.8", 1, 2),
        ("J5", "U5", "C34", "U4.5", 6, 7),
    ]:
        b.named("GND", j + ".4", j + ".5", esd + ".2", bulk + ".2")
        b.link(j + ".1", esd + ".5", bulk + ".1", pwr, only=True)
        b.value(bulk, "150uF")
        b.link(f"U3.{dminus}", esd + ".3", only=True)
        b.link(f"U3.{dplus}", esd + ".1", only=True)
        b.link(j + ".2", esd + ".4", only=True)
        b.link(j + ".3", esd + ".6", only=True)


def check_radio(b):
    """Quectel FCS950R, 44 lands with four data bits and UART flow control."""
    b.value("U701", "FCS950RACMD")
    if {k for r, k in b.pins if r == "U701"} != {str(i) for i in range(1, 45)}:
        raise ValueError("Wrong FCS950R land set")
    b.nc(
        *(
            f"U701.{pin}"
            for pin in (
                4,
                5,
                8,
                10,
                11,
                21,
                23,
                24,
                25,
                26,
                27,
                28,
                29,
                30,
                32,
                35,
                37,
                38,
                39,
                40,
            )
        )
    )
    b.named("GND", *(f"U701.{pin}" for pin in (1, 3, 20, 31, 33, 36)))
    b.named("+3V3", "U701.22", "L701.1", "C705.1", "C706.1")
    b.named(
        "VCC_WIFI",
        "L701.2",
        "U701.9",
        "D702.1",
        "C703.1",
        "C704.1",
        "C707.1",
        "C708.1",
        only=True,
    )
    b.link("R720.1", "U701.2", "C701.1", only=True)
    b.link("R720.2", "C702.1", "D701.1", "J701.1", only=True)
    b.named("GND", "J701.2", "D701.2", "D702.2", *(f"C{i}.2" for i in range(701, 709)))
    for i, value in enumerate(
        ("1pF", "1pF", "22uF", "100nF", "4.7uF", "10uF 10V", "10pF", "33pF"), 701
    ):
        b.value(f"C{i}", value)
    for ref in ("R719", "R720"):
        b.value(ref, "0")
    for pin, ref in enumerate(("R713", "R714", "R710", "R721", "R711", "R712"), 14):
        b.named("+3V3", ref + ".1")
        b.link(f"U701.{pin}", ref + ".2")
        b.value(ref, "2.2k")
    for pin, ref, value in [
        (7, "R715", "10k"),
        (12, "R716", "10k"),
        (34, "R717", "10k"),
        (6, "R718", "100k"),
    ]:
        b.link(f"U701.{pin}", ref + ".1")
        b.named("GND", ref + ".2")
        b.value(ref, value)
    for ref, mpn in (
        ("U701", "FCS950RACMD"),
        ("J701", "BWSMA-KWE-Z001"),
        ("D702", "TPD1E10B06DPYR"),
        ("D701", "AXGD10402KR"),
        ("L701", "BLM18PG121SN1D"),
    ):
        if b.parts[ref].findtext("fields/field[@name='MPN']") != mpn:
            raise ValueError(f"Unexpected radio part at {ref}")
