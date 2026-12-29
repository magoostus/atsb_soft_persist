/* Copyright (c) 2026 Rieger Gergő and the OpenStagebox contributors */
/* The web page of the test image, in place of web.c of the SD16 and behind the same interface (web.h): every request gets this page, and none changes anything. A file of its own because the
 * page of the SD16 is for its audio, gain and 48 V, all of which are missing here. */
#include "page.h"
#include "box.h"
#include "build.h"
#include "look.h"
#include "net.h"
#include "util.h"
#include "web.h"

#define PART 256                         /* bytes in a segment */
static uint32_t text[768];               /* the answer, from its third byte on: web_part wants it so. Made once for each request, so that a repeated segment is the same */
static unsigned length;                  /* of the answer, 0: not made yet */
static uint8_t blank;                    /* nothing but CR since the last line feed of the request */

void web_request(void) { length = 0; blank = 0; }

int web_feed(const uint8_t *p, unsigned n)
{
    while (n--) {
        unsigned c = *p++;
        if (c == '\n') { if (blank) return 1; blank = 1; }
        else if (c != '\r') blank = 0;
    }
    return 0;
}

static uint8_t *to;
static void put(const char *s) { while (*s && to < (uint8_t *)text + sizeof text) *to++ = (uint8_t)*s++; }
static void number(uint32_t v)
{
    char d[11], *p = d + 10;
    *p = 0;
    do *--p = (char)('0' + v % 10); while (v /= 10);
    put(p);
}
static void hex(uint32_t v, int digits)
{
    char c[2] = { 0, 0 };
    while (digits--) { c[0] = "0123456789abcdef"[v >> 4 * digits & 15]; put(c); }
}
static void row(const char *name) { put("<tr><td>"); put(name); put("<td>"); }

static void port(unsigned side, const struct facts *f)
{
    uint32_t ip = net.ips[side];
    unsigned at = chip_address(f->chip_at[side]);
    row(side ? "Port B" : "Port A");
    /* A gateware that finds no chip counts the port as plugged in, so that a network can still come up there: the page does not say so. */
    put(at == NO_CHIP ? "link not known, address " : f->links >> side & 1 ? "cable in, address " : "no cable, address ");
    if (!ip) put("none");
    else for (unsigned i = 0; i < 4; i++) { if (i) put("."); number(ip >> 8 * i & 255); }
    put(", frames right "); number(f->check[side] & 0xffff);
    put(", wrong "); number(f->check[side] >> 16 & 255);
    put(", phase "); number(f->phase[side]);
    if (at == NO_CHIP) { put("<br>network chip: no answer"); return; }
    put("<br>network chip "); hex(f->chip_id[side], 4); put(" "); hex(f->chip_id[side] >> 16, 4);
    put(" at "); number(at);
}

/* What the original controller has said on its bus: whether it takes this gateware for its own shows here first. */
static void controller(const struct facts *f)
{
    row("Original controller"); number(f->controller_writes); put(" writes, last word "); hex(f->controller_word, 8);
    row("Its register 0x0B had");
    for (unsigned i = 0; i < 8; i++) if (f->bus >> (8 + i) & 1) { number(i); put(" "); }
    if (f->bus >> 16 & 1) put("and others");
    if (!(f->bus >> 8)) put("no value yet");
    row("Preamp chain"); number(f->bus & 255); put(" bits" CHAIN_SHOULD);
}

static void make(void)
{
    static const char head[] = "HTTP/1.1 200 OK\r\nContent-Type: text/html\r\nCache-Control: no-store\r\nConnection: close\r\nContent-Length: 0000\r\n\r\n";
    struct facts f;
    page_facts(&f);
    to = (uint8_t *)text + 2;
    put(head);
    put("<!DOCTYPE html><meta name=viewport content=\"width=device-width\"><meta http-equiv=refresh content=5><title>" BOX_NAME "</title>"
        "<style>body{font:16px sans-serif;margin:2em}td{padding:.3em 1em .3em 0;vertical-align:top}</style>"
        "<h1>" BOX_TITLE "</h1><h2>TEST IMAGE WITHOUT AUDIO</h2>"
        "<p>Network and this page only. No input and no output works, gain and 48 V are never asked for. Not for use: write the original firmware again after the test.<table>");
    row("Running for"); number(f.seconds); put(" s");
    port(0, &f);
    port(1, &f);
    row("PLL"); number(f.pll_hz); put(" Hz<br>48000 is expected. Any other value: stop and report it");
    controller(&f);
    row("Image"); put(FW_DATE " " FW_COMMIT);
    put("</table>");
    length = (unsigned)(to - (uint8_t *)text) - 2;
    uint8_t *digit = (uint8_t *)text + 2 + sizeof head - 1 - 4;              /* before the empty line */
    for (unsigned left = length - (sizeof head - 1); left; left /= 10) *--digit = (uint8_t)('0' + left % 10);
}

void web_answer(unsigned part, struct web_part *out, uint32_t ms)
{
    (void)ms;
    if (!length) make();
    unsigned left = length - PART * part;
    out->last = left <= PART; out->len = out->last ? left : PART;
    out->data = text + PART / 4 * part;
    out->sum = net_sum((const uint8_t *)out->data + 2, out->len, 0);
}
