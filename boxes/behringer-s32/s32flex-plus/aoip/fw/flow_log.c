/* Copyright (c) 2026 S32 AoIP port contributors
 * License: PolyForm Noncommercial 1.0.0.
 *
 * See flow_log.h. By Eq-Libre. */
#ifdef FLOW_LOG
#include "flow_log.h"
#include "net.h"
#include "sg.h"
#include "txflow.h"
#include "udp.h"
#include "util.h"

enum { ROOM = 2560, HEAD = 12, DATA_MOST = 176, SPARE = 512, ALIVE_GAP_MS = 700 };
static uint8_t ring[ROOM];
static uint32_t tail, end, records;              /* bytes ever written, up to the oldest record and behind the newest one */
static struct { uint32_t from, len, records, ms; } shown;     /* what the answer under way has */

static void put(const void *p, unsigned n) { for (const uint8_t *b = p; n--; ) ring[end++ % ROOM] = *b++; }

/* A sign of life is worth a record only when it is the first one or late. */
static int late(unsigned flow, uint32_t ms)
{
    static uint32_t last[2][TX_FLOWS];
    uint32_t *at = &last[net.port][flow], gap = ms - *at;
    *at = ms;
    return gap > ALIVE_GAP_MS;
}

void log_packet(int sent, unsigned port, uint32_t ip, const uint8_t *data, unsigned len, uint32_t ms)
{
    unsigned flow = port - (unsigned)PORT_TX_MEDIA, most = DATA_MOST;
    if (port == PORT_ARC || port == PORT_CMC) most = 16;
    else if (!sent && flow < TX_FLOWS) { if (!late(flow, ms)) return; most = 0; }
    else if (port != PORT_FLOW && port != PORT_RX_CONTROL) return;
    unsigned n = len < most ? len : most;
    uint8_t head[HEAD] = { (uint8_t)(HEAD + n), (uint8_t)((sent != 0) | net.port << 1), (uint8_t)port, (uint8_t)(port >> 8),
                           (uint8_t)ms, (uint8_t)(ms >> 8), (uint8_t)(ms >> 16), (uint8_t)(ms >> 24), (uint8_t)len, (uint8_t)(len >> 8), (uint8_t)(ip >> 16), (uint8_t)(ip >> 24) };
    while (end - tail + HEAD + n > ROOM) tail += ring[tail % ROOM];
    put(head, HEAD); put(data, n);
    records++;
}

unsigned log_length(unsigned part, uint32_t ms)
{
    if (!part) {
        /* What comes while the answer is on its way must not write over it. */
        uint32_t from = tail;
        while (end - from > ROOM - SPARE) from += ring[from % ROOM];
        shown.from = from; shown.len = end - from; shown.records = records; shown.ms = ms;
    }
    return 8 + shown.len;
}

unsigned log_part(unsigned part, uint8_t *d)
{
    unsigned at = part * LOG_PART, n = 0;
    for (; n < LOG_PART && at < 8 + shown.len; n++, at++)
        d[n] = at < 4 ? (uint8_t)(shown.records >> 8 * at) : at < 8 ? (uint8_t)(shown.ms >> 8 * (at - 4)) : ring[(shown.from + at - 8) % ROOM];
    return n;
}
#endif
