/* Blackpants D3-02. Read-only preflight for a current-limited bench.
 *
 * Use AFTER board-specific initialization, before enabling additional cores,
 * and on resume. Hold PD21, PB7 and PB8 low. Keep both display rails off.
 * Never drive an output from this result.
 * No register snapshot proves actual voltages, charger safety or timing.
 * See power.md for the profile, assumptions and required independent checks.
 */
#ifndef BLACKPANTS_D3_PMIC_READBACK_H
#define BLACKPANTS_D3_PMIC_READBACK_H

#include <stdint.h>

/* Read one fresh byte at a 7-bit address, or return a negative bus error. */
typedef int (*bp_read_byte)(void *bus, uint8_t address, uint8_t reg);

enum bp_test {
    BP_BOOT, /* Auxiliary load disconnected */
    BP_AUX_LOAD_PREFLIGHT /* Emulators only. Does not enable the load. */
};

enum bp_power_status {
    BP_MATCH,
    BP_INVALID,
    BP_READ_ERROR,
    BP_CHARGE_MODE,
    BP_PHASE_MODE,
    BP_REGULATION_MODE,
    BP_START_SOURCE,
    BP_ENABLE,
    BP_SETPOINT,
    BP_MONITOR,
    BP_FAULT,
    BP_TYPE_C,
    BP_INPUT_LIMIT,
    BP_SUPPLY_STATE,
    BP_ADC_DISABLED,
    BP_ADC_FORMAT
};

struct bp_result {
    enum bp_power_status status;
    uint8_t address;
    uint8_t reg;
    int value; /* Full value of first mismatch or bus error */
};

/* Optional VSYS telemetry. See AXP717C V1.1 sections 6.11 and 6.14.2.
 * The caller must enable the ADC in advance, allow it to settle and
 * serialize access to the PMIC. No conversion-ready flag or time stamp
 * is available here. The code is in nominal mV. Do not use as a trip. */
static inline struct bp_result bp_read_vsys(bp_read_byte read_byte, void *bus,
                                           unsigned *millivolts) {
    static const uint8_t sequence[] = {0xc0, 0xc8, 0xc9, 0xc0};
    struct bp_result result = {BP_INVALID, 0, 0, 0};
    unsigned sample = 0;
    if (!millivolts)
        return result;
    *millivolts = 0;
    if (!read_byte)
        return result;
    result.address = 0x34;
    for (unsigned i = 0; i < sizeof sequence / sizeof sequence[0]; ++i) {
        result.reg = sequence[i];
        result.value = read_byte(bus, result.address, result.reg);
        if (result.value < 0 || result.value > 255) {
            result.status = BP_READ_ERROR;
            return result;
        }
        unsigned code = (unsigned)result.value;
        if (result.reg == 0xc0) {
            if (!(code & 8)) {
                result.status = BP_ADC_DISABLED;
                return result;
            }
        } else if (result.reg == 0xc8) {
            if (code & 0xc0) {
                result.status = BP_ADC_FORMAT;
                return result;
            }
            sample = code << 8;
        } else {
            sample |= code;
        }
    }
    *millivolts = sample;
    return (struct bp_result){BP_MATCH, 0, 0, 0};
}

struct bp_rule {
    uint8_t reg, mask, low, high;
    uint8_t status;
};

/* Register fields from the X-Powers AXP717C and AXP323 V1.1 tables.
 * AXP717C 0x19 bit 1 controls charging. Register 0x18 resets the gauge.
 * For 0x17, use the register table (50 mA steps) and verify on the bench.
 */
static inline struct bp_result bp_check_power(bp_read_byte read_byte, void *bus,
                                              unsigned axp323, unsigned limit_ma,
                                              enum bp_test test) {
    static const struct bp_rule primary[] = {
        {0x19, 0x1a, 0, 0, BP_CHARGE_MODE}, /* No boost, backup or main charger */
        {0x08, 0x3f, 0, 0, BP_FAULT}, /* Sticky. Do not clear here. */
        {0x0b, 0x18, 8, 8, BP_TYPE_C}, /* CC on, BC1.2 off */
        {0xe1, 0x20, 0, 0, BP_TYPE_C},
        {0xe3, 0x03, 1, 1, BP_TYPE_C}, /* Sink only */
        {0x15, 7, 5, 7, BP_SETPOINT}, /* External supply SYS_MIN 3.5..3.7 V */
        {0x21, 0xf8, 0, 0, BP_FAULT}, /* Previous shutdown, preserve evidence */
        {0x22, 8, 8, 8, BP_MONITOR}, /* LDO overcurrent shutdown */
        {0x23, 0x17, 0x17, 0x17, BP_MONITOR}, /* DCDC OV/UV shutdown */
        {0x24, 0x76, 0x76, 0x76, BP_MONITOR}, /* VOFF 3.3 V, check PWROK, reset first */
        {0x27, 8, 0, 0, BP_MONITOR}, /* No restart loop on AP_RESET_N */
        {0x80, 7, 7, 7, BP_ENABLE},
        {0x81, 0x1c, 0x1c, 0x1c, BP_REGULATION_MODE}, /* Bench PWM accuracy */
        {0x90, 0xff, 0x2c, 0x2c, BP_ENABLE}, /* ALDO3/4, BLDO2 */
        {0x91, 0x1f, 0x15, 0x15, BP_ENABLE}, /* CLDO1/3, CPUSLDO. Panel still off. */
        /* Conservative low-speed profile with static setpoint headroom.
         * Output accuracy still depends on load, mode, ground and layout. */
        {0x83, 0x7f, 44, 70, BP_SETPOINT}, /* VDD_CPUL 940..1200 mV */
        {0x84, 0x7f, 44, 45, BP_SETPOINT}, /* VDD_SYS   940..950 mV */
        {0x85, 0x7f, 70, 85, BP_SETPOINT}, /* DCDC3_AUX 1200..1500 mV */
        {0x95, 0x1f, 28, 28, BP_SETPOINT}, /* VCC_PL, USB */
        {0x96, 0x1f, 13, 13, BP_SETPOINT}, /* AVCC */
        {0x98, 0x1f, 13, 13, BP_SETPOINT}, /* VCC_PM_1V8 */
        {0x9b, 0x1f, 13, 13, BP_SETPOINT}, /* VCC_1V8 */
        {0x9c, 0x1f, 13, 13, BP_SETPOINT}, /* CLDO2, J801.22 logic at 1.8 V */
        {0x9d, 0x1f, 28, 28, BP_SETPOINT}, /* VCC_3V3 */
        {0x9e, 0x1f, 28, 28, BP_SETPOINT}, /* CLDO4, J801.23 panel at 3.3 V */
        {0x9f, 0x1f, 9, 9, BP_SETPOINT}, /* VDD_CPUS 950 mV */
    };
    static const struct bp_rule secondary[] = {
        {0x22, 2, 2, 2, BP_PHASE_MODE}, /* Both coils feed VDD_CPUB */
        {0x00, 0x1c, 0x10, 0x10, BP_START_SOURCE}, /* EN pin boot, no key or IRQ */
        {0x10, 7, 7, 7, BP_ENABLE},
        {0x12, 0xe0, 0xe0, 0xe0, BP_REGULATION_MODE}, /* FCCM on all three */
        {0x1a, 0x30, 0x20, 0x20, BP_MONITOR},
        {0x1d, 0x0f, 0x0f, 0x0f, BP_MONITOR},
        {0x21, 0x0d, 0, 0, BP_FAULT},
        {0x13, 0x7f, 44, 70, BP_SETPOINT}, /* VDD_CPUB 940..1200 mV */
        {0x14, 0x7f, 44, 70, BP_SETPOINT}, /* Check matching phase defaults */
        {0x15, 0x7f, 44, 55, BP_SETPOINT}, /* VDD_DNR 940..1050 mV */
    };
    const unsigned main_address = 0x34;
    struct bp_result result = {BP_INVALID, 0, 0, 0};
    unsigned phase1 = 0;
    if (!read_byte || (axp323 != 0x36 && axp323 != 0x37) || limit_ma < 100 || limit_ma > 3000 ||
        (test != BP_BOOT && test != BP_AUX_LOAD_PREFLIGHT))
        return result;
    for (unsigned dev = 0; dev < 2; ++dev) {
        const struct bp_rule *rules = dev ? secondary : primary;
        unsigned count =
            dev ? sizeof secondary / sizeof secondary[0] : sizeof primary / sizeof primary[0];
        result.address = (uint8_t)(dev ? axp323 : main_address);
        for (unsigned i = 0; i < count; ++i) {
            const struct bp_rule *r = &rules[i];
            result.reg = r->reg;
            result.value = read_byte(bus, result.address, r->reg);
            if (result.value < 0 || result.value > 255) {
                result.status = BP_READ_ERROR;
                return result;
            }
            unsigned code = (unsigned)result.value & r->mask;
            if (code < r->low || code > r->high) {
                result.status = (enum bp_power_status)r->status;
                return result;
            }
            if (dev && r->reg == 0x13)
                phase1 = code;
            if (dev && r->reg == 0x14 && code != phase1) {
                result.status = BP_PHASE_MODE;
                return result;
            }
        }
    }

    /* Resample controls after the static registers. CC current indication
     * is a ceiling. The caller must provide a separate, qualified budget. */
    const uint8_t final_regs[] = {0x22, 0x91, 0x19, 0x01, 0x00, 0x17, 0xe7};
    unsigned input_ma = 0, good = 0;
    for (unsigned i = 0; i < sizeof final_regs / sizeof final_regs[0]; ++i) {
        result.reg = final_regs[i];
        result.address = (uint8_t)(i == 0 ? axp323 : main_address);
        result.value = read_byte(bus, result.address, result.reg);
        if (result.value < 0 || result.value > 255) {
            result.status = BP_READ_ERROR;
            return result;
        }
        unsigned v = (unsigned)result.value;
        result.status = BP_MATCH;
        switch (result.reg) {
        case 0x22:
            if (!(v & 2))
                result.status = BP_PHASE_MODE;
            break;
        case 0x91:
            if ((v & 0x1f) != 0x15)
                result.status = BP_ENABLE;
            break;
        case 0x19:
            if (v & 0x1a)
                result.status = BP_CHARGE_MODE;
            break;
        case 0x01:
            /* No charge current, status done or idle, PMIC running. */
            if ((v & 0x20) || (v & 6) != 4)
                result.status = BP_CHARGE_MODE;
            else if ((v & 0x18) != 0x10)
                result.status = BP_SUPPLY_STATE;
            break;
        case 0x00:
            good = v & 0x20;
            if ((v & 7) || (test == BP_AUX_LOAD_PREFLIGHT && !good))
                result.status = BP_SUPPLY_STATE;
            break;
        case 0x17:
            input_ma = 100 + 50 * (v & 63);
            if (input_ma > limit_ma || (test == BP_AUX_LOAD_PREFLIGHT && input_ma > 1000))
                result.status = BP_INPUT_LIMIT;
            break;
        case 0xe7: {
            unsigned state = v & 15, power = (v >> 4) & 3;
            if (good) {
                if (state != 3 || !power || (test == BP_AUX_LOAD_PREFLIGHT && power != 3))
                    result.status = BP_TYPE_C;
                else if ((power == 1 && input_ma > 100) || (power == 2 && input_ma > 1500))
                    result.status = BP_INPUT_LIMIT;
            } else if (state != 1 || power != 0 || input_ma > 100) {
                result.status = BP_TYPE_C;
            }
            break;
        }
        }
        if (result.status != BP_MATCH)
            return result;
    }
    return (struct bp_result){BP_MATCH, 0, 0, 0};
}
#endif
