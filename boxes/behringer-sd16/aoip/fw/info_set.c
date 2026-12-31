/* Copyright (c) 2026 Rieger Gergő and the OpenStagebox contributors */
/* What a controller changes through port 8700: address, sample rate, preferred leader, restart, back to the defaults. Each request is checked
 * completely before anything changes; a question has the same type as the order, told apart by length and content (docs/protocol-notes.md).
 *
 * None of these packets has a password. So none may reach gain or 48 V, not even the way back to the defaults: those are no settings of the
 * network and stay as they are. */
#include "info.h"
#include "address.h"
#include "device.h"
#include "msg.h"
#include "names.h"
#include "rx.h"
#include "txflow.h"
#include "util.h"

enum { ADDRESS = 0x13, CLOCK = 0x21, CLEAR = 0x77, RATE = 0x81, RESTART = 0x90 };
enum { CLEAR_ALL = 1, CLEAR_BUT_ADDRESS = 2 };
enum { AUTOMATIC = 0, FIXED = 2 };

uint8_t info_cleared;

#ifdef BOX_JOINS_PORTS
uint8_t info_two = TWO_NOW | TWO_NEXT;

/* One network or two: 40 bytes, 100, interface 0, and one word: 0 "Switched", 1 "Redundant". The question for the record is as long and has 0 before that word, not 1. */
static void networks(const uint8_t *d, unsigned len)
{
    if (len < 40 || len >= 60 || rd32(d + 28) != 100 || rd32(d + 32) || rd16(d + 36) != 1 || rd16(d + 38) > 1) return;
    info_two = (uint8_t)((info_two & TWO_NOW) | (rd16(d + 38) ? TWO_NEXT : 0));
}
#endif

static void defaults(int address, uint32_t ms)
{
    rx_clear(ms);
    txflow_group_end(0);
    names_clear();
    dev.latency_ns = LATENCY_START;
    dev.preferred = 0;
#ifdef DL32_LL
    dev.ptp2 = 3;
    dev.priority1 = 248;
    dev.dual = 0;
#endif
    dev.next_rate = device_default_rate();
    if (address) address_default();
#ifdef BOX_JOINS_PORTS
    info_two |= TWO_NEXT;
#endif
    address_restart(ms);
}

void info_order(unsigned type, const uint8_t *d, unsigned len, uint32_t ms)
{
    unsigned first = len >= 36 ? rd16(d + 32) : 0, second = len >= 36 ? rd16(d + 34) : 0;
    switch (type) {
    case ADDRESS:
#ifdef BOX_JOINS_PORTS
        networks(d, len);
#endif
        if (len < 60 || rd16(d + 40) >= NET_PORTS) return;       /* the shorter one asks */
        if (rd16(d + 42) == AUTOMATIC) address_free(rd16(d + 40));
        else if (rd16(d + 42) == FIXED) address_fix(rd16(d + 40), get32(d + 44), get32(d + 48), get32(d + 56));
        return;
    case RATE: {
        const rate_t *to = len >= 40 && !first && second == 1 ? rate_find(rd32(d + 36)) : 0;
        if (to) dev.next_rate = to;                      /* main.c changes to it */
        return;
    }
    case CLOCK:
        if (len >= 40 && first & 2 && d[36] < 2) dev.preferred = d[36];
        return;
    case RESTART:
        if (first == 1 && second == 0) address_restart(ms);
        if (first == 1 && second == 1) defaults(1, ms);
        return;
    case CLEAR:
        info_cleared = 0;
        if (first || (second != CLEAR_ALL && second != CLEAR_BUT_ADDRESS)) return;
        info_cleared = (uint8_t)second;
        defaults(second == CLEAR_ALL, ms);
        return;
    }
}
