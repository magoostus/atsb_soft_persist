/* Copyright (c) 2026 Rieger Gergő and the OpenStagebox contributors
 * License: PolyForm Noncommercial 1.0.0.
 *
 * See s32_chain.h. The question to a network is a frame from our own address to everybody: a broadcast goes through every switch, also through one that keeps groups to their members. If the other
 * socket hears it, both lead into one network. Its type is the one that IEEE 802 keeps for experiments, 0x88B5, which nobody answers. */
#include "s32_chain.h"
#include "crc32.h"
#include "hal.h"
#include "is_time.h"
#include "util.h"

/* How often we ask, and how long before the sockets are joined: APART after somebody else was heard at both of them, or SILENT if nobody was. A switch with spanning tree lets nothing through a
 * new port for half a minute: a socket that hears nobody may hang on one, and the ring behind it would show itself too late.
 *
 * To this each box adds a time of its own, up to SPREAD, out of its address. Two boxes with both sockets in the same two networks, as they are cabled for "Redundant", make a ring only together:
 * whoever joins first is no danger, and the second one hears its own question come back through the first. If both joined at once neither would have heard anything. So the last thing before
 * the sockets are joined is a question out of each, and the first thing after it is another one: for two that still meet within some 40 ms. */
enum { ASK_MS = 250, ASK_JOINED_MS = 100, APART_MS = 3000, SILENT_MS = 40000, SPREAD_MS = 4096, LOOK_MS = 20 };
enum { FRAME = 60, TO_CLOSED = TX_ON_B };

s32_chain_t s32_chain;
static uint8_t clear, again;

void s32_chain_again(void) { again = 1; }

static void ask(const uint8_t mac[6], uint32_t where)
{
    static const uint8_t text[] = "\x88\xb5" "ATSB: do both sockets lead into one network?";
    uint32_t f[FRAME / 4] = { 0xffffffffu, 0xffffffffu };
    memcpy((uint8_t *)f + 6, mac, 6);
    memcpy((uint8_t *)f + 12, text, sizeof text);
    s32_frame_write((const uint8_t *)f, FRAME);
    s32_reg_write(R_TX, FRAME | where);
}

void s32_chain_step(uint32_t ms, int one, const uint8_t mac[6])
{
    static uint32_t look, next, since, heard;
    static uint8_t join, had, turn, last;        /* `had`: both cables were in at the last look; `turn`: it was the turn of the closed socket; `last`: so many of the two last questions are out */
    if (!one) { s32_chain = (s32_chain_t){ CHAIN_NOT, 0, 0 }; join = had = 0; return; }
    if (!is_time(ms, look)) return;
    look = ms + LOOK_MS;
    if (again) { again = join = had = 0; clear ^= S32_NET_CLEAR; }
    s32_reg_write(R_NETWORK, S32_NET_ONE | (join ? S32_NET_JOIN : 0) | clear);
    uint32_t now = s32_reg_read(R_NETWORK);
    int both = (now & (S32_NET_CABLE_A | S32_NET_CABLE_B)) == (S32_NET_CABLE_A | S32_NET_CABLE_B), joined = both && now & S32_NET_JOIN;
    s32_chain.sockets = (uint8_t)(now / S32_NET_CABLE_A & 3);
    s32_chain.closed = !both || joined ? 0 : now & S32_NET_SHUT_B ? 2 : 1;
    s32_chain.state = !both ? CHAIN_ONE_CABLE : now & S32_NET_RING ? CHAIN_RING : now & S32_NET_STORM ? CHAIN_STORM : joined ? CHAIN_JOINED : CHAIN_LOOKS;
    if (!both || !had) { had = (uint8_t)both; since = heard = ms; join = turn = last = 0; next = ms; }
    if (s32_chain.state != CHAIN_LOOKS && s32_chain.state != CHAIN_JOINED) { join = 0; return; }
    if (s32_chain.state == CHAIN_LOOKS) {
        /* Parted without a danger, or not joined when it was asked for: a cable that was out for less than a look, or this program stood still. From the start. */
        if (join) { join = last = 0; since = heard = ms; }
        if ((now & (S32_NET_HEARD_A | S32_NET_HEARD_B)) != (S32_NET_HEARD_A | S32_NET_HEARD_B)) heard = ms;
        uint32_t own = crc32_eth(mac, 6) % SPREAD_MS;
        if (ms - heard < APART_MS + own && ms - since < SILENT_MS + own) last = 0;
        else {
            next = ms;                   /* no question waits any more: two in two looks, and in the third the sockets are joined, if neither has come back */
            if (last == 2 && !(s32_reg_read(R_TX) & 1)) { join = 1; s32_reg_write(R_NETWORK, S32_NET_ONE | S32_NET_JOIN | clear); }
        }
    }
    if (!is_time(ms, next) || s32_reg_read(R_TX) & 1) return;
    turn ^= 1;
    if (last < 2) last++;
    ask(mac, !join && turn ? TO_CLOSED : 0);
    next = ms + (join ? ASK_JOINED_MS : ASK_MS);
}
