/* Copyright (c) 2026 Rieger Gergő and the OpenStagebox contributors */
/* What the gateware lets this image see of the board, read only: five words in the place of the audio block, which it does not have (NO_AUDIO in boxes/behringer-sd16/aoip/rtl/top.v). */
#ifndef LOOK_H
#define LOOK_H
#include "hal.h"

#define R_CHIP_ID(side) REG(0x80 + 8 * (side))    /* of the network chip of a port: 31:16 its register 3, 15:0 its register 2 */
#define R_CHIP_AT(side) REG(0x84 + 8 * (side))    /* where it was found: slot 6 of mdio_poll, chip_address() */
#define R_BUS           REG(0x90)                 /* 16:8 values that the original controller has written into register 0x0B: a bit each for 0 to 7, bit 16 any other;
                                                     7:0 clock edges of its last selection with that register at 1, the length of the preamp chain, 255 at most */

#define NO_CHIP 0xffu
/* The address in slot 6, or NO_CHIP. A gateware that searches for the chips has the address there. One that does not has register 18, whose lowest 5 bits are the address in a LAN8720A. In
 * both a chip that does not answer reads as all ones. */
static inline unsigned chip_address(uint32_t slot) { return (slot & 0xffff) == 0xffff ? NO_CHIP : slot & 31; }

#endif
