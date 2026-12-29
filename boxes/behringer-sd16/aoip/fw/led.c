/* Copyright (c) 2026 Rieger Gergő and the OpenStagebox contributors */
/* LEDs of the ports. See led.h. The original controller lights each from two bits, read every 100 ms: (no link, fault) = 00 green, 01 or
 * 10 red, 11 off. The gateware forces "no link" on port A when its link is really missing.
 *
 * With "no link" on A that controller takes no message with gain and 48 V. So while B has a link A without one is said to be faulty, which looks the same: 48 V can be switched
 * off with the cable of A pulled. */
#include "led.h"
#include "mode.h"
#include "side.h"

#ifdef BOX_FAULT_MUTES
/* The controller of a DL32 looks the four LEDs up in a table with the whole code. Bits 0 and 2 are not ours there: 0 is a fault of the box and mutes it, 2 keeps the controller from
 * reading our messages; the gateware sets both by itself (mcu_bus.v). Four codes are left, and of three it is known what they show (boxes/midas-dl32/docs, seen on a box of the
 * old revision). So port B can be green or dark only. */
enum { BOTH_GREEN = 0, A_RED_B_GREEN = 8, A_GREEN = 10 };

unsigned led_reg(const led_in_t *in, uint32_t ms)
{
    unsigned slow = ms & 1023;
    if (in->mode == MODE_WAIT) return A_GREEN;
    if (!mode_network(in->mode)) return slow < 512 ? A_RED_B_GREEN : A_GREEN;                /* fault of the unit */
    if (in->identify) return ms & 256 ? A_RED_B_GREEN : A_GREEN;                             /* green in turns */
    if (!(in->links & 1)) return A_RED_B_GREEN;                                              /* with no link at all the gateware makes both red */
    if ((!in->locked || in->a == SIDE_OTHER_TIME) && slow < 256) return A_RED_B_GREEN;
    return in->b == SIDE_USED ? BOTH_GREEN : A_GREEN;
}
#else
enum { GREEN = 0, FAULT = 1, NO_LINK = 2, OFF = 3 };

unsigned led_reg(const led_in_t *in, uint32_t ms)
{
    unsigned a, b, slow = ms & 1023, dark = in->links == 2 ? FAULT : NO_LINK;
    if (in->mode == MODE_WAIT) a = b = OFF;
    else if (!mode_network(in->mode)) a = b = slow < 512 ? NO_LINK : OFF;                /* fault of the unit: both red, slowly */
    else if (in->identify) { a = ms & 256 ? OFF : GREEN; b = ms & 256 ? GREEN : OFF; }     /* in turns */
    else {
        unsigned flash = slow < 256 ? FAULT : GREEN;                                      /* green, short red */
        a = !(in->links & 1) ? dark : in->locked && in->a != SIDE_OTHER_TIME ? GREEN : flash;     /* no clock, or another one there */
        b = in->b == SIDE_OFF ? OFF : in->b == SIDE_USED ? GREEN : in->b == SIDE_SAME_NET ? FAULT : flash;
    }
    return (b >> 1) << 3 | (a >> 1) << 2 | (b & 1) << 1 | (a & 1);
}
#endif
