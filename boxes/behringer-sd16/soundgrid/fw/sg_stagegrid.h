/* Copyright (c) 2026 Rieger Gergő and the OpenStagebox contributors */
/* The gateways of the DSPro StageGrid 4000 v2 (identity.h), the identity of a box with 32 inputs, for the control plane (sg.c). LV1 sends gain and 48 V through them and reads the
 * meters. The numbers are facts from the SoundFlex project, in our words; its code is under another licence and none of it is here. */
#ifndef SG_STAGEGRID_H
#define SG_STAGEGRID_H
#include "sg.h"

/* Carried by clock.property like those of the IONIC. 59: a frame of pairs (marker, byte), of any length: 03 head, 02 command, 02 d0 ... 02 checksum, the 8-bit sum of the bytes before
 * it. The host gets its frame back, but for the version. 60: sub-command 1 protocol version (prop_value), 6 a table of clock sources, returned unchanged, 4 the meters. */
#define STAGEGRID_MICRO_PROP  59
#define STAGEGRID_FPGA_PROP   60
#define STAGEGRID_METER_SUB   4
enum {
    STAGEGRID_GAIN    = 0x01,            /* head: number of pairs; pairs (channel from 0, gain in dB, signed, -4 to 60) */
    STAGEGRID_48V     = 0x02,            /* the same with 0 or 1 */
    STAGEGRID_VERSION = 0x8a,            /* answered with four bytes; the host wants 1 in the highest */
    /* 8, 9, 10: level and hold time of the clip lamps, clock of the AES sockets. Nothing of that is here: returned, no effect. */
};

/* Answers in place the frame of `len` bytes at `d` and applies its gains and 48 V. Returns the length of the answer. */
unsigned sg_stagegrid_frame(uint8_t *d, unsigned len);
/* Writes the meters at `d`: the 16 bytes at `ask` (first input, how many, first output, how many), then a peak for each. Returns their length. */
unsigned sg_stagegrid_meters(uint8_t *d, const uint8_t *ask);
/* Writes at `b` what this device adds to clock.get_status: a count and pairs of number and value. Returns the end of it. */
uint8_t *sg_stagegrid_state(uint8_t *b);

#endif
