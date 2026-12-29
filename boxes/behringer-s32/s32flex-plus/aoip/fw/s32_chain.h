/* Copyright (c) 2026 Rieger Gergő and the OpenStagebox contributors
 * License: PolyForm Noncommercial 1.0.0.
 *
 * One network on both sockets ("Switched" in Dante Controller): when the switch of the gateware (rtl/s32_switch.v) may join them. A switch between two sockets of one network is a ring: every group
 * frame would go round for ever and stop everybody in it. So the sockets start apart, both are asked whether they lead into one network, and only then they are joined. The gateware parts them
 * at once and by itself when a frame of ours comes back, when any frame goes round or when too many group frames come, and this file does not try again: only when a cable has been out, or the choice was made anew.
 *
 * With two networks ("Redundant", as after every clearing) nothing here does anything. */
#ifndef S32_CHAIN_H
#define S32_CHAIN_H
#include <stdint.h>

/* For the page (`chain`), the LEDs and the console. */
enum s32_chain {
    CHAIN_NOT,                           /* two networks */
    CHAIN_ONE_CABLE,                     /* one cable or none: nothing to join */
    CHAIN_LOOKS,                         /* two cables, and not yet looked at for long enough: one socket is closed */
    CHAIN_JOINED,
    CHAIN_RING,                          /* both cables lead into one network: one socket stays closed */
    CHAIN_STORM                          /* a frame of others went round, or too many group frames came: the same */
};
/* As R_NETWORK said at the last step. `sockets`: bit 0 a cable in A, bit 1 in B. `closed`: 0, else 1 A or 2 B is the closed one. */
typedef struct { enum s32_chain state; uint8_t sockets, closed; } s32_chain_t;
extern s32_chain_t s32_chain;

/* On every turn of the main loop, when no frame of ours is in the transmitter whose departure somebody waits for. `one`: one network is in force. Sends one frame at most. */
void s32_chain_step(uint32_t ms, int one, const uint8_t mac[6]);
/* A controller has chosen again, or the ports have begun anew: what was found before is forgotten. */
void s32_chain_again(void);

#endif
