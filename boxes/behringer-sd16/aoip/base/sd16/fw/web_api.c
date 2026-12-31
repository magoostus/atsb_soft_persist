/* Copyright (c) 2026 Rieger Gergő and the OpenStagebox contributors */
/* The requests of the web that change something. See web_api.h. */
#include "web_api.h"
#ifdef DL32_LL
#include "device.h"
#endif
#include "box.h"
#include "net.h"
#include "sg_gain.h"
#include "util.h"
#include "web_state.h"

/* Skips `word` at `*p` if it is there. */
static int api_skip(const char **p, const char *word)
{
    unsigned n = (unsigned)strlen(word);
    if (memcmp(*p, word, n)) return 0;
    *p += n;
    return 1;
}

/* One or two digits at `*p`, and what follows them. 100: none, or something else follows. */
static unsigned api_number(const char **p, char follows)
{
    unsigned v = 0, n = 0;
    for (unsigned c; n < 2 && (c = (unsigned)**p - '0') <= 9; n++, ++*p) v = (v << 3) + (v << 1) + c;
    return n && *(*p)++ == follows ? v : 100;
}

static unsigned api_48v(const char *p, unsigned ch)
{
    int on = api_skip(&p, "on");
    if (!on && !api_skip(&p, "off ")) return 400;
    if (on) {
        if (!api_skip(&p, "?confirm=yes ")) return 428;
        if (web_locked()) return 423;
    }
    sg_phantom_set(ch, on);
    return 200;
}

static unsigned api_gain(const char *p, unsigned ch, int step)
{
#ifdef DL32_ANALOG_GAIN
    /* Twice the requested dB. Accept integer dB and exact .0 or .5 only. */
    int half;
    if (step) {
        half = (int)sg_gain_asked(ch) - 6;
        if (api_skip(&p, "up ")) half += 5;
        else if (api_skip(&p, "down ")) half -= 5;
        else return 400;
    } else {
        int below = api_skip(&p, "-");
        const char *start = p;
        unsigned whole = api_number(&p, ' ');
        if (whole != 100) half = 2 * (int)whole;
        else {
            p = start;
            whole = api_number(&p, '.');
            if (whole > 45) return 400;
            half = 2 * (int)whole;
            if (api_skip(&p, "5 ")) half++;
            else if (!api_skip(&p, "0 ")) return 400;
        }
        if (below) half = -half;
    }
    if (half < -5 || half > 90 || (half + 5) % 5) return 400;
    if (web_locked()) return 423;
    sg_gain_want(ch, (unsigned)(half + 6));
#else
    int g;
    if (step) {
        g = web_gain(ch);
        if (api_skip(&p, "up ")) g++;
        else if (api_skip(&p, "down ")) g--;
        else return 400;
    } else {
        int below = api_skip(&p, "-");
        g = (int)api_number(&p, ' ');
        if (below) g = -g;
    }
    if (g < -3 || g > 60) return 400;
    if (web_locked()) return 423;
    sg_gain_want(ch, 2 * (unsigned)(g + 3));
#endif
    return 200;
}

ONE_COPY unsigned web_api(const char *p, uint32_t ms)
{
    static const char what[][6] = { "gain/", "48v/", "out/" };
    unsigned i = 0;
    int step = api_skip(&p, "PATCH /");
    if (!step && !api_skip(&p, "PUT /")) return 404;
    while (i < (step ? 1 : 3) && !api_skip(&p, what[i])) i++;
    if (step && i) return 404;
    if (i == 3) {
#ifdef DL32_LL
        if (api_skip(&p, "dual/")) {
            if (api_skip(&p, "0 ")) dev.dual = 0;
            else if (api_skip(&p, "1 ")) dev.dual = 1;
            else return 400;
            return 200;
        }
        if (api_skip(&p, "priority1/")) {
            if (dev.ptp2 < 2) return 400;
            if (api_skip(&p, "248 ")) dev.priority1 = 248;
            else if (api_skip(&p, "128 ")) dev.priority1 = 128;
            else if (api_skip(&p, "64 ")) dev.priority1 = 64;
            else if (api_skip(&p, "16 ")) dev.priority1 = 16;
            else return 400;
            return 200;
        }
        if (api_skip(&p, "preferred/")) {
            if (api_skip(&p, "0 ")) dev.preferred = 0;
            else if (api_skip(&p, "1 ") && dev.ptp2 != 1) dev.preferred = 1;
            else return 400;
            return 200;
        }
        if (api_skip(&p, "ptp/")) {
            if (api_skip(&p, "1 ")) dev.ptp2 = 0;
            else if (api_skip(&p, "2 ")) dev.ptp2 = 1;
            else if (api_skip(&p, "3 ")) dev.ptp2 = 2;
            else if (api_skip(&p, "4 ")) dev.ptp2 = 3;
            else return 400;
            return 200;
        }
        if (api_skip(&p, "latency/")) {
            if (api_skip(&p, "250 ")) dev.latency_ns = 250000;
            else if (api_skip(&p, "500 ")) dev.latency_ns = 500000;
            else if (api_skip(&p, "1000 ")) dev.latency_ns = 1000000;
            else if (api_skip(&p, "2000 ")) dev.latency_ns = 2000000;
            else if (api_skip(&p, "4000 ")) dev.latency_ns = 4000000;
            else if (api_skip(&p, "5000 ")) dev.latency_ns = 5000000;
            else return 400;
            return 200;
        }
#endif
#ifdef BOX_KEEPS
        if (api_skip(&p, "forget")) {
            if (!api_skip(&p, "?confirm=yes ")) return 428;
            web_forget(ms);
            return 200;
        }
#endif
        if (api_skip(&p, "identify ")) sg_identify(net.dev, ms);
        else if (api_skip(&p, "clear ")) web_clear();
        else return 404;
        return 200;
    }
    unsigned ch = api_number(&p, '/') - 1;
    if (ch >= (i < 2 ? BOX_INPUTS : SG_NXLR)) return 400;
    if (i == 0) return api_gain(p, ch, step);
    if (i == 1) return api_48v(p, ch);
#ifdef DL32_ANALOG_GAIN
    return 404;   /* No output level endpoint, including for older web pages. */
#else
    unsigned full = api_number(&p, ' ');
    if (full != 18 && full != 24) return 400;
    sg_out_full(ch, full == 24);
    return 200;
#endif
}
