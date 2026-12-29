/* Copyright (c) 2026 Rieger Gergő and the OpenStagebox contributors */
/* Gain, 48 V, meters and lamps of the StageGrid 4000 v2. See sg_stagegrid.h. */
#include "sg_stagegrid.h"
#include "util.h"

/* The meters that such a device has: 32 inputs and 8 of the AES sockets; 16 outputs, 8 of the AES sockets, 4 of the headphones. */
#define METER_INPUTS  40
#define METER_OUTPUTS 28

/* The sum of a frame, or -1 if its markers or its length are wrong. */
static int frame_total(const uint8_t *d, unsigned len)
{
    unsigned sum = 0;
    if (len < 6 || len & 1) return -1;
    for (unsigned i = 0; i < len; i += 2) if (d[i] != (i ? 2 : 3)) return -1;
    for (unsigned i = 1; i < len - 1; i += 2) sum += d[i];
    return (uint8_t)sum;
}

unsigned sg_stagegrid_frame(uint8_t *d, unsigned len)
{
    static const uint8_t version[4] = { 27, 0, 1, 1 };    /* 1.1.27 */
    /* A damaged frame goes back as it is, without an effect: a wrong channel must never get 48 V. */
    if (len < 6 || frame_total(d, len) != d[len - 1]) return len;
    unsigned cmd = d[3];
    if (cmd == STAGEGRID_VERSION) {
        len = 14;
        for (unsigned i = 0; i < 4; i++) { d[4 + 2 * i] = 2; d[5 + 2 * i] = version[i]; }
        d[12] = 2;
        d[13] = (uint8_t)frame_total(d, len);
        return len;
    }
    if (cmd != STAGEGRID_GAIN && cmd != STAGEGRID_48V) return len;
    unsigned pairs = (len - 6) / 4;
    if (d[1] < pairs) pairs = d[1];
    for (const uint8_t *p = d + 5; pairs--; p += 4) {
        unsigned ch = p[0];
        int v = (int8_t)p[2];
        if (ch >= BOX_INPUTS) continue;
        if (cmd == STAGEGRID_48V) sg_host_sets_phantom(ch, v == 1);
        else if (v >= -4 && v <= 60) sg_host_sets_gain(ch, v);
    }
    return len;
}

unsigned sg_stagegrid_meters(uint8_t *d, const uint8_t *ask)
{
    uint32_t in = word(ask), n = word(ask + 4), out = word(ask + 8), m = word(ask + 12);
    uint8_t *p = d + 16;
    memcpy(d, ask, 16);
    if (n > METER_INPUTS) n = METER_INPUTS;
    if (m > METER_OUTPUTS) m = METER_OUTPUTS;
    for (; n--; in++, p += 4) put_word(p, in < BOX_INPUTS ? sg_meter(in) : 0);
    for (; m--; out++, p += 4) put_word(p, out < SG_NOUT ? sg_meter(SG_NPRE + out) : 0);
    return (unsigned)(p - d);
}

uint8_t *sg_stagegrid_state(uint8_t *b)
{
    /* Numbers 1 to 8: power supply A and B, degrees, fan (0 off), the four AES pairs (0 no signal). One supply here, and no sensor. */
    put_word(b, 8);
    for (unsigned i = 1; i <= 8; i++) { put_word(b + 8 * i - 4, i); put_word(b + 8 * i, i == 1); }
    return b + 4 + 8 * 8;
}
