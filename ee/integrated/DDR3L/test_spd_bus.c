/* Host-only TWI4 model for d3_spd.c. A wrong data byte, bus address or
 * command is a test failure. No physical addresses are dereferenced. */
#include "d3_spd.h"
#include <stddef.h>

#ifndef D3_TEST
#error "Compile both files with -DD3_TEST"
#endif

static struct {
    uint64_t time;
    uint32_t hz, apb, pins, pulls, pe, pk, bgr;
    unsigned writes, step, pass, stops, sent, read, wait, fail_at, flip;
    uint8_t ctrl, stat, data, clock, error, lines;
    int stalled, stall_stop, driver, restore_fault, bad_clock, bad_io;
} sim;

static struct d3_capture record;
static uint8_t image[256], expected[256];

static void reset(void) {
    sim.time = 0;
    sim.hz = 24000000;
    sim.apb = 0;
    sim.pins = 0x0ff599af;
    sim.pulls = 0x100;
    sim.pe = sim.pk = 0xffffffff;
    sim.bgr = 0x00210021; /* TWI0 and TWI5 already in use */
    sim.writes = sim.step = sim.pass = sim.stops = sim.sent = sim.read = 0;
    sim.wait = sim.fail_at = sim.flip = 0;
    sim.ctrl = sim.data = sim.clock = sim.error = 0;
    sim.stat = 0xf8;
    sim.lines = 0x3a;
    sim.stalled = sim.stall_stop = sim.driver = sim.restore_fault = sim.bad_clock = sim.bad_io =
        0;
}

uint64_t d3_ticks(void) {
    if (!sim.stalled)
        sim.time += 37;
    return sim.time;
}

uint64_t d3_hz(void) {
    return sim.hz;
}

uint32_t d3_rd(uintptr_t reg) {
    switch (reg) {
    case 0x02000034:
        return sim.pins;
    case 0x02000054:
        return sim.pulls;
    case 0x020000c4:
        return sim.pe;
    case 0x02000504:
        return sim.pk;
    case 0x02001524:
        return sim.apb;
    case 0x0200191c:
        return sim.bgr;
    }
    if (sim.bgr != 0x00310031)
        sim.bad_io = 1;
    switch (reg) {
    case 0x02503008:
        if (sim.stat != 0x50 && sim.stat != 0x58)
            sim.bad_io = 1;
        ++sim.read;
        return sim.data;
    case 0x0250300c:
        if (sim.wait) {
            --sim.wait;
            return sim.ctrl & ~8u;
        }
        return sim.ctrl;
    case 0x02503010:
        return sim.stat;
    case 0x02503014:
        return sim.bad_clock ? 0 : sim.clock;
    case 0x0250301c:
        return 0;
    case 0x02503020:
        return sim.lines;
    case 0x02503200:
        return sim.driver ? 1u : 0u;
    default:
        sim.bad_io = 1;
        return 0;
    }
}

static void transfer(uint32_t value) {
    static const uint8_t preamble[] = {0x08, 0x18, 0x28, 0x10, 0x40};
    unsigned step = sim.step++;
    unsigned cmd = step == 0 || step == 3 ? 0x6c : step == 260 ? 0x48 : 0x4c;
    if (value != cmd || step > 260 || !sim.clock)
        sim.bad_io = 1;
    if (!step)
        ++sim.pass;
    if (step < 5)
        sim.stat = preamble[step];
    else {
        sim.stat = step < 260 ? 0x50 : 0x58;
        sim.data = image[step - 5];
        if (sim.pass == 2 && step - 4 == sim.flip)
            sim.data ^= 1;
    }
    sim.ctrl = 0x48;
    sim.wait = (step & 3) + 1;
    if ((sim.pass - 1) * 261 + sim.step == sim.fail_at) {
        sim.stat = sim.error;
        if (!sim.error)
            sim.ctrl = 0x40;
    }
}

void d3_wr(uintptr_t reg, uint32_t value) {
    ++sim.writes;
    if (reg == 0x02000034) {
        if (value != 0x022599af && value != 0x0ff599af)
            sim.bad_io = 1;
        if (!(sim.restore_fault && value == 0x0ff599af))
            sim.pins = value;
        return;
    }
    if (reg == 0x0200191c) {
        if ((value & ~0x00100010u) != 0x00210021 || sim.pins != 0x022599af)
            sim.bad_io = 1;
        sim.bgr = value;
        return;
    }
    if (sim.bgr != 0x00310031 || sim.pins != 0x022599af)
        sim.bad_io = 1;
    switch (reg) {
    case 0x02503014:
        if (value != 0x71)
            sim.bad_io = 1;
        sim.clock = (uint8_t)value;
        return;
    case 0x0250301c:
        if (value)
            sim.bad_io = 1;
        return;
    case 0x02503008:
        if (!((sim.step == 1 && value == 0xa0) || (sim.step == 2 && value == 0) ||
              (sim.step == 4 && value == 0xa1)))
            sim.bad_io = 1;
        if (++sim.sent > 6)
            sim.bad_io = 1;
        return;
    case 0x0250300c:
        if (value == 0x40 && sim.ctrl == 0)
            sim.ctrl = 0x40;
        else if (value == 0x58) {
            ++sim.stops;
            sim.ctrl = sim.stall_stop ? 0x50 : 0x40;
            sim.stat = 0xf8;
            sim.step = 0;
        } else
            transfer(value);
        return;
    default:
        sim.bad_io = 1;
    }
}

static void crc(void) {
    uint16_t v = 0;
    for (unsigned i = 0; i < (image[0] == 0x92 ? 117u : 126u); ++i) {
        uint8_t byte = image[i];
        for (int bit = 7; bit >= 0; --bit) {
            int toggle = (v >> 15) ^ ((byte >> bit) & 1);
            v = (uint16_t)(v << 1);
            if (toggle)
                v ^= 0x1021;
        }
    }
    image[126] = (uint8_t)v;
    image[127] = (uint8_t)(v >> 8);
}

static void sample(unsigned ranks, unsigned mirror) {
    static const uint8_t prefix[] = {0x92, 0x12, 11, 3,   4,    0x21, 2,   1,   3,   0x11,
                                     1,    8,    10, 0,   0xfe, 0,    105, 120, 105, 48,
                                     105,  0x11, 24, 129, 32,   8,    60,  60,  1,   64};
    reset();
    for (unsigned i = 0; i < 256; ++i)
        image[i] = i < sizeof prefix ? prefix[i] : i > 64 ? (uint8_t)i : 0;
    image[7] = ranks == 1 ? 1 : 9;
    image[63] = (uint8_t)mirror;
    crc();
    for (unsigned i = 0; i < 256; ++i)
        expected[i] = image[i];
}

#define CHECK(expr)                                                                              \
    do {                                                                                         \
        if (!(expr) || sim.bad_io)                                                               \
            return __LINE__;                                                                     \
    } while (0)

static int clean(void) {
    return sim.pins == 0x0ff599af && sim.bgr == 0x00210021 && !sim.bad_io;
}

int d3_test(void) {
    sample(1, 0);
    CHECK(d3_capture_spd(NULL, 1, NULL) == D3_ARGUMENT);
    CHECK(d3_capture_spd(&record, 0, NULL) == D3_ARGUMENT);
    CHECK(d3_capture_spd(&record, 3, NULL) == D3_ARGUMENT);
    CHECK(d3_capture_spd(&record, 1, record.bytes) == D3_ARGUMENT);
    CHECK(!sim.writes);
    for (unsigned ranks = 1; ranks <= 2; ++ranks)
        for (unsigned mirror = 0; mirror < ranks; ++mirror) {
            sample(ranks, mirror);
            CHECK(d3_capture_spd(&record, ranks, NULL) == D3_CAPTURED && clean());
            CHECK(sim.stops == 2 && sim.read == 512 && sim.sent == 6 && record.offset == 256);
            reset();
            CHECK(d3_capture_spd(&record, ranks, expected) == D3_IDENTICAL && clean());
            reset();
            CHECK(d3_capture_spd(&record, 3 - ranks, expected) == D3_RANKS && clean());
            reset();
            image[0] = 0x12;
            crc();
            CHECK(d3_capture_spd(&record, ranks, NULL) == D3_CAPTURED && clean());
            reset();
            image[125] ^= 0x10;
            CHECK(d3_capture_spd(&record, ranks, NULL) == D3_CRC && clean());
        }

    for (unsigned n = 1; n <= 522; ++n) {
        sample(2, 1);
        sim.fail_at = n;
        CHECK(d3_capture_spd(&record, 2, NULL) == D3_TIMEOUT && clean());
        CHECK(record.pass == (n > 261 ? 2 : 1) && !record.stop_failed);
        reset();
        sim.fail_at = n;
        sim.error = 0x20;
        CHECK(d3_capture_spd(&record, 2, NULL) == D3_RESPONSE && clean());
        CHECK(record.got == 0x20 && sim.stops == sim.pass);
    }
    for (unsigned i = 0; i < 256; ++i) {
        sample(2, 0);
        sim.flip = i + 1;
        CHECK(d3_capture_spd(&record, 2, NULL) == D3_UNSTABLE && clean());
        CHECK(record.offset == i && record.pass == 2 && sim.read == 512);
        reset();
        expected[i] ^= 1;
        CHECK(d3_capture_spd(&record, 2, expected) == D3_OTHER_SAMPLE && clean());
        CHECK(record.offset == i);
    }

    static const struct {
        unsigned offset;
        uint8_t fault;
        enum d3_status reason;
    } rejects[] = {{2, 12, D3_TYPE},        {3, 1, D3_TYPE},        {6, 0, D3_TYPE},
                   {4, 5, D3_GEOMETRY},     {5, 0x20, D3_GEOMETRY}, {8, 11, D3_GEOMETRY},
                   {33, 0x80, D3_GEOMETRY}, {7, 3, D3_RANKS},       {63, 1, D3_RANKS},
                   {11, 9, D3_GRADE},       {14, 0xfa, D3_GRADE}};
    for (unsigned i = 0; i < sizeof rejects / sizeof rejects[0]; ++i) {
        sample(1, 0);
        image[rejects[i].offset] = rejects[i].fault;
        crc();
        CHECK(d3_capture_spd(&record, 1, NULL) == rejects[i].reason && clean());
    }
    sample(1, 0);
    sim.fail_at = 5;
    sim.error = 0x38;
    CHECK(d3_capture_spd(&record, 1, NULL) == D3_RESPONSE && !sim.stops && clean());
    reset();
    sim.stall_stop = 1;
    CHECK(d3_capture_spd(&record, 1, NULL) == D3_STOP && record.stop_failed && clean());
    reset();
    sim.stall_stop = 1;
    sim.fail_at = 3;
    CHECK(d3_capture_spd(&record, 1, NULL) == D3_TIMEOUT && record.stop_failed && clean());
    reset();
    sim.stalled = 1;
    CHECK(d3_capture_spd(&record, 1, NULL) == D3_LINES && clean());
    reset();
    sim.lines = 0x2a;
    CHECK(d3_capture_spd(&record, 1, NULL) == D3_LINES && clean());
    reset();
    sim.lines = 0x1a;
    CHECK(d3_capture_spd(&record, 1, NULL) == D3_LINES && clean());
    reset();
    sim.driver = 1;
    CHECK(d3_capture_spd(&record, 1, NULL) == D3_SETUP && clean());
    reset();
    sim.bad_clock = 1;
    CHECK(d3_capture_spd(&record, 1, NULL) == D3_SETUP && clean());
    reset();
    sim.restore_fault = 1;
    CHECK(d3_capture_spd(&record, 1, NULL) == D3_CLEANUP);
    reset();
    sim.apb = 1;
    CHECK(d3_capture_spd(&record, 1, NULL) == D3_CLOCK && !sim.writes);
    reset();
    sim.hz = 0;
    CHECK(d3_capture_spd(&record, 1, NULL) == D3_CLOCK && !sim.writes);
    reset();
    sim.bgr |= 16;
    CHECK(d3_capture_spd(&record, 1, NULL) == D3_BUSY && !sim.writes);
    reset();
    sim.pins = 0;
    CHECK(d3_capture_spd(&record, 1, NULL) == D3_BUSY && !sim.writes);
    reset();
    sim.pulls = 1u << 26;
    CHECK(d3_capture_spd(&record, 1, NULL) == D3_BUSY && !sim.writes);
    reset();
    sim.pe = 2u << 24;
    CHECK(d3_capture_spd(&record, 1, NULL) == D3_BUSY && !sim.writes);
    reset();
    sim.pk = 4u << 16;
    CHECK(d3_capture_spd(&record, 1, NULL) == D3_BUSY && !sim.writes);
    return 0;
}
#if __STDC_HOSTED__
#include <stdio.h>
int main(void) {
    int failure = d3_test();
    if (failure)
        fprintf(stderr, "TWI4 simulation failed on line %d\n", failure);
    return failure != 0;
}
#endif
