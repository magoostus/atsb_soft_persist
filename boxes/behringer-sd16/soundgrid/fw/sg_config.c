/* Copyright (c) 2026 Norman Alié and the OpenStagebox contributors
 * SD16 port: Rieger Gergő
 * Partly a port of WavesProtocol, Copyright (c) 2026 shaneyake, MIT licence: THIRD_PARTY_NOTICES.md */
/* The stored stream.set_config: reading its entries, which streams are taken, and the registers of the audio
 * block (rtl/audio/audio.v) that follow from it. No I/O: writes go through sg_audio_reg(). See sg.h for the
 * limits of the audio block. */
#include "audio_regs.h"
#include "box.h"
#include "sg_config.h"
#include "identity.h"
#include "util.h"

void cfg_begin(const sg_t *s, struct cfg_it *it)
{
    it->b = s->cfg; it->len = s->cfg_len; it->off = 44; it->i = 0;
    it->ntx = it->len >= 44 ? half(s->cfg + 40) : 0;
    it->nrx = it->len >= 44 ? half(s->cfg + 42) : 0;
}
/* Next TX entry: `e` points to its 20 fixed bytes, followed by n u16 channels. */
int cfg_next_tx(struct cfg_it *it, const uint8_t **e, unsigned *n)
{
    if (it->i >= it->ntx || it->off + 20 > it->len) return 0;
    *e = it->b + it->off; *n = half(*e + 18);
    unsigned size = (20 + 2 * *n + 3) & ~3u;
    if (it->off + 20 + 2 * *n > it->len) return 0;
    it->off += size; it->i++;
    return 1;
}
/* Next RX entry (after all the TX ones): 16 fixed bytes then n pairs of u16. */
int cfg_next_rx(struct cfg_it *it, const uint8_t **e, unsigned *n)
{
    if (it->i < it->ntx || it->i >= it->ntx + it->nrx || it->off + 16 > it->len) return 0;
    *e = it->b + it->off; *n = half(*e + 14);
    if (it->off + 16 + 4 * *n > it->len) return 0;
    it->off += 16 + 4 * *n; it->i++;
    return 1;
}
void cfg_skip_tx(struct cfg_it *it)
{
    const uint8_t *e; unsigned n;
    while (it->i < it->ntx && cfg_next_tx(it, &e, &n)) ;
}

/* Packet size of a stream that the audio block knows (8, 16 or 32): 2-bit code of register 18 (0: 8, 1: 16, 2: 32),
 * otherwise 3. Each stream has its own: the LV1 server follows its network buffer, the SoundGrid driver of the PC
 * stays at 32. */
static unsigned fpp_code(unsigned f) { return f == 8 ? 0 : f == 16 ? 1 : f == 32 ? 2 : 3; }

/* Above 50 kHz 16 inputs take 63 Mb/s at worst, and two receivers of all of them do not fit in 100 Mb/s. So one receiver
 * comes first, and another, a recorder, gets the streams that still fit. Without this, LV1 could load the wire until
 * the clock streams no longer leave in time, and with them every other device. The first must be the LV1 server, not the
 * driver of a computer that happens to be listed first. In order of weight:
 *  - a receiver that also sends us a stream of a server. Not always there, it takes an output patched from LV1;
 *  - one that waits less than 160 samples: the driver of a computer never does at these rates, the server does with its smaller buffers;
 *  - the most channels; then the first listed. */
#define DRIVER_LEAST       160
/* A received stream comes from a server: it numbers its channels from 0x0f00 on, a driver from 0. */
static int from_server(const uint8_t *e, unsigned n) { return n && half(e + 16) >= 0x0f00; }

static const uint8_t *first_receiver(const sg_t *s)
{
    struct cfg_it it, in; const uint8_t *e, *f, *best = 0; unsigned n, m, top = 0;
    cfg_begin(s, &it);
    while (cfg_next_tx(&it, &e, &n)) {
        unsigned score = 0;
        if (!n) continue;
        cfg_begin(s, &in);
        while (cfg_next_tx(&in, &f, &m))
            if (m && mac_same(f, e)) { score += m; if (half(f + 14) < DRIVER_LEAST) score |= 0x4000; }
        while (cfg_next_rx(&in, &f, &m))
            if (from_server(f, m) && mac_same(f, e)) score |= 0x8000;
        if (score > top) { top = score; best = e; }
    }
    return best;
}

/* The line, in bytes in the time of 32 samples: 4166 at 96 kHz, twice that at 48. What is left of it is for the frames of the processor,
 * 4 Mb/s; these wait for the audio (tx_hold in rtl/audio/audio.v) and delay it by one frame at most. */
#define LINE_BYTES 4000

/* What a stream of `n` channels and `f` samples takes of it: preamble, header, samples or padding, check sequence, gap. */
static int line_bytes(unsigned n, unsigned f)
{
    return (int)((8 + 48 + (n ? 4 * n * f : 12) + 4 + 12) << (2 - fpp_code(f)));
}

/* 18 channels are the 16 inputs and the pair that the IONIC announces: the same input asked for twice must not fill the
 * wire either.
 * 32 inputs are more than the line has at 96 kHz (98 Mb/s without any header), and twice 32 more than it has at 48 kHz. So with them the first receiver has a limit too,
 * and there is one at every rate: it gets its streams in the order of the list as long as they fit, whole ones only, beside every clock stream. */
#if BOX_WIDE
static int first_takes(struct tx_rule *r, const uint8_t *e, unsigned n)
{
    int b = line_bytes(n, half(e + 12));
    if (b > r->room) return 0;
    r->room -= b;
    return 1;
}
#else
#define first_takes(r, e, n) first_takes_18(r, n)
static int first_takes_18(struct tx_rule *r, unsigned n)
{
    if (r->channels + n > 18) return 0;
    r->channels += n;
    return 1;
}
#endif

/* What the audio block and an Ethernet frame can take. */
static int possible(const uint8_t *e, unsigned n)
{
    unsigned f = half(e + 12);
    return n <= SG_MAX_CH && fpp_code(f) != 3 && 48 + 4 * n * f <= SG_MAXFRAME;
}

void tx_begin(const sg_t *s, struct tx_rule *r)
{
    struct cfg_it it; const uint8_t *e; unsigned n;
    memset(r, 0, sizeof *r);
    r->dst = BOX_WIDE || sg_hi(s) ? first_receiver(s) : 0;
    if (!r->dst) return;
    r->line = LINE_BYTES; r->slots = SG_MAX_TX;
#if BOX_WIDE
    /* The clock streams first, wherever they stand, then the receiver, and what is left is for others. */
    r->line <<= !sg_hi(s);
    cfg_begin(s, &it);
    while (cfg_next_tx(&it, &e, &n)) if (!n && possible(e, n)) { r->line -= line_bytes(n, half(e + 12)); r->slots--; }
    int whole = r->room = r->line;
    cfg_begin(s, &it);
    while (cfg_next_tx(&it, &e, &n)) if (n && possible(e, n) && mac_same(e, r->dst) && first_takes(r, e, n)) r->slots--;
    r->line = r->room;
    r->room = whole;                     /* tx_take() goes through them again */
    return;
#endif
    cfg_begin(s, &it);
    while (cfg_next_tx(&it, &e, &n))
        if (possible(e, n) && (!n || (mac_same(e, r->dst) && first_takes(r, e, n)))) { r->line -= line_bytes(n, half(e + 12)); r->slots--; }
    r->channels = 0;
}

/* The only rule that accepts streams, for the programming of the audio block and for the results of set_config.
 * A transmit stream with no channel is accepted, for any receiver and at any rate: as clock master, LV1 asks for one
 * towards each of them (its clock stream), and a master sends it header-only packets at Fs / fpp. */
int tx_take(struct tx_rule *r, const uint8_t *e, unsigned n)
{
    if (r->taken >= SG_MAX_TX || !possible(e, n)) return 0;
    if (r->dst && n) {
        if (mac_same(e, r->dst)) { if (!first_takes(r, e, n)) return 0; }
        else {
            int b = line_bytes(n, half(e + 12));
            if (r->slots <= 0 || b > r->line) return 0;
            r->slots--; r->line -= b;
        }
    }
    r->taken++;
    return 1;
}
int rx_accepted(const uint8_t *e, unsigned taken)
{
    return taken < SG_MAX_RX && fpp_code(half(e + 10)) < 3;
}

/* Our output for channel `k` of the received stream `e`, SG_NOUT if there is none. An entry has pairs: channel of the stream, announced output. */
static unsigned output_of(const sg_t *s, const uint8_t *e, unsigned k)
{
    unsigned d = 0, o = half(e + 18 + 4 * k);
    while (d < SG_NOUT && sg_id(s)->dac_out[d] != o) d++;
    return d;
}

/* Samples that the outputs play behind the clock: what the streams ask for (sg_config.h), so that all boxes that follow it play together. Not
 * below what a packet needs to be complete and here: its own samples and 0.67 ms for the way. In recordings of LV1 packets of 32 came 38 to 55
 * samples after their date, single ones later. Not above what the 256 dates of the memory hold. Without a wish: 1.7 ms. One time for the whole
 * box: that of the server, and at least the usual one if a computer plays beside it; without a server, the longest. */
unsigned sg_play_wait(const sg_t *s)
{
    struct cfg_it it; const uint8_t *e; unsigned n, taken = 0, wait[2] = { 0, 0 }, usual = 80u << sg_hi(s);
    cfg_begin(s, &it); cfg_skip_tx(&it);
    while (cfg_next_rx(&it, &e, &n)) {
        if (!rx_accepted(e, taken)) continue;
        taken++;
        unsigned k = 0;
        while (k < n && k < SG_MAX_CH && output_of(s, e, k) == SG_NOUT) k++;
        if (k == n || k == SG_MAX_CH) continue;                /* a clock, or nothing for an output of ours: it has no say */
        unsigned f = half(e + 10), w = half(e + 12), least = f + (32u << sg_hi(s)), most = 255 - f, *of = &wait[from_server(e, n)];
        w = !w ? usual : w < least ? least : w > most ? most : w;
        if (w > *of) *of = w;
    }
    if (wait[1]) return wait[0] && wait[1] < usual ? usual : wait[1];
    return wait[0] ? wait[0] : usual;
}

unsigned sg_audio_program(const sg_t *s, uint32_t token, unsigned test)
{
    static const uint8_t sghdr[14] = { 0x01,0x05,0x03,0x00,0x01,0x10,0x01,0x00,0x01,0x00,0x00,0x00,0x00,0x00 };
    struct cfg_it it; const uint8_t *e; unsigned n, ntx = 0, nrx = 0, last = SG_MAX_TX, slot;
    struct tx_rule rule;
    sg_audio_reg(0, 0);                                   /* reception off */
    for (unsigned i = 0; i < SG_HW_TX; i++) sg_audio_reg(AR_TX + i, 0);   /* transmission off */
    for (unsigned i = 4; i < 8; i++) sg_audio_reg(i, 0);
    if (!token || token != s->token || (sg_hi(s) && !sg_fast(s))) {
        sg_audio_reg(0, test << 8);
        return 0;
    }
    unsigned lgs = 0;                                     /* register 18 */
    cfg_begin(s, &it); tx_begin(s, &rule);
    /* Slave not locked yet: our dates are not the master's, the receiver would drop or misplace our packets. Nothing is
     * sent; audio_follow programs the block again at the lock. */
    while (sg_clock_state(s) != 2 && cfg_next_tx(&it, &e, &n)) {
        if (!tx_take(&rule, e, n)) continue;
        unsigned fpp = half(e + 12);
        /* The audio block sends the packets that are due in the order of its slots. A recorder beside the server gets them from the last one
         * down, so that neither the server nor the clock waits for it. */
        slot = rule.dst && n && !mac_same(e, rule.dst) ? --last : ntx - (SG_MAX_TX - last);
        lgs |= fpp_code(fpp) << (2 * slot);
        _Alignas(4) uint8_t h[48];
        memset(h, 0, sizeof h);
        mac_copy(h, e); mac_copy(h + 6, s->mac); h[12] = 0x89; h[13] = 0x08;
        memcpy(h + 14, sghdr, 14);
        put_halves(h + 28, token);
        put_half(h + 44, fpp); put_half(h + 46, half(e + 8));   /* the number of the stream at the receiver: field +8 of the entry */
        for (unsigned k = 0; k < 48; k++) sg_audio_reg(13, slot << 14 | k << 8 | h[k]);
#if BOX_WIDE
        for (unsigned k = 0; k < n; k += 4) {
            uint32_t four = 0;
            for (unsigned j = 0; j < 4; j++) {
                unsigned i = k + j < n ? half(e + 20 + 2 * (k + j)) : SG_NPRE;
                four |= (i < BOX_INPUTS ? i : AR_SILENT) << 8 * j;
            }
            sg_audio_reg(AR_TX_MAP(slot, k >> 2), four);
        }
#else
        uint32_t in[2] = { 0, 0 }, sil = 0;                 /* inputs of channels 1 to 8, 9 to 16; silent channels */
        for (unsigned k = 0; k < 16; k++) {
            unsigned i = k < n ? half(e + 20 + 2 * k) : SG_NPRE;
            if (i < BOX_INPUTS && i < sg_id(s)->inputs) in[k >> 3] |= (uint32_t)i << (4 * (k & 7)); else sil |= 1u << k;
        }
        sg_audio_reg(14 + slot, in[0]); sg_audio_reg(19 + slot, in[1]); sg_audio_reg(23 + slot, sil);
#endif
        sg_audio_reg(AR_TX + slot, AR_TX_ON | n);
        ntx++;
    }
    cfg_skip_tx(&it);
    for (unsigned k = 0; k < AR_PLACES; k++) sg_audio_reg(12, k << 4);            /* map emptied */
    while (cfg_next_rx(&it, &e, &n)) {
        if (!rx_accepted(e, nrx)) continue;
        lgs |= fpp_code(half(e + 10)) << (AR_RX_SIZE + 2 * nrx);
        sg_audio_reg(4 + nrx, 0x80000000u | (uint32_t)(half(e + 6) & 0x7f) << 24 |
                     (uint32_t)e[3] | (uint32_t)e[4] << 8 | (uint32_t)e[5] << 16);
        for (unsigned k = 0; k < n && k < SG_MAX_CH; k++) {
            unsigned d = output_of(s, e, k);                  /* rank = position; bit 3 of the output is bit 10 */
            if (d < SG_NOUT) sg_audio_reg(12, (d & 8) << (AR_FAR + 1) | nrx << AR_STREAM | k << 4 | 8 | (d & 7));
        }
        nrx++;
    }
    sg_audio_reg(3, token);
    sg_audio_reg(1, sg_audio_offset(s));
    sg_audio_reg(18, lgs);
    sg_audio_reg(2, sg_play_wait(s));                     /* a packet that comes later is a gap and is counted (rtl/audio/rx_stat.v) */
    sg_audio_reg(0, 1 | test << 8);
    return ntx << 8 | nrx;
}
