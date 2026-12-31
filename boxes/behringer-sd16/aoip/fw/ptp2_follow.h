// Copyright (c) 2026 Rieger Gergő and the ATSB contributors
// DL32 PLL8 extensions by the ATSB soft persistence fork.
/* DL32 external PTPv2 clock, included once by clock.c.
 * UDP/IPv4 domain 0, E2E. Also feeds bridge.h. Packet validation and
 * source quality are v2-specific. Complete samples feed the same PI loop
 * and the same physical sample counter as the v1 clock. */
#include "msg.h"

#ifndef P2_DELAY_MS
#define P2_DELAY_MS 1000u  /* reduced only in the board simulation */
#endif
static struct {
    uint8_t valid, rank[16], port_id[10], mac[6];
    uint8_t pending, have_sync, answered, port, probe;
    uint32_t latest, asked;
    uint16_t seq;
    uint32_t ann, timeout, answer, spacing;
    uint64_t arrived;
    int32_t correction;
} p2;
static uint8_t using_v2;
static uint16_t v2_request;  /* never reset on a change of leader */
static void take(void);
static void bridge_clear(void);
static void bridge_net(unsigned i,uint32_t ms);
static void bridge_sync(ptp1_msg_t *m,uint64_t at,uint32_t ms,unsigned version);
static int bridge_announce(const uint8_t *p,uint32_t ms,uint32_t timeout);
static int bridge_reply(const udp_in_t *in);

static void p2_clear(void)
{
    using_v2 = dev.ptp2;
    memset(&p2, 0, sizeof p2);
    memset(clk.gm, 0, 8);
    clk.v2port = 0;
    clk.other = 0;
}

static int p2_mode(void)
{
    if (using_v2 != dev.ptp2) clock_reset();
    return using_v2;
}

/* Correction is signed scaled nanoseconds, with 16 fractional bits.
 * Network offsets above half a second are outside this receiver's profile. */
static int p2_stamp(ptp1_msg_t *m, const uint8_t *p, int32_t corr)
{
    uint32_t ns = rd32(p+6);
    if (ns >= 1000000000u || rd16(p)) return 0;
    m->sec = rd32(p+2);
    int32_t n = (int32_t)ns + corr;
    if (n < 0) { n += 1000000000; m->sec--; }
    if (n >= 1000000000) { n -= 1000000000; m->sec++; }
    m->ns = (uint32_t)n;
    return 1;
}

/* Compare Announce quality fields in wire order, then sourcePortIdentity.
 * Prefer A for an otherwise identical source on both links. Reacquire on
 * a change of source, link or grandmaster, even behind the same boundary. */
static void p2_announce(const udp_in_t *in, uint32_t ms)
{
    const uint8_t *p = in->data;
    if (p[48] == 255 || rd16(p+61) >= 255 || !memcmp(p+53,dev.id,8)) return;
    int k = (int8_t)p[33];
    uint32_t timeout = k >= 0 && k <= 3 ? 3000u << k : k < 0 ? 3000u : 6000u;
#ifdef BR_ANN_TIMEOUT
    if (using_v2 >= 2) timeout=BR_ANN_TIMEOUT;
#endif
    if (using_v2 >= 2 && !bridge_announce(p,ms,timeout)) return;
    int same = p2.valid && p2.port == net.port && !memcmp(p2.port_id,p+20,10);
    if (p2.valid && !same && ms-p2.ann < p2.timeout) {
        int r = memcmp(p+47,p2.rank,16);
        if (!r) r = memcmp(p+20,p2.port_id,10);
        if (r > 0 || (!r && net.port >= p2.port)) return;
    }
    if (!same || memcmp(clk.gm,p+53,8)) {
        if (using_v2 == 1) { clock_reset(); src = net.port; }
        else memset(&p2,0,sizeof p2);
        p2.port = net.port;
        p2.valid = 1;
        p2.spacing = P2_DELAY_MS;
        memcpy(p2.port_id,p+20,10);
        memcpy(p2.mac,in->mac,6);
        memcpy(clk.gm,p+53,8);
        memcpy(clk.v2parent,p+20,8);
        clk.v2port=(uint8_t)(net.port+1);
    }
    memcpy(p2.rank,p+47,16);
    p2.ann = ms;
    p2.timeout = timeout;
}

static void p2_take(void)
{
    take();
    if (follow.has_src) {
        memcpy(clk.leader,p2.mac,6);
        memcpy(clk.leader+6,p2.port_id+8,2);
    }
    /* A one-way estimate is never sufficient to open the audio path. */
    if (!p2.answered) clk.locked = 0;
}

static int p2_packet(const udp_in_t *in, uint32_t ms)
{
    const uint8_t *p = in->data;
    if (!side[net.port].up || in->len < 34 || (p[1]&15) != 2 || p[4] ||
        !rd16(p+28) || !memcmp(p+20,dev.id,8)) return 0;
    unsigned size = rd16(p+2), kind = p[0], seq = rd16(p+30);
    if (size > in->len || in->at != (kind <= 1 ? PORT_PTP_EVENT : PORT_PTP_GENERAL)) return 0;
    if (kind == 11 && size >= 64) { p2_announce(in,ms); return 0; }
    if (kind == 1 && size >= 44 && using_v2 >= 2) return bridge_reply(in);
    if (!p2.valid || net.port != p2.port || memcmp(p+20,p2.port_id,10) || size < 44 ||
        ms-p2.ann >= p2.timeout) return 0;
    int64_t wide = (int64_t)(int32_t)rd32(p+8)*65536 + rd16(p+12);
    if (wide > 500000000 || wide < -500000000) return 0;
    int32_t c = (int32_t)wide;
    ptp1_msg_t m = {0};
    memcpy(m.source,p2.port_id,8);
    m.seq = seq;
    uint64_t at = in->pos;
    if (kind == 0) {
        if ((p2.have_sync || p2.pending) && (using_v2==1 || ms-p2.latest<FOLLOW_LOST_MS) && (int16_t)(seq-p2.seq) <= 0) return 0;
        p2.seq = (uint16_t)seq;
        p2.pending = (p[6]&2) != 0;
        if (p2.pending) { p2.arrived = at; p2.correction = c; return 0; }
    } else if (kind == 8) {
        if (!p2.pending || p2.seq != seq) return 0;
        p2.pending = 0;
        at = p2.arrived;
        c += p2.correction;
    } else if (kind == 9) {
        if (size < 54 || memcmp(p+44,dev.id,8) || rd16(p+52) != p2.port+1u || !p2_stamp(&m,p+34,-c)) return 0;
        if (using_v2 >= 2 && p2.probe && seq == v2_request) {
            dev.ptpc[5+2*p2.port]++;
            p2.probe = 0;
            p2.answered = 1;
            p2.answer = ms;
            return 0;
        }
        if ((using_v2 >= 2 && clk.ref != 2) || !follow.has_req || seq != follow.req_seq) return 0;
        m.kind = PTP1_DELAY_RESP;
        p2.answer = ms;
        p2.answered = 1;
        p2.spacing = p[33] <= 3 ? P2_DELAY_MS << p[33] : P2_DELAY_MS;
        follow_msg(&follow,&m,at,ms);
        return 0;
    } else return 0;
    if (!p2_stamp(&m,p+34,c)) return 0;
    /* Only a complete Sync renews the watchdog. Missing Follow_Up must
     * not keep stale time alive. Use the original hardware RX stamp. */
    m.kind = PTP1_SYNC;
    p2.have_sync = 1;
    p2.latest = ms;
    if (using_v2 >= 2) { bridge_sync(&m,at,ms,2); return 0; }
    follow_msg(&follow,&m,at,ms);
    p2_take();
    return 0;
}

static int p2_tick(uint32_t ms)
{
    if (!p2.valid) return 0;
    if (!side[src].up || ms-p2.ann >= p2.timeout ||
        (p2.have_sync && ms-follow.heard > FOLLOW_LOST_MS) ||
        (p2.answered && ms-p2.answer > 4*p2.spacing)) {
        clock_reset();
        return 0;
    }
    if (!p2.have_sync || ms-follow.asked < p2.spacing || !follow_tick(&follow,ms)) return 0;
    net_use(src);
    uint8_t *p = udp_data();
    memset(p,0,44);
    p[0] = 1; p[1] = 2; p[3] = 44;
    memcpy(p+20,dev.id,8);
    p[29] = (uint8_t)(src+1u);
    delay_asked(1);
    follow.req_seq = ++v2_request;
    p[30] = (uint8_t)(v2_request >> 8); p[31] = (uint8_t)v2_request;
    p[32] = 1; p[33] = 0x7f;
    udp_group(GROUP_PTP,PORT_PTP_EVENT,PORT_PTP_EVENT,44);
    net_use(SIDE_A);
    went = 0;
    return 2;
}
