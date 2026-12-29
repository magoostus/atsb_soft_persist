/* Copyright (c) 2026 S32 AoIP port contributors
 * Copyright (c) 2026 Rieger Gergő and the OpenStagebox contributors
 * License: PolyForm Noncommercial 1.0.0.
 *
 * See s32_save.h. What is kept lies in the flash as it lies in the RAM, so to compare the two is all it takes to see a change, whoever made it (Eq-Libre). */
#include "s32_save.h"
#include "address.h"
#include "crc32.h"
#include "device.h"
#include "info.h"
#include "is_time.h"
#include "names.h"
#include "rx_parts.h"
#include "s32_flash.h"
#include "sg_gain.h"
#include "sg.h"
#include "txflow.h"
#include "util.h"
#include <stddef.h>

enum { LOOK_MS = 250, QUIET_MS = 10000, START_MS = 20000, BETWEEN_MS = 100, MOST = 6, GIVE_UP = 3, STEP = 64 };
#define HOUR_MS 3600000u
enum { MARK = 0x31564153 };              /* "SAV1": another number when the layout changes */
/* In front of each copy. `sum` is that of all behind it. */
typedef struct { uint32_t mark, sum, program, number, size; } head_t;
/* What is not text. */
typedef struct {
    uint32_t hz, latency_ns;
    uint32_t fixed[NET_PORTS][3];        /* address, mask, router; address 0: found by itself */
    uint16_t low;                        /* outputs at +18 dBu */
    uint8_t  preferred, two;             /* `two`: two networks, not one */
    uint8_t  gain[SG_NPRE];              /* as sg_gain.h counts */
    struct { uint8_t slots, input[TX_SLOTS]; } group[TX_FLOWS];          /* multicast flows; slots 0: none */
    uint8_t  none[2];                    /* 0: no byte of it is left to chance, for they are compared */
} values_t;

static values_t values;                  /* those of now, by values_now() */
static const uint8_t *area;              /* both copies, 0: nothing can be kept */
static uint8_t newer, whole;             /* the copy that counts; there is one */
static uint8_t off, failed, writes;      /* `writes`: in this hour */
static uint8_t usb_in, unlocked, differs;
static uint32_t clean;                   /* total() of the RAM with nothing set: then a copy is not worth a write */
static const rate_t *kept_rate;          /* waits for s32_save_rate() */
static enum { LOOK, ERASE, WRITE, SEAL, FORGET } job;
static uint16_t at;                      /* how far the job is, bytes */

static void values_now(void)
{
    memset(&values, 0, sizeof values);
    values.hz = (kept_rate ? kept_rate : dev.next_rate ? dev.next_rate : dev.rate)->hz;
    values.latency_ns = dev.latency_ns;
    values.preferred = dev.preferred;
    values.two = (info_two & TWO_NEXT) != 0;
    values.low = (uint16_t)sg_out_low();
    for (unsigned side = 0; side < NET_PORTS; side++) address_fixed(side, values.fixed[side]);
    for (unsigned ch = 0; ch < SG_NPRE; ch++) values.gain[ch] = (uint8_t)sg_gain_asked(ch);
    for (unsigned k = 0; k < TX_FLOWS; k++) if (txflow[k].group) {
        values.group[k].slots = txflow[k].slots;
        memcpy(values.group[k].input, txflow[k].input, TX_SLOTS);
    }
}

/* What is kept, piece by piece: returns the length of piece `i`, 0 behind the last one. The first one is right after values_now(). */
enum { PAIR = 2 * NAME_MAX_LEN, LABELS = (TX_CHANNELS + RX_CHANNELS) * NAME_MAX_LEN };
static unsigned piece(unsigned i, uint8_t **p)
{
    _Static_assert(offsetof(rx_out_t, unit) == NAME_MAX_LEN && offsetof(rx_out_t, channel) == 0, "channel and unit lie side by side");
    if (i == 0) { *p = (uint8_t *)&values; return sizeof values; }
    if (i == 1) { *p = (uint8_t *)dev.name; return NAME_MAX_LEN; }
    if (i == 2) { *p = (uint8_t *)names_all(); return LABELS; }
    if (i - 3 >= RX_CHANNELS) return 0;
    *p = (uint8_t *)&rx_out[i - 3];
    return PAIR;
}
enum { SIZE = sizeof(values_t) + NAME_MAX_LEN + LABELS + RX_CHANNELS * PAIR };
_Static_assert(sizeof(head_t) + SIZE <= S32_KEEP_COPY, "fits into a copy");
_Static_assert(sizeof(values_t) % 4 == 0, "half words, as the flash takes them");

static uint32_t total(void)
{
    uint8_t *p;
    uint32_t sum = 0;
    values_now();
    for (unsigned i = 0, n; (n = piece(i, &p)); i++) sum = (sum << 5 | sum >> 27) ^ crc32_eth(p, n);
    return sum;
}

static const uint8_t *copy(unsigned k) { return area + k * S32_KEEP_COPY; }
static const head_t *head(unsigned k) { return (const head_t *)(const void *)copy(k); }
static uint32_t sum_of(unsigned k) { return crc32_eth(copy(k) + offsetof(head_t, program), sizeof(head_t) - offsetof(head_t, program) + SIZE); }
static int right(unsigned k) { return head(k)->mark == MARK && head(k)->size == SIZE && head(k)->program == s32_flash_program() && head(k)->sum == sum_of(k); }

/* Copy `k` has all that is in force. */
static int same(unsigned k)
{
    uint8_t *p;
    const uint8_t *d = copy(k) + sizeof(head_t);
    values_now();
    for (unsigned i = 0, n; (n = piece(i, &p)); d += n, i++) if (memcmp(d, p, n)) return 0;
    return 1;
}

static void take_over(const uint8_t *d)
{
    values_t v;
    memcpy(&v, d, sizeof v); d += sizeof v;
    memcpy(dev.name, d, NAME_MAX_LEN); d += NAME_MAX_LEN;
    dev.name[NAME_MAX_LEN - 1] = 0;
    if (!dev.name[0]) device_default_name();
    memcpy(names_all(), d, LABELS); d += LABELS;
    for (unsigned out = 0; out < RX_CHANNELS; out++, d += PAIR) rx_set(out, (const char *)d, (const char *)d + NAME_MAX_LEN, 0);
    if (v.latency_ns >= 1000000 && v.latency_ns <= 5000000) dev.latency_ns = v.latency_ns;       /* what a controller can order (arc_set.c) */
    dev.preferred = v.preferred == 1;
    info_two = v.two ? TWO_NOW | TWO_NEXT : 0;
    kept_rate = rate_find(v.hz);
    if (kept_rate == dev.rate) kept_rate = 0;
    for (unsigned side = 0; side < NET_PORTS; side++) if (v.fixed[side][0]) address_fix(side, v.fixed[side][0], v.fixed[side][1], v.fixed[side][2]);
    for (unsigned ch = 0; ch < SG_NPRE; ch++) sg_gain_want(ch, v.gain[ch]);
    for (unsigned out = 0; out < SG_NOUT; out++) if (v.low >> out & 1) sg_out_full(out, 0);
    for (unsigned k = 0; k < TX_FLOWS; k++) if (v.group[k].slots) {
        uint8_t ch[2 * TX_SLOTS] = { 0 };                /* as a controller says them, 16 bits each */
        unsigned n = v.group[k].slots < TX_SLOTS ? v.group[k].slots : TX_SLOTS;
        for (unsigned i = 0; i < n; i++) ch[2 * i + 1] = v.group[k].input[i];
        txflow_group(k + 1, ch, n);
    }
}

void s32_save_load(int use)
{
    area = s32_flash_area();
    off = !use;
    clean = total();
    if (!area) { con_puts(s32_flash_state() == S32_FLASH_SIZE ? "settings are not kept: size of the flash\n" : "settings are not kept: no place\n"); return; }
    if (off) { con_puts("settings are not used: crashes\n"); return; }
    int a = right(0), b = right(1);
    if (!a && !b) return;
    newer = (uint8_t)(b && (!a || (int32_t)(head(1)->number - head(0)->number) > 0));
    whole = 1;
    take_over(copy(newer) + sizeof(head_t));
    con_puts("settings taken over\n");
}

const rate_t *s32_save_rate(void)
{
    const rate_t *r = kept_rate;
    kept_rate = 0;
    return r;
}

/* STEP bytes, or what is left, from place `from` of what is kept, out of the RAM. */
static unsigned take(unsigned from, uint8_t *to)
{
    uint8_t *p;
    for (unsigned i = 0, n; (n = piece(i, &p)); from -= n, i++) if (from < n) {
        n -= from;
        if (n > STEP) n = STEP;
        memcpy(to, p + from, n);
        return n;
    }
    return 0;
}

static int write(unsigned place, const void *d, unsigned n)
{
    const uint16_t *h = d;
    for (unsigned i = 0; i < n / 2; i++) if (h[i] != 0xffff && !s32_flash_change(S32_KEEP_AT + place + 2 * i, &h[i])) return 0;
    return 1;
}

/* Erases the smallest page at `place`, unless it is empty: with larger ones it went with the one before. */
static int erase(unsigned place)
{
    const uint32_t *p = (const uint32_t *)(const void *)(area + place);
    unsigned i = 0;
    while (i < S32_KEEP_ERASED / 4 && p[i] == 0xffffffffu) i++;
    return i == S32_KEEP_ERASED / 4 || s32_flash_change(S32_KEEP_AT + place, 0);
}

/* One step of the job, never more than one erase or STEP bytes. */
static void step(void)
{
    unsigned to = whole ? !newer : 0, base = to * S32_KEEP_COPY;         /* never the copy that counts */
    int ok = 1;
    switch (job) {
    case LOOK: break;
    case ERASE:
        ok = erase(base + at);
        at += S32_KEEP_ERASED;
        if (at >= S32_KEEP_COPY) { job = WRITE; at = 0; values_now(); }
        break;
    case WRITE: {
        uint32_t d[STEP / 4];
        unsigned n = take(at, (uint8_t *)d);
        if (n) ok = write(base + sizeof(head_t) + at, d, n);
        else job = SEAL;
        at += (uint16_t)n;
        break;
    }
    case SEAL: {
        job = LOOK;
        if (!same(to)) break;            /* somebody has changed something meanwhile: from the start, when it is quiet again */
        head_t h = { MARK, 0, s32_flash_program(), whole ? head(newer)->number + 1 : 1, SIZE };
        ok = write(base + offsetof(head_t, program), &h.program, sizeof h - offsetof(head_t, program));
        h.sum = sum_of(to);
        ok = ok && write(base + offsetof(head_t, sum), &h.sum, 4) && write(base, &h.mark, 4) && right(to);
        if (ok) { newer = (uint8_t)to; whole = 1; failed = 0; con_puts("settings kept\n"); }
        break;
    }
    case FORGET:                         /* the older copy first: whatever cuts it off, the older one does not come back */
        ok = erase(((at / S32_KEEP_COPY) ^ (whole ? !newer : 0)) * S32_KEEP_COPY + at % S32_KEEP_COPY);
        at += S32_KEEP_ERASED;
        if (at >= S32_KEEP_BYTES) { job = LOOK; whole = 0; failed = 0; con_puts("settings cleared\n"); }
        break;
    }
    if (!ok) {
        if (job != FORGET) job = LOOK;
        else at = 0;
        if (++failed >= GIVE_UP) { job = LOOK; con_puts("the flash does not take the settings\n"); }
    }
}

void s32_save_step(uint32_t ms, int locked, int usb)
{
    static uint32_t next, since, hour, seen;
    static uint32_t erased;              /* after an erase: when the job may go on */
    usb_in = usb != 0; unlocked = !locked;
    if (!area || off || failed >= GIVE_UP) return;
    if (job != LOOK) {
        if (usb || ms < START_MS || !(locked || job == FORGET) || !is_time(ms, erased)) return;          /* a box without a network has no clock, and can be cleared all the same */
        /* The clock of the program stands still during an erase and that of the gateware does not, which takes us for dead after a second without a sign of life (s32_chain.c). In this pause the
         * main loop gives several, and has its turn with the network. */
        if (job == ERASE || job == FORGET) erased = ms + BETWEEN_MS;
        step();
        return;
    }
    if (!is_time(ms, next)) return;
    next = ms + LOOK_MS;
    if (writes && ms - hour >= HOUR_MS) writes = 0;
    if (whole && same(newer)) { differs = 0; return; }
    uint32_t now = total();
    if (!whole && now == clean) { differs = 0; return; }
    if (!differs || seen != now) { differs = 1; seen = now; since = ms; }
    if (ms - since < QUIET_MS || ms < START_MS || usb || !locked || writes >= MOST) return;
    if (!writes++) hour = ms;
    differs = 0; job = ERASE; at = 0;
}

enum s32_save s32_save_state(void)
{
    if (!area) return SAVE_NO_ROOM;
    if (off) return SAVE_OFF;
    if (failed >= GIVE_UP) return SAVE_FAILED;
    if (job == LOOK && !differs) return SAVE_DONE;
    if (usb_in) return SAVE_USB;
    if (job == FORGET) return SAVE_SOON;
    if (unlocked) return SAVE_WAITS;
    return job == LOOK && writes >= MOST ? SAVE_HOUR : SAVE_SOON;
}

void s32_save_forget(uint32_t ms)
{
    /* The factory settings as a controller orders them (info_set.c), which never reach a preamp. */
    enum { RESTART = 0x90 };
    static const uint8_t factory[36] = { [33] = 1, [35] = 1 };
    kept_rate = 0;
    info_order(RESTART, factory, sizeof factory, ms);
    info_two |= TWO_NEXT;
    for (unsigned ch = 0; ch < SG_NPRE; ch++) { sg_phantom_set(ch, 0); sg_gain_want(ch, ch < SG_SAFE_FIRST ? 6 : 0); }
    for (unsigned out = 0; out < SG_NOUT; out++) sg_out_full(out, 1);
    clean = total();
    differs = 0;
    if (area) { job = FORGET; at = 0; failed = off = 0; }
}
