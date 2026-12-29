/* Copyright (c) 2026 Rieger Gergő and the OpenStagebox contributors */
/* The program for a board with locks (BOX_RATES 2, BOX_PREAMPS_OFF 1): it starts at 48 kHz in every position of the OUT switch, and the message to the original controller,
 * which on some boxes switches the preamps by itself, never asks for gain or 48 V. */
#include "device.h"
#include "sg.h"
#include "sg_gain.h"
#include "sg_mute.h"
#include <assert.h>
#include <stdio.h>

void con_putc(char c) { (void)c; }
void sg_level(unsigned ch, unsigned to) { (void)ch; (void)to; }
void sg_preamp_changed(void) { }
int sg_preamp_taken(void) { return 1; }

static void silent(void)
{
    uint32_t w[15];
    sg_preamp_msg(w);
    assert((w[0] & 0xffff) == 0x0f01 && w[1] == 0x57534720);
    for (int i = 2; i < 15; i++) assert(!w[i]);
}

int main(void)
{
    static const uint8_t mac[6] = { 2, 0x53, 0x3d, 1, 2, 3 };
    for (unsigned position = OUT_1_8; position <= OUT_17_24; position++) {
        device_init(mac, position);
        assert(dev.rate->hz == 48000 && !dev.rate->dbl);
    }
    assert(RATES == 2 && rate_find(44100) && rate_find(48000) && !rate_find(88200) && !rate_find(96000));
    silent();
    for (unsigned i = 0; i < BOX_INPUTS; i++) { sg_phantom_set(i, 1); sg_gain_want(i, 2 * (42 + 3)); }
    for (uint32_t ms = 0; ms < 2000; ms++) { sg_mute_tick(ms); sg_gain_tick(ms); silent(); }
    assert(!sg_phantom() && !sg_phantom_waits());
    puts("board with locks: 48 kHz at the start, no gain and no 48 V in any message");
    return 0;
}
