/* Copyright (c) 2026 S32 AoIP port contributors
 * License: PolyForm Noncommercial 1.0.0.
 *
 * s32_led.c: what the four LEDs of the ports show. Port A, and port B without a cable, as they ran on the box. */
#include "mode.h"
#include "s32_led.h"
#include "side.h"
#include <assert.h>
#include <stdio.h>

enum { A_GREEN = 1, A_RED = 2, B_GREEN = 4, B_RED = 8 };
static unsigned lit(s32_led_in_t in, uint32_t ms) { return s32_led_pins(s32_led_reg(&in, ms)); }

#define TWO { CHAIN_NOT, 0, 0 }           /* two networks */
#define ONE(state, sockets, closed) (s32_led_in_t){ MODE_NORMAL, 1, 0, 1, SIDE_OFF, { state, sockets, closed }, 1 }     /* one, whatever the other fields say */

int main(void)
{
    for (uint32_t ms = 0; ms < 2048; ms += 50) {
        unsigned slow = ms & 1023;
        assert(lit((s32_led_in_t){ MODE_NORMAL, 0, 0, 0, SIDE_OFF, TWO, 0 }, ms) == A_RED);
        assert(lit((s32_led_in_t){ MODE_NORMAL, 1, 0, 0, SIDE_OFF, TWO, 0 }, ms) == A_GREEN);
        assert(lit((s32_led_in_t){ MODE_NORMAL, 1, 0, 1, SIDE_OFF, TWO, 0 }, ms) == (A_GREEN | B_GREEN));           /* a flash for what A receives */
        for (int activity = 0; activity < 2; activity++)
            assert(lit((s32_led_in_t){ MODE_NORMAL, 1, 0, activity, SIDE_OFF, TWO, 1 }, ms) == (A_GREEN | B_RED));      /* B was in use, and its cable is out */
        assert(lit((s32_led_in_t){ MODE_NORMAL, 1, 1, 0, SIDE_OFF, TWO, 0 }, ms) == (A_GREEN | B_GREEN));           /* s32_main.c lights all four */
        assert(lit((s32_led_in_t){ MODE_ERR_DNA, 1, 0, 0, SIDE_OFF, TWO, 0 }, ms) == (slow < 512 ? A_RED | B_RED : 0));
        assert(lit((s32_led_in_t){ MODE_WAIT, 1, 0, 0, SIDE_OFF, TWO, 0 }, ms) == 0);
        /* With a cable in B, whatever A receives. */
        for (int activity = 0; activity < 2; activity++) {
            assert(lit((s32_led_in_t){ MODE_NORMAL, 3, 0, activity, SIDE_USED, TWO, 0 }, ms) == (A_GREEN | B_GREEN));
            assert(lit((s32_led_in_t){ MODE_NORMAL, 2, 0, activity, SIDE_USED, TWO, 0 }, ms) == (A_RED | B_GREEN));
            assert(lit((s32_led_in_t){ MODE_NORMAL, 3, 0, activity, SIDE_SAME_NET, TWO, 0 }, ms) == (A_GREEN | B_RED));
            assert(lit((s32_led_in_t){ MODE_NORMAL, 3, 0, activity, SIDE_LOOKS, TWO, 0 }, ms) == (A_GREEN | (slow < 256 ? B_RED : B_GREEN)));
            assert(lit((s32_led_in_t){ MODE_NORMAL, 3, 0, activity, SIDE_OTHER_TIME, TWO, 0 }, ms) == (A_GREEN | (slow < 256 ? B_RED : B_GREEN)));
        }
    }
    assert(s32_led_reg(&(s32_led_in_t){ MODE_NORMAL, 1, 0, 0, SIDE_OFF, TWO, 0 }, 0) == 0x0c);         /* the numbers that the console has shown on the box */
    /* One network on both sockets: a socket without a cable is dark, A red when neither has one; a closed one is red, and flashes while the box still looks. */
    for (uint32_t ms = 0; ms < 2048; ms += 50) {
        unsigned slow = ms & 1023;
        int dark = slow >= 512 && slow < 640;               /* the sign of one network: seen at every open socket, and never with two networks (above) */
        unsigned a = dark ? 0 : A_GREEN, b = dark ? 0 : B_GREEN;
        assert(lit(ONE(CHAIN_ONE_CABLE, 0, 0), ms) == A_RED && lit(ONE(CHAIN_ONE_CABLE, 1, 0), ms) == a && lit(ONE(CHAIN_ONE_CABLE, 2, 0), ms) == b);
        assert(lit(ONE(CHAIN_JOINED, 3, 0), ms) == (a | b));
        assert(lit(ONE(CHAIN_LOOKS, 3, 2), ms) == (a | (slow < 256 ? B_RED : B_GREEN)) && lit(ONE(CHAIN_LOOKS, 3, 1), ms) == (b | (slow < 256 ? A_RED : A_GREEN)));
        assert(lit(ONE(CHAIN_RING, 3, 2), ms) == (a | B_RED) && lit(ONE(CHAIN_STORM, 3, 2), ms) == (a | B_RED) && lit(ONE(CHAIN_RING, 3, 1), ms) == (A_RED | b));
    }
    puts("led: ports A and B right");
    return 0;
}
