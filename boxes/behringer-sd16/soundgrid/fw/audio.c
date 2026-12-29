/* Copyright (c) 2026 Norman Alié and the OpenStagebox contributors
 * SD16 port: Rieger Gergő */
/* Following the audio block. See audio.h.
 *
 * Configuration switch (https://github.com/normanalie/OpenStagebox/issues/5). A new
 * stream.set_config does not touch the audio block: the
 * configuration that is running stays in it and keeps sending and receiving until the date of
 * the next one (activate_config as clock master; the master's beacon as slave,
 * sg.c). A little before that date, the next configuration is computed in RAM:
 * sg_audio_program writes through sg_audio_reg, which keeps the registers and lists the header
 * bytes that differ from what the block holds.
 *
 * What is received goes through one of the two receive sets of the block, each with its token, its streams and its map: rx_open() writes the
 * next configuration into the one that is closed, whole, before the date. From then on both are open, and the token of a packet says which one it goes
 * through: the last packets of the old configuration arrive after the date, the first of the new one soon behind them, and all of them are played by
 * their own map. The old set is closed when nothing of it can be in time any more: as long after the switch as the outputs wait.
 *
 * For what is sent, the processor then waits for the date and writes
 * that list in the gap between the last packets of the old configuration (dated date - fpp, they
 * leave at date - 1: the date is a multiple of 512, so every stream sends then) and the first
 * packet that either configuration would send next (at date + fpp - 1, fpp the smallest of the
 * streams on, old or new: packet sizes are per stream, register 18).
 * Packet dates come from the hardware, on the master's grid: the first packet with the new token
 * is the one dated exactly at the switch.
 *
 * The block reads the header of a stream while a packet of that stream goes out, so a header is
 * written in that gap, or at once if the stream is off, or after the emission has been cut and
 * the packet on the wire has left (every other change: first programming, sample rate, clock
 * role, test signal, or a switch seen too late). In the gap, each stream gets its changed header
 * bytes, its channels and its switch-on, then its token last: a packet that would leave before
 * the end carries the old token and is not taken for one of the new configuration. Register 18
 * (packet sizes) is written first: the hardware reads it for every packet, and none is on the
 * wire then. The processor does about 4 million instructions a second, which is why the list is
 * made in advance (measured in the full-system simulation, make test-top). When the gap is too
 * short for the writes (8 samples per packet with several streams), the emission is cut first:
 * the first packet of the new configuration may be lost, never a packet with a wrong header. */
#include "audio.h"
#include "audio_regs.h"
#include "util.h"

/* Samples, counted from the switch date: write once the last old packets have left (wire(),
 * from date - 1: two streams of 8 channels and 16 samples take about 5 samples); SW_WRITE
 * samples are kept for the writes before the next packet leaves, else the emission is cut first. */
#define SW_WRITE 5                     /* at 48 kHz: 100 us. Twice as many samples at 96 kHz */
/* Before the date: list made, then wait. 8 ms: the list takes 3.9 ms for 3 or 4 streams at 48 kHz, the usual case with
 * LV1, and 4.8 ms at 96 kHz, where the one receiver is chosen among 6 streams (measured in the full-system simulation). */
#define SW_PREP(rate) ((rate) / (BOX_WIDE ? 62 : 125))   /* 16 ms for the wide block, with twice the streams */
#define NREG AR_COUNT

/* Registers of the audio block (rtl/audio/audio.v): what it holds (hw_reg) and what the next
 * configuration needs (nx_reg), its reception map (register 12 is the write port of the map),
 * and the transmit headers it holds (register 13 is the write port of the header memory). */
static uint32_t hw_reg[NREG], nx_reg[NREG];       /* hw_reg: all written by the first programming */
static uint8_t hw_hdr[48 * SG_MAX_TX];            /* streams announced to LV1 only */
static uint8_t nx_map[AR_PLACES];                        /* bits 3:0 of register 12, and its bit 10 (outputs 9 to 12) in bit 4 */
/* Header writes of the next configuration, in order: register 13 values; TX_ON + t stands for
 * "channels and switch-on of stream t" (registers 14 + t, 19 + t, 23 + t, then 8 + t). */
#if BOX_WIDE
#define TX_ON 0xfffff0u
typedef uint32_t header_t;                        /* a write of register 13: 3 bits of the stream above the 14 */
typedef uint16_t count_t;
static uint32_t nx_tx[AR_TX_WORDS * SG_MAX_TX];   /* channels of the transmit streams: they are written with the stream, not kept */
#else
#define TX_ON 0xfff0u
typedef uint16_t header_t;
typedef uint8_t count_t;
#endif
static header_t dl[SG_MAX_TX * 49], tok_dl[4 * SG_MAX_TX];
static count_t dn; static uint8_t tok_n[SG_MAX_TX], all;

void sg_audio_reg(unsigned n, uint32_t v)
{
    unsigned t = v >> 14 & (SG_HW_TX - 1), k = v >> 8 & 63, i = t * 48 + k;
    if (n == 12) { nx_map[v >> 4 & (AR_PLACES - 1)] = (uint8_t)((v & 15) | (v >> AR_FAR & 16)); return; }
    if (n == 13) {
        if (k >= 48 || t >= SG_MAX_TX || (!all && (uint8_t)v == hw_hdr[i])) return;
        if (!(hw_reg[AR_TX + t] & AR_TX_ON)) { audio_hw(13, v); hw_hdr[i] = (uint8_t)v; }   /* stream off: header not read */
        else if (k - 28 < 4) tok_dl[t * 4 + tok_n[t]++] = (header_t)v;            /* token: after switch-on */
        else dl[dn++] = (header_t)v;
        return;
    }
#if BOX_WIDE
    if (n >= AR_TX_MAP(0, 0)) { nx_tx[n - AR_TX_MAP(0, 0)] = v; return; }
#endif
    if (n >= NREG) return;
    nx_reg[n] = v;
    if (n - AR_TX < SG_MAX_TX && v) {                       /* stream switched on: then its token */
        t = n - AR_TX;
        dl[dn++] = (header_t)(TX_ON + t);
        while (tok_n[t]) dl[dn++] = tok_dl[t * 4 + --tok_n[t]];
    }
}

/* The wait of the outputs (register 2) that the configuration in force asks for. It is written when they have faded: the ramp of level.v takes 128
 * samples and a few more to the converter. A longer wait is taken at once, because packets would come too late without it. A shorter one can wait
 * until the wish has not changed for half a second (a quarter above 50 kHz): several changes in a row fade the outputs once, not each time.
 * While the outputs are closed nobody hears the jump: written at once. Later it would be a gap, and the stream would have to settle again (settle.h). */
#define RETIME_SAMPLES 192
#ifndef RETIME_STILL                                     /* shorter in the full-system simulation */
#define RETIME_STILL 24000
#endif
static uint8_t wait_asked;

/* Receive sets: the one that the registers write (rx_set), the date of the last switch, and whether the set of the configuration before it is still open. */
static uint32_t rx_since;
static uint8_t rx_set, rx_both;

static void put(unsigned n, uint32_t v) { audio_hw(n, v); hw_reg[n] = v; }

/* Closes the receive set of the configuration before this one: the next one goes there. */
static void rx_close(void) { audio_hw(30, rx_set ^= 1); rx_both = 0; }

/* Computes the configuration `token`: registers into nx_reg, header writes into dl. */
static unsigned stage(const sg_t *s, uint32_t token, unsigned test, int everything)
{
    memcpy(nx_reg, hw_reg, sizeof nx_reg);
    if (rx_both) rx_close();                              /* another switch right behind the last one */
    dn = 0; memset(tok_n, 0, sizeof tok_n); all = (uint8_t)everything;
    return sg_audio_program(s, token, test);
}

/* Writes the staged configuration into the closed receive set, and opens it with its token. Register 18 has the packet sizes of what is sent too: they stay. */
static void rx_open(void)
{
    put(18, (hw_reg[18] & ((1u << AR_RX_SIZE) - 1)) | (nx_reg[18] >> AR_RX_SIZE << AR_RX_SIZE));
    for (unsigned i = 4; i < 8; i++) put(i, nx_reg[i]);
    for (unsigned k = 0; k < AR_PLACES; k++) audio_hw(12, (nx_map[k] & 16u) << AR_FAR | k << 4 | (nx_map[k] & 15u));
    if (nx_reg[0] & 1) put(3, nx_reg[3]);                 /* nothing to receive: the token there is that of the set that plays */
}

/* Writes the rest of the staged configuration: packet sizes, offset, header list with the channels and the switch-on of every stream, then the
 * registers of all streams, which switches off those that are not in it (rewriting the others is harmless), delay, reception switch-on. */
static void commit(void)
{
    put(18, nx_reg[18]);
    /* Offset before any stream is switched on: otherwise the first packet leaves dated with the local counter
     * (seen on the SD8 when a slave locked: a packet off by 171 million samples, and the server in error). */
    put(1, nx_reg[1]);
    for (unsigned i = 0; i < dn; i++) {
        unsigned e = dl[i];
#if BOX_WIDE
        if (e >= TX_ON) {
            e -= TX_ON;
            for (unsigned k = 0; 4 * k < (nx_reg[AR_TX + e] & AR_TX_COUNT); k++) audio_hw(AR_TX_MAP(e, k), nx_tx[AR_TX_WORDS * e + k]);
            put(AR_TX + e, nx_reg[AR_TX + e]);
            continue;
        }
#else
        if (e >= TX_ON) { e -= TX_ON; put(14 + e, nx_reg[14 + e]); put(19 + e, nx_reg[19 + e]);
                            put(23 + e, nx_reg[23 + e]); put(8 + e, nx_reg[8 + e]); continue; }
#endif
        audio_hw(13, e);
        hw_hdr[(e >> 14) * 48 + (e >> 8 & 63)] = (uint8_t)e;
    }
    for (unsigned n = AR_TX; n < NREG; n++) if (n != 12 && n != 13) put(n, nx_reg[n]);        /* not the write ports of the map and the headers */
    /* While something plays, another wait would be a jump in the sound: audio_retime() writes it. */
    if (!(hw_reg[0] & 1)) put(2, nx_reg[2]);
    put(0, nx_reg[0]);
    wait_asked = (uint8_t)nx_reg[2];
    rx_since = sg_now(); rx_both = 1;
}

int audio_retime(int playing)
{
    static uint32_t since;
    static uint8_t asked, fading;
    uint32_t now = sg_now();
    if (wait_asked == hw_reg[2]) { asked = wait_asked; return fading = 0; }
    if (playing) {
        if (!fading) {
            if (asked != wait_asked) { asked = wait_asked; since = now; }
            if (wait_asked < hw_reg[2] && now - since < RETIME_STILL) return 0;
            fading = 1; since = now;
        }
        if (now - since < RETIME_SAMPLES) return 1;
    }
    put(2, wait_asked);
    return fading = 0;
}

static void tx_off(void) { for (unsigned t = 0; t < SG_HW_TX; t++) put(AR_TX + t, 0); }

/* Samples per packet of transmit stream t in a register image (register 18: 0, 1, 2 for 8, 16, 32;
 * 3 counts as 1, as in the hardware). */
static unsigned fpp(const uint32_t *r, unsigned t)
{
    unsigned g = r[18] >> 2 * t & 3;
    return 8u << (g == 3 ? 1 : g);
}

/* Samples that the packets sent together at one date take on the wire, rounded up: preamble,
 * 48 bytes of header, the samples (4 bytes each; a packet with no channel is padded to 60 bytes),
 * check sequence and gap, at 100 Mb/s. */
static uint32_t wire(const uint32_t *r, uint32_t rate)
{
    uint32_t bytes = 0;
    for (unsigned t = 0; t < SG_HW_TX; t++)
        if (r[AR_TX + t] & AR_TX_ON) bytes += 8 + 48 + ((r[AR_TX + t] & AR_TX_COUNT) ? 4 * (r[AR_TX + t] & AR_TX_COUNT) * fpp(r, t) : 12) + 4 + 12;
    return (bytes * (rate / 100) + 124999) / 125000;
}

/* Smallest packet size of the streams on, old or new: the next packet leaves fpp - 1 after the date. */
static uint32_t gap(void)
{
    uint32_t g = 32;
    for (unsigned t = 0; t < SG_HW_TX; t++) {
        if (hw_reg[AR_TX + t] & AR_TX_ON && fpp(hw_reg, t) < g) g = fpp(hw_reg, t);
        if (nx_reg[AR_TX + t] & AR_TX_ON && fpp(nx_reg, t) < g) g = fpp(nx_reg, t);
    }
    return g;
}

static void report(unsigned r)
{
    con_val("audio: sent ", r >> 8, 1); con_val(" received ", r & 0xff, 1); con_putc('\n');
}

int audio_follow(sg_t *s, unsigned test)
{
    static uint32_t k_run, k_rate, off;
    static uint16_t k_test;
    static uint8_t k_role, done;
    unsigned role = s->is_master | (sg_clock_state(s) == 1) << 1;   /* locked: transmission allowed */
    uint32_t tok, at;
    int same = done && s->rate == k_rate && role == k_role && test == k_test;
    int due = same && sg_switch_pending(s, &tok, &at) && (int32_t)(at - sg_now()) <= (int32_t)SW_PREP(s->rate);

    if (due || (same && s->running != k_run)) {
        /* A switch: on its date, prepare, wait, write in the gap. Seen after its date (main loop
         * busy, or a slave starting on the master's beacon): cut the emission, let the packet on
         * the wire leave, write. Reception keeps running in every case. */
        uint32_t late = 0xffff;
        if (!due) tok = s->running;
        unsigned r = stage(s, tok, test, 0);
        rx_open();
        uint32_t after = wire(hw_reg, s->rate);
        if (due) {
            while ((int32_t)(sg_now() - at) < (int32_t)after) ;
            late = sg_now() - at;
            sg_running(s, at);
        }
        if (late + (SW_WRITE << sg_hi(s)) > gap() - 1) {
            tx_off();
            for (uint32_t t0 = sg_now(); sg_now() - t0 < after; ) ;
        }
        commit();
        k_run = s->running; off = hw_reg[1];
        con_val("switch ", tok, 8); con_val(" +", late, 4); con_putc(' ');
        report(r);
        return 0;
    }
    if (!same) {
        int relock = done && role != k_role;            /* the PLL adjusts: output muted while it locks */
        /* cut everything, then let the packet in progress finish (1 ms) before writing the tables again */
        put(0, 0); tx_off();
        for (uint32_t t0 = audio_ms(); audio_ms() - t0 < 2; ) ;
        rx_close(); rx_close();                        /* both */
        unsigned r = stage(s, s->running, test, !done);
        rx_open();
        commit();
        done = 1; k_run = s->running; k_rate = s->rate; k_role = (uint8_t)role; k_test = (uint16_t)test;
        off = hw_reg[1];
        report(r);
        return relock;
    }
    if (rx_both && sg_now() - rx_since >= hw_reg[2]) rx_close();
    uint32_t o = sg_audio_offset(s);
    int32_t slack = 8 << sg_hi(s);
    if ((int32_t)(o - off) > slack || (int32_t)(off - o) > slack) { off = o; put(1, o); }
    return 0;
}
