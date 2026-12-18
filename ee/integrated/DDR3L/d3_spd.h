/* Blackpants D3-01. Bench capture from the SO-DIMM SPD at 0x50.
 * Run from SRAM with exclusive access to PB13/PB14, APB1 and TWI4.
 * No DRAM, clock PLL, PMIC or EEPROM programming. See README.md.
 */
#ifndef BLACKPANTS_D3_SPD_H
#define BLACKPANTS_D3_SPD_H

#include <stddef.h>
#include <stdint.h>

enum d3_status {
    D3_CAPTURED, /* Repeated, CRC-checked sample. Review with spd.py. */
    D3_ARGUMENT,
    D3_CLOCK,
    D3_BUSY,
    D3_SETUP,
    D3_LINES,
    D3_TIMEOUT,
    D3_RESPONSE,
    D3_STOP,
    D3_UNSTABLE,
    D3_CRC,
    D3_TYPE,
    D3_GEOMETRY,
    D3_RANKS,
    D3_GRADE,
    D3_OTHER_SAMPLE,
    D3_IDENTICAL, /* Review sample matches. Does not authorize DRAM use. */
    D3_CLEANUP
};

struct d3_capture {
    uint8_t bytes[256];
    uint16_t offset;     /* 256 after a full read, otherwise first failing byte */
    uint8_t pass;        /* 1 or 2 */
    uint8_t want, got;   /* TWI states on response errors, data on mismatch */
    uint8_t stop_failed; /* Preserve the original failure as well. */
};

/* Set reviewed to NULL for initial acquisition. Otherwise pass a separate
 * complete 256-byte sample checked with spd.py and the actual assembly.
 * expect is 1 or 2. A two-rank build must have both clock branches fitted.
 * Line power and external conditions must be checked before calling.
 */
enum d3_status d3_capture_spd(struct d3_capture *record, unsigned expect,
                              const uint8_t *reviewed);

#endif
