/* Blackpants D3-01. A523 User Manual v1.4 sections 2.5, 8.13 and
 * GPIO register map. The only bytes sent are A0, offset 00 and A1.
 */
#include "d3_spd.h"

#define PB_CFG1 0x02000034u
#define PB_PUL0 0x02000054u
#define PE_CFG1 0x020000c4u
#define PK_CFG1 0x02000504u
#define MUX 0x0ff00000u
#define SPD_MUX 0x02200000u
#define APB1 0x02001524u
#define TWI_BGR 0x0200191cu
#define GATE (1u << 4)
#define RUN (1u << 20)

#define TWI4 0x02503000u
#define DATA (TWI4 + 8)
#define CTRL (TWI4 + 12)
#define STAT (TWI4 + 16)
#define CLOCK (TWI4 + 20)
#define EFR (TWI4 + 28)
#define LINES (TWI4 + 32)
#define DRIVER (TWI4 + 512)
#define ENABLE 0x40u
#define START 0x20u
#define STOP 0x10u
#define FLAG 0x08u
#define ACK 0x04u
#define BOTH_HIGH 0x30u
#define IDLE 0xf8u
/* 24 MHz HOSC / 2 / (14 + 1) / 10 = 80 kHz. Equal high and low times. */
#define SCL_80K ((14u << 3) | 1u)

#ifdef D3_TEST
/* Host model supplies register I/O and a 24 MHz timebase. */
extern uint32_t d3_rd(uintptr_t reg);
extern void d3_wr(uintptr_t reg, uint32_t value);
extern uint64_t d3_ticks(void);
extern uint64_t d3_hz(void);
#else
#if !defined(__aarch64__)
#error "Use AArch64 with the physical counter accessible or build the host test"
#endif
static uint32_t d3_rd(uintptr_t reg) {
    uint32_t v = *(volatile uint32_t *)reg;
    __asm__ volatile("dsb sy" ::: "memory");
    return v;
}
static void d3_wr(uintptr_t reg, uint32_t value) {
    *(volatile uint32_t *)reg = value;
    __asm__ volatile("dsb sy" ::: "memory");
}
static uint64_t d3_ticks(void) {
    uint64_t v;
    __asm__ volatile("isb\n\tmrs %0, cntpct_el0" : "=r"(v)::"memory");
    return v;
}
static uint64_t d3_hz(void) {
    uint64_t v;
    __asm__ volatile("mrs %0, cntfrq_el0" : "=r"(v));
    return v;
}
#endif

/* A stopped timebase also fails closed. */
static int wait_for(uintptr_t reg, uint32_t mask, uint32_t target) {
    uint64_t now = d3_ticks();
    for (unsigned tries = 0; tries < 100000; ++tries) {
        if ((d3_rd(reg) & mask) == target)
            return 1;
        if (d3_ticks() - now >= 24000u) /* 1 ms for each individual byte */
            break;
    }
    return 0;
}

static int idle_bus(void) {
    /* No forced line control, both wires high, at least 5 us bus free. */
    uint64_t now = d3_ticks();
    for (unsigned tries = 0; tries < 4096; ++tries) {
        if ((d3_rd(LINES) & 0x35u) != BOTH_HIGH || d3_rd(STAT) != IDLE)
            return 0;
        if (d3_ticks() - now >= 120u)
            return 1;
    }
    return 0;
}

static enum d3_status advance(struct d3_capture *r, uint32_t command, uint8_t state) {
    r->want = state;
    d3_wr(CTRL, ENABLE | FLAG | command);
    int done = wait_for(CTRL, FLAG, FLAG);
    r->got = (uint8_t)d3_rd(STAT);
    if (!done)
        return D3_TIMEOUT;
    return r->got == state ? D3_CAPTURED : D3_RESPONSE;
}

static enum d3_status receive(struct d3_capture *r) {
    /* Offset-only write, repeated START, then a 256-byte sequential read. */
    enum d3_status status = advance(r, START | ACK, 0x08);
    if (status != D3_CAPTURED)
        return status;
    d3_wr(DATA, 0xa0);
    status = advance(r, ACK, 0x18);
    if (status != D3_CAPTURED)
        return status;
    d3_wr(DATA, 0);
    status = advance(r, ACK, 0x28);
    if (status != D3_CAPTURED)
        return status;
    status = advance(r, START | ACK, 0x10);
    if (status != D3_CAPTURED)
        return status;
    d3_wr(DATA, 0xa1);
    status = advance(r, ACK, 0x40);
    if (status != D3_CAPTURED)
        return status;
    /* Always NACK the last byte, even if the two samples differ. */
    unsigned difference = sizeof r->bytes;
    uint8_t observed = 0;
    for (; r->offset < sizeof r->bytes; ++r->offset) {
        int last = r->offset == sizeof r->bytes - 1;
        status = advance(r, last ? 0 : ACK, last ? 0x58 : 0x50);
        if (status != D3_CAPTURED)
            return status;
        uint8_t data = (uint8_t)d3_rd(DATA);
        if (r->pass == 1)
            r->bytes[r->offset] = data;
        else if (difference == sizeof r->bytes && r->bytes[r->offset] != data) {
            difference = r->offset;
            observed = data;
        }
    }
    if (difference < sizeof r->bytes) {
        r->want = r->bytes[difference];
        r->got = observed;
        r->offset = (uint16_t)difference;
        return D3_UNSTABLE;
    }
    return D3_CAPTURED;
}

static enum d3_status acquire(struct d3_capture *r) {
    if ((d3_rd(PB_CFG1) & MUX) != SPD_MUX || (d3_rd(TWI_BGR) & (RUN | GATE)) != (RUN | GATE))
        return D3_SETUP;
    d3_wr(CLOCK, SCL_80K);
    d3_wr(EFR, 0);
    if (d3_rd(CLOCK) != SCL_80K || d3_rd(EFR) != 0 || (d3_rd(DRIVER) & 1u))
        return D3_SETUP;
    d3_wr(CTRL, ENABLE);
    for (unsigned i = 1; i <= 2; ++i) {
        r->pass = (uint8_t)i;
        r->offset = 0;
        if (!idle_bus() || (d3_rd(CTRL) & 0xf8u) != ENABLE)
            return D3_LINES;
        enum d3_status status = receive(r);
        /* Never try to recover the bus by clocking GPIOs or forcing a STOP
         * after loss of arbitration. This port must have one master. */
        if ((status == D3_RESPONSE || status == D3_TIMEOUT) &&
            (r->got == 0x38 || r->got == 0x68 || r->got == 0x78 || r->got == 0xb0))
            return status;
        d3_wr(CTRL, ENABLE | FLAG | STOP);
        if (!wait_for(CTRL, STOP | FLAG, 0) || !wait_for(STAT, 0xffu, IDLE) || !idle_bus()) {
            r->stop_failed = 1;
            if (status == D3_CAPTURED)
                return D3_STOP;
        }
        if (status != D3_CAPTURED)
            return status;
    }
    return D3_CAPTURED;
}

static enum d3_status screen(struct d3_capture *r, unsigned expect, const uint8_t *reviewed) {
    const uint8_t *b = r->bytes;
    unsigned end = b[0] & 0x80 ? 117 : 126;
    unsigned crc = 0;
    for (unsigned i = 0; i < end; ++i) {
        crc ^= (unsigned)b[i] << 8;
        for (unsigned k = 0; k < 8; ++k)
            crc = ((crc << 1) ^ (crc & 0x8000 ? 0x1021u : 0u)) & 0xffffu;
    }
    if (crc != (b[126] | ((unsigned)b[127] << 8)))
        return D3_CRC;
    if ((b[0] & 0x7f) < 0x11 || (b[0] & 0x7f) > 0x13 || b[1] >> 4 != 1 || b[2] != 11 ||
        b[3] != 3 || (b[6] & 0xfa) != 2)
        return D3_TYPE;
    if (b[4] != 4 || b[5] != 0x21 || b[8] != 3 || (b[33] & 0x80) || (b[60] & 31) > 15 ||
        (b[61] & 15) > 1 || (b[61] >> 4) > 1)
        return D3_GEOMETRY;
    if (b[7] != (expect == 1 ? 1 : 9) || b[63] >= expect)
        return D3_RANKS;
    /* Common 125 ps MTB, tCK minimum 1.25 ns and CL6 + CL11 advertised.
     * The complete timing check is done offline in spd.py. */
    if (b[10] != 1 || b[11] != 8 || b[12] != 10 || b[34] != 0 || (b[14] & 0x84u) != 0x84u ||
        (b[15] & 0x80u))
        return D3_GRADE;
    if (!reviewed)
        return D3_CAPTURED;
    for (unsigned i = 0; i < sizeof r->bytes; ++i)
        if (reviewed[i] != b[i]) {
            r->offset = (uint16_t)i;
            r->want = reviewed[i];
            r->got = b[i];
            return D3_OTHER_SAMPLE;
        }
    return D3_IDENTICAL;
}

enum d3_status d3_capture_spd(struct d3_capture *r, unsigned expect, const uint8_t *reviewed) {
    if (!r || (expect != 1 && expect != 2) ||
        (reviewed && ((uintptr_t)reviewed - (uintptr_t)r < sizeof *r ||
                      (uintptr_t)r - (uintptr_t)reviewed < sizeof r->bytes)))
        return D3_ARGUMENT;
    r->offset = 0;
    r->pass = r->stop_failed = r->got = r->want = 0;
    if ((d3_rd(APB1) & 0x0700001fu) || d3_hz() != 24000000u)
        return D3_CLOCK;
    uint32_t pins = d3_rd(PB_CFG1), bus = d3_rd(TWI_BGR);
    uint32_t pe = d3_rd(PE_CFG1), pk = d3_rd(PK_CFG1);
    if ((pins & MUX) != MUX || (d3_rd(PB_PUL0) & 0x3c000000u) || (bus & (RUN | GATE)) ||
        ((pe >> 20) & 15) == 2 || ((pe >> 24) & 15) == 2 || ((pk >> 16) & 15) == 4 ||
        ((pk >> 20) & 15) == 4)
        return D3_BUSY;
    d3_wr(PB_CFG1, (pins & ~MUX) | SPD_MUX);
    d3_wr(TWI_BGR, bus | RUN);
    d3_wr(TWI_BGR, bus | RUN | GATE);
    enum d3_status status = acquire(r);
    d3_wr(TWI_BGR, bus | RUN);
    d3_wr(TWI_BGR, bus);
    d3_wr(PB_CFG1, pins);
    if (d3_rd(PB_CFG1) != pins || d3_rd(TWI_BGR) != bus)
        return D3_CLEANUP;
    return status == D3_CAPTURED ? screen(r, expect, reviewed) : status;
}
