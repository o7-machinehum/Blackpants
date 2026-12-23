/* Synthetic register reads only. These arrays are not programming sequences. */
#include "pmic_readback.h"

#define CHECK(test)                                                                            \
    do {                                                                                       \
        if (!(test))                                                                           \
            return __LINE__;                                                                   \
    } while (0)

struct simulation {
    int primary[256], secondary[256];
    unsigned address, reads, override_at;
    int substitute;
};

static struct simulation s;

static int read_mock(void *arg, uint8_t a, uint8_t r) {
    struct simulation *model = arg;
    if (++model->reads == model->override_at)
        return model->substitute;
    if (a == 0x34)
        return model->primary[r];
    if (a == model->address)
        return model->secondary[r];
    return -1;
}

static struct bp_result run(unsigned limit, enum bp_test stage) {
    s.reads = 0;
    return bp_check_power(read_mock, &s, s.address, limit, stage);
}

static int exercise(void) {
    int *p = s.primary, *q = s.secondary;
    s.address = 0x36;
    p[0x00] = 0x20;
    p[0x01] = 0x15;
    p[0x0b] = 0x08;
    p[0x15] = 5;
    p[0x17] = 18;
    p[0x22] = 0x08;
    p[0x23] = 0x17;
    p[0x24] = 0x76;
    p[0x80] = 7;
    p[0x81] = 0x1c;
    p[0x83] = p[0x84] = 45;
    p[0x85] = 70;
    p[0x90] = 0x2c;
    p[0x91] = 0x15;
    p[0x95] = p[0x9d] = 28;
    p[0x96] = p[0x98] = p[0x9b] = 13;
    p[0x9c] = 13;
    p[0x9e] = 28;
    p[0x9f] = 9;
    p[0xe3] = 0x11;
    p[0xe7] = 0x33;
    q[0x00] = 0x10;
    q[0x10] = 7;
    q[0x12] = 0xe0;
    q[0x13] = q[0x14] = q[0x15] = 45;
    q[0x1a] = 0x20;
    q[0x1d] = 0x1f;
    q[0x22] = 2;
    CHECK(run(1000, BP_BOOT).status == BP_MATCH);
    CHECK(run(1000, BP_AUX_LOAD_PREFLIGHT).status == BP_MATCH);
    unsigned reads = s.reads;
    CHECK(reads == 43);
    CHECK(bp_check_power(0, 0, 0x36, 100, BP_BOOT).status == BP_INVALID);
    CHECK(bp_check_power(read_mock, &s, 0x37, 1000, BP_BOOT).status == BP_READ_ERROR);
    s.address = 0x34;
    CHECK(run(1000, BP_BOOT).status == BP_INVALID);
    s.address = 0x37;
    CHECK(run(1000, BP_BOOT).status == BP_MATCH);
    CHECK(run(0, BP_BOOT).status == BP_INVALID);
    CHECK(run(3001, BP_BOOT).status == BP_INVALID);
    CHECK(run(1000, (enum bp_test)2).status == BP_INVALID);
    for (unsigned i = 1; i <= reads; ++i) {
        s.override_at = i;
        s.substitute = -5;
        struct bp_result r = run(1000, BP_BOOT);
        CHECK(r.status == BP_READ_ERROR && r.value == -5 && s.reads == i);
        s.substitute = 256;
        CHECK(run(1000, BP_AUX_LOAD_PREFLIGHT).status == BP_READ_ERROR);
    }
    /* Control register changed between first check and last sample. */
    s.override_at = reads - 6;
    s.substitute = 0;
    CHECK(run(1000, BP_BOOT).status == BP_PHASE_MODE);
    s.override_at++;
    s.substitute = 0x17;
    CHECK(run(1000, BP_BOOT).status == BP_ENABLE);
    s.substitute = 0x1d;
    CHECK(run(1000, BP_AUX_LOAD_PREFLIGHT).status == BP_ENABLE);
    s.override_at++;
    s.substitute = 2;
    CHECK(run(1000, BP_BOOT).status == BP_CHARGE_MODE);
    s.override_at = 0;
    static const struct {
        unsigned secondary, reg, value;
        enum bp_power_status err;
    } failures[] = {
        {1, 0x00, 0, BP_START_SOURCE},
        {1, 0x00, 0x14, BP_START_SOURCE},
        {1, 0x12, 0xc0, BP_REGULATION_MODE},
        {1, 0x12, 0x60, BP_REGULATION_MODE},
        {1, 0x12, 0xa0, BP_REGULATION_MODE},
        {0, 0x81, 0x18, BP_REGULATION_MODE},
        {0, 0x81, 0x14, BP_REGULATION_MODE},
        {0, 0x81, 0x0c, BP_REGULATION_MODE},
        {0, 0x21, 8, BP_FAULT},
        {0, 0x21, 0x80, BP_FAULT},
        {0, 0x22, 0, BP_MONITOR},
        {0, 0x24, 0x74, BP_MONITOR},
        {0, 0x00, 0x24, BP_SUPPLY_STATE},
        {0, 0x84, 43, BP_SETPOINT},
        {0, 0x84, 46, BP_SETPOINT},
        {0, 0x85, 69, BP_SETPOINT},
        {1, 0x15, 56, BP_SETPOINT},
        {1, 0x13, 43, BP_SETPOINT},
        {1, 0x22, 0, BP_PHASE_MODE},
        {1, 0x14, 44, BP_PHASE_MODE},
        {1, 0x10, 5, BP_ENABLE},
        {1, 0x15, 57, BP_SETPOINT},
        {1, 0x1a, 0x30, BP_MONITOR},
        {1, 0x1d, 0x0b, BP_MONITOR},
        {1, 0x21, 4, BP_FAULT},
        {0, 0x08, 0x10, BP_FAULT},
        {0, 0x19, 2, BP_CHARGE_MODE},
        {0, 0x19, 8, BP_CHARGE_MODE},
        {0, 0x19, 16, BP_CHARGE_MODE},
        {0, 0x0b, 0x18, BP_TYPE_C},
        {0, 0x0b, 0, BP_TYPE_C},
        {0, 0x15, 4, BP_SETPOINT},
        {0, 0x23, 7, BP_MONITOR},
        {0, 0x24, 0x64, BP_MONITOR},
        {0, 0x27, 8, BP_MONITOR},
        {0, 0x80, 3, BP_ENABLE},
        {0, 0x90, 0x0c, BP_ENABLE},
        {0, 0x91, 5, BP_ENABLE},
        {0, 0x91, 0x17, BP_ENABLE}, /* Logic enabled early */
        {0, 0x91, 0x1d, BP_ENABLE}, /* Panel enabled early */
        {0, 0x91, 0x1f, BP_ENABLE},
        {0, 0x83, 40, BP_SETPOINT},
        {0, 0x84, 47, BP_SETPOINT},
        {0, 0x85, 86, BP_SETPOINT},
        {0, 0x95, 13, BP_SETPOINT},
        {0, 0x96, 28, BP_SETPOINT},
        {0, 0x98, 28, BP_SETPOINT},
        {0, 0x9b, 28, BP_SETPOINT},
        {0, 0x9c, 28, BP_SETPOINT}, /* 3.3 V would overdrive the logic rail */
        {0, 0x9d, 13, BP_SETPOINT},
        {0, 0x9e, 25, BP_SETPOINT}, /* Obsolete single-rail setting */
        {0, 0x9e, 23, BP_SETPOINT},
        {0, 0x9f, 8, BP_SETPOINT},
        {0, 0xe1, 0x20, BP_TYPE_C},
        {0, 0xe3, 3, BP_TYPE_C},
        {0, 0xe7, 0x36, BP_TYPE_C},
        {0, 0x01, 0x13, BP_CHARGE_MODE},
        {0, 0x01, 0x35, BP_CHARGE_MODE},
        {0, 0x01, 0x1d, BP_SUPPLY_STATE},
        {0, 0x00, 0x22, BP_SUPPLY_STATE},
    };
    for (unsigned i = 0; i < sizeof failures / sizeof failures[0]; ++i) {
        unsigned reg = failures[i].reg;
        int *v = failures[i].secondary ? q : p;
        int saved = v[reg];
        v[reg] = (int)failures[i].value;
        struct bp_result r = run(1000, BP_BOOT);
        CHECK(r.status == failures[i].err && r.reg == reg && r.value == v[reg]);
        CHECK(r.address == (failures[i].secondary ? 0x37 : 0x34));
        v[reg] = saved;
    }
    /* Check every pair of panel voltage codes, including reserved values. */
    for (int logic = 0; logic < 32; ++logic) {
        for (int panel = 0; panel < 32; ++panel) {
            p[0x9c] = logic;
            p[0x9e] = panel;
            int ok = logic == 13 && panel == 28;
            CHECK((run(1000, BP_BOOT).status == BP_MATCH) == ok);
            CHECK((run(1000, BP_AUX_LOAD_PREFLIGHT).status == BP_MATCH) == ok);
        }
    }
    p[0x9c] = 13;
    p[0x9e] = 28;

    /* Check every Type-C indication and every input limit. */
    for (int cc = 0; cc < 64; ++cc) {
        p[0xe7] = cc;
        for (int limit = 0; limit < 64; ++limit) {
            p[0x17] = limit;
            int ceiling = cc == 0x13 ? 0 : cc == 0x23 ? 28 : cc == 0x33 ? 58 : -1;
            CHECK((run(3000, BP_BOOT).status == BP_MATCH) == (limit <= ceiling));
            CHECK((run(3000, BP_AUX_LOAD_PREFLIGHT).status == BP_MATCH) ==
                  (cc == 0x33 && limit <= 18));
        }
    }
    p[0xe7] = 0x33;
    p[0x17] = 18;
    CHECK(run(999, BP_BOOT).status == BP_INPUT_LIMIT);
    p[0x00] = 0;
    p[0x01] = 0x55;
    p[0xe7] = 1;
    p[0x17] = 0;
    CHECK(run(100, BP_BOOT).status == BP_MATCH);
    CHECK(run(100, BP_AUX_LOAD_PREFLIGHT).status == BP_SUPPLY_STATE);
    p[0x17] = 1;
    CHECK(run(1000, BP_BOOT).status == BP_TYPE_C);
    return 0;
}

static int sample_byte(void *arg, uint8_t addr, uint8_t reg) {
    static const unsigned sequence[] = {0xc0, 0xc8, 0xc9, 0xc0};
    if (arg != &s || addr != 0x34 || s.reads >= 4 || reg != sequence[s.reads])
        return -200;
    return read_mock(arg, addr, reg);
}

static int adc(void) {
    unsigned mv = 4000;
    CHECK(bp_read_vsys(sample_byte, &s, 0).status == BP_INVALID);
    CHECK(bp_read_vsys(0, &s, &mv).status == BP_INVALID && !mv);
    s.primary[0xc0] = 0x88;
    s.override_at = 0;
    for (int raw = 0; raw < 16384; ++raw) {
        s.primary[0xc8] = raw >> 8;
        s.primary[0xc9] = raw & 255;
        s.reads = 0;
        CHECK(bp_read_vsys(sample_byte, &s, &mv).status == BP_MATCH);
        CHECK(s.reads == 4 && mv == (unsigned)raw);
    }
    for (unsigned i = 1; i <= 4; ++i) {
        s.override_at = i;
        for (int bad = -1; bad <= 256; bad += 257) {
            s.substitute = bad;
            s.reads = 0;
            mv = 3800;
            struct bp_result r = bp_read_vsys(sample_byte, &s, &mv);
            CHECK(r.status == BP_READ_ERROR && r.value == bad && s.reads == i && !mv);
        }
        if (i != 3) {
            s.substitute = 0x40;
            s.reads = 0;
            mv = 3800;
            struct bp_result r = bp_read_vsys(sample_byte, &s, &mv);
            CHECK(r.status == (i == 2 ? BP_ADC_FORMAT : BP_ADC_DISABLED));
            CHECK(!mv && r.reg == (i == 2 ? 0xc8 : 0xc0) && s.reads == i);
        }
    }
    return 0;
}

int main(void) {
    int failure = exercise();
    return failure ? failure : adc();
}
