/* Copyright (c) 2026 Rieger Gergő and the OpenStagebox contributors */
/* fw/led.c: what each state looks like, as share of the time in green, red and off. */
#include "led.h"
#include "mode.h"
#include "side.h"
#include <assert.h>
#include <stdio.h>

#ifdef BOX_FAULT_MUTES
/* The controller of a DL32: bit 0 would mute the box and bit 2 keep it from our messages, so no state may ask for either. What is left: port A green or red, port B green or dark. */
static unsigned share(led_in_t in, unsigned code)        /* tenths of the time with that code */
{
    unsigned n = 0;
    for (uint32_t ms = 0; ms < 2048; ms++) { unsigned r = led_reg(&in, ms); assert(r < 16 && !(r & 5)); n += r == code; }
    return (n * 10 + 1023) / 2048;
}

int main(void)
{
    enum { BOTH = 0, A_RED = 8, A_ONLY = 10 };           /* as Julian Ruppel saw them on a box: boxes/midas-dl32/docs */
    for (int mode = MODE_WAIT; mode <= MODE_SAFE; mode++)
        for (unsigned i = 0; i < 4 * 2 * 2 * 25; i++) share((led_in_t){ mode, i & 3, i >> 2 & 1, i >> 3 & 1, (i >> 4) % 5, (i >> 4) / 5 }, 0);
    assert(share((led_in_t){ MODE_NORMAL, 1, 0, 1, SIDE_USED, SIDE_OFF }, A_ONLY) == 10 && share((led_in_t){ MODE_NORMAL, 3, 0, 1, SIDE_USED, SIDE_USED }, BOTH) == 10);
    assert(share((led_in_t){ MODE_NORMAL, 2, 0, 1, SIDE_OFF, SIDE_USED }, A_RED) == 10 && share((led_in_t){ MODE_NORMAL, 0, 0, 0, SIDE_OFF, SIDE_OFF }, A_RED) == 10);
    assert(share((led_in_t){ MODE_NORMAL, 1, 0, 0, SIDE_USED, SIDE_OFF }, A_ONLY) == 7 && share((led_in_t){ MODE_NORMAL, 3, 0, 1, SIDE_OTHER_TIME, SIDE_USED }, BOTH) == 7);
    assert(share((led_in_t){ MODE_NORMAL, 3, 0, 1, SIDE_USED, SIDE_SAME_NET }, BOTH) == 0);
    assert(share((led_in_t){ MODE_NORMAL, 3, 1, 1, SIDE_USED, SIDE_USED }, A_ONLY) == 5 && share((led_in_t){ MODE_ERR_DNA, 3, 0, 0, SIDE_USED, SIDE_OFF }, A_RED) == 5);
    puts("led: every state looks as it should, and none mutes the box or keeps it from our messages");
    return 0;
}
#else
/* Port `port` during 2,048 ms: tenths of the time in green, red, off, as a number of three digits. */
static unsigned looks(led_in_t in, unsigned port)
{
    unsigned n[3] = { 0, 0, 0 };
    for (uint32_t ms = 0; ms < 2048; ms++) {
        unsigned r = led_reg(&in, ms), code = (r >> (2 + port) & 1) << 1 | (r >> port & 1);
        n[code == 0 ? 0 : code == 3 ? 2 : 1]++;
        /* "no link" of port A keeps the original controller from reading gains and 48 V: never while the unit works, also when only B has a cable */
        if (port == 0 && mode_network(in.mode) && in.links && !in.identify) assert(!(r & 4));
    }
    return (n[0] * 9 + 1023) / 2048 * 100 + (n[1] * 9 + 1023) / 2048 * 10 + (n[2] * 9 + 1023) / 2048;
}

int main(void)
{
    assert(looks((led_in_t){ MODE_NORMAL, 1, 0, 1, SIDE_USED, SIDE_OFF }, 0) == 900 && looks((led_in_t){ MODE_NORMAL, 1, 0, 1, SIDE_USED, SIDE_OFF }, 1) == 9);
    assert(looks((led_in_t){ MODE_NORMAL, 3, 0, 0, SIDE_USED, SIDE_OFF }, 0) == 720 && looks((led_in_t){ MODE_NORMAL, 3, 0, 0, SIDE_USED, SIDE_USED }, 1) == 900);
    assert(looks((led_in_t){ MODE_NORMAL, 0, 0, 0, SIDE_USED, SIDE_OFF }, 0) == 90);
    assert(looks((led_in_t){ MODE_NORMAL, 1, 1, 1, SIDE_USED, SIDE_OFF }, 0) % 10 >= 4 && looks((led_in_t){ MODE_NORMAL, 1, 1, 1, SIDE_USED, SIDE_OFF }, 1) / 100 >= 4);
    assert(looks((led_in_t){ MODE_WAIT, 1, 0, 0, SIDE_USED, SIDE_OFF }, 0) == 9 && looks((led_in_t){ MODE_ERR_DNA, 3, 0, 0, SIDE_USED, SIDE_OFF }, 0) / 100 == 0);
    /* Port B says what its network is good for, not only that there is a link: dark without a cable, red flashes while it is not yet or not fully of use, red if both cables end in
     * one network. A flashes too when another clock leads there than the one that we follow. */
    static const unsigned b[] = { [SIDE_OFF] = 9, [SIDE_LOOKS] = 720, [SIDE_USED] = 900, [SIDE_OTHER_TIME] = 720, [SIDE_SAME_NET] = 90 };
    for (unsigned s = SIDE_OFF; s <= SIDE_SAME_NET; s++) assert(looks((led_in_t){ MODE_NORMAL, s ? 3 : 1, 0, 1, SIDE_USED, s }, 1) == b[s] && looks((led_in_t){ MODE_NORMAL, s ? 3 : 1, 0, 1, SIDE_USED, s }, 0) == 900);
    assert(looks((led_in_t){ MODE_NORMAL, 3, 0, 1, SIDE_OTHER_TIME, SIDE_USED }, 0) == 720);
    assert(looks((led_in_t){ MODE_NORMAL, 2, 0, 1, SIDE_OFF, SIDE_USED }, 0) == 90 && looks((led_in_t){ MODE_NORMAL, 2, 0, 1, SIDE_OFF, SIDE_USED }, 1) == 900);
    puts("led: every state looks as it should");
    return 0;
}
#endif
