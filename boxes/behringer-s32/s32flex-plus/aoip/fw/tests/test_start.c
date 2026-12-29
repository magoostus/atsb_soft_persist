/* Copyright (c) 2026 S32 AoIP port contributors
 * License: PolyForm Noncommercial 1.0.0.
 *
 * The whole program on the computer (s32_main.c and all that it needs but s32_board.c, s32_hal.c and s32_usb.c), with a board that notes what is done to it and when. What must never
 * change: 48 V off, outputs muted until a stream has settled under a locked clock and while MUTE ALL is held, and the order in which converters and PHYs are released, at the start and when the rate changes.
 *
 * The registers of the gateware do not answer at first, as while its PLL has not locked: nothing may be written then, and the levels, which cannot be read back, must arrive all the same.
 *
 * What is kept in the flash (flash_model.h) comes into force at the start and changes nothing of that: the converters begin at 48 kHz and go to the kept rate as for a controller. MUTE ALL held from power-on
 * clears it, and all LEDs say so until the flash is empty. Nothing is written with a computer at the USB socket or without a clock. And one network on both ports in place of two, which begins with
 * the PHYs in reset; there the gateware gets a sign of life at least every half second also while the flash is erased, when the clock of the program stands still (`stood`).
 *
 * Time passes with each register read or written, 20 us as on the box. usage: test_start [-v] */
#include "clock.h"
#include "device.h"
#include "flash_model.h"
#include "hal.h"
#include "info.h"
#include "net.h"
#include "s32_board.h"
#include "s32_chain.h"
#include "s32_fault.h"
#include "s32_flash.h"
#include "s32_preamp.h"
#include "s32_save.h"
#include "sg.h"
#include "sg_gain.h"
#include "web_state.h"
#include <assert.h>
#include <setjmp.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/mman.h>
#include <sys/wait.h>
#include <unistd.h>

int s32_main(void);                      /* main() of s32_main.c (Makefile) */

static uint64_t us;
static uint32_t reg[64], end_ms, cable = 1;
static uint32_t deaf_ms = 560;           /* until then a read gives 0 and a write is lost. The program finds the FPGA at 500 ms */
static unsigned lost;
static int deaf(void) { return us < 1000ull * deaf_ms; }
static jmp_buf over;
static int verbose, muted = 1;
static unsigned frames;

/* ---- what is noted */
enum what { INIT, PREAMPS, MUTE, OPEN, CONVERTERS, CLKCTL, RATE, UNLOCK, MAC, AUDIO, KINDS };
static struct { enum what what; uint32_t ms, v; } notes[4000];
static unsigned n_notes;
static void note(enum what what, uint32_t v)
{
    static const char *const names[KINDS] = { "init", "preamps", "mute", "open", "converters", "clkctl", "rate", "unlock", "mac", "audio" };
    assert(n_notes < 4000);
    notes[n_notes].what = what; notes[n_notes].ms = (uint32_t)(us / 1000); notes[n_notes++].v = v;
    if (verbose) printf("%8.3f %-10s %x\n", (double)us / 1000, names[what], v);
}
/* The first note of a kind with value `v` from note `at` on. */
static unsigned find(unsigned at, enum what what, uint32_t v)
{
    while (at < n_notes && !(notes[at].what == what && notes[at].v == v)) at++;
    assert(at < n_notes);
    return at;
}

/* No clock moves while something could be heard: the soft mute is on and the relay open, and the digital level of all outputs is 0 (outputs_pause()). */
static uint16_t level[48];
static int silence(void)
{
    for (unsigned ch = 32; ch < 48; ch++) if (level[ch]) return 0;
    return muted;
}

/* ---- the board */
uint32_t s32_millis(void) { us++; if (us / 1000 >= end_ms) longjmp(over, 1); return (uint32_t)(us / 1000); }
uint32_t s32_micros(void) { return (uint32_t)us++; }
void s32_usb_poll(void) { us += 10; }
void s32_usb_init(void) { }
static int host;                         /* a computer is at the USB socket */
int s32_usb_host(void) { return host; }
void s32_board_systick_init(void) { }
void s32_board_init(void) { assert(!model_open()); note(INIT, 0); }       /* the flash is locked before anything else is done */
int s32_board_fpga_load(void) { us += 500000; return 1; }
void s32_board_delay_ms(uint32_t ms) { us += 1000 * ms; }
uint32_t s32_board_uid_word(unsigned i) { return 0x1234567u * (i + 1); }
void s32_board_uid_mac(uint8_t mac[6]) { memcpy(mac, "\x02\x53\x11\x22\x33\x44", 6); }
static uint8_t leds;
void s32_board_leds(uint8_t mask) { leds = mask; }
unsigned s32_board_reset_cause(void) { return 8; }
static unsigned faults;
unsigned s32_faults(void) { return faults; }
static int crashed;
int s32_fault_pause(void) { return crashed; }
/* MUTE ALL: a knock of 5 ms, then held for 5 s with a hand that is not still at both ends. */
enum { KNOCK = 47000, PRESS = 50000, RELEASE = 55000 };
static uint32_t held_ms;                 /* another box: held from power-on until then */
int s32_board_mute_all(void)
{
    uint32_t t = (uint32_t)(us / 1000);
    if (held_ms) return t < held_ms;
    if ((t >= PRESS && t < PRESS + 8) || (t >= RELEASE && t < RELEASE + 8)) return (int)(t & 1);
    return (t >= KNOCK && t < KNOCK + 5) || (t >= PRESS && t < RELEASE);
}
uint32_t s32_board_pins(unsigned port) { return port; }
uint32_t s32_board_memory(void) { return 0x00300100; }
void s32_console_putc(char c) { if (verbose) putchar(c); }
/* Asked once a turn of the main loop: what comes from outside comes here. */
static int silent;
static void (*scene)(uint32_t ms);       /* another box: what happens to it, in place of the story below */
int s32_console_getc(void)
{
    if (scene) { scene((uint32_t)(us / 1000)); return -1; }
    static unsigned step;
    uint32_t ms = (uint32_t)(us / 1000);
    if (step == 0 && ms >= 40000) { step++; dev.next_rate = &rates[RATE_96]; }          /* a controller */
    if (step == 1 && ms >= 51000) {                                                     /* the web page and a controller, while the button is held: nothing opens */
        step++; assert(web_mute_all() && muted);
        for (unsigned ch = 32; ch < 48; ch++) { sg_out_full(ch - 32, 1); sg_level(ch, SG_LEVEL_0DB); }
        dev.next_rate = &rates[RATE_48];
    }
    if (step == 2 && ms >= 53000) { step++; dev.next_rate = &rates[RATE_96]; }
    if (ms >= PRESS + 60 && ms < RELEASE) { assert(web_mute_all() && muted); for (unsigned ch = 32; ch < 48; ch++) assert(!level[ch]); }
    if (step == 3 && ms >= 60000) { step++; assert(!web_mute_all()); sg_phantom_set(4, 1); }                     /* the web page, confirmed */
    if (step == 4 && ms >= 65000) { step++; sg_phantom_set(4, 0); }
    if (step == 5 && ms >= 70000) { step++; silent = 1; end_ms = UINT32_MAX; }           /* the sender has gone */
    if (step == 6 && ms >= 72000) { step++; sg_identify(&dev, ms); }                     /* somebody looks for the box: all LEDs for 10 s */
    /* Then 27 days in steps of 3 with the loop running between them. The LEDs still say what is there, port A alone and nothing received: no date of the start or of that request seems to be in the future. */
    enum { DAYS_3 = 3 * 86400000, NOTHING_ON_B = 3 << 2 };
    static uint32_t next = 83000;
    if (step >= 7 && ms >= next) {
        assert(reg[R_LED / 4] == NOTHING_ON_B && !dev.identify_until);
        if (++step > 7 + 9) end_ms = ms;
        else { us += DAYS_3 * 1000ull; next = ms + DAYS_3 + 1000; }
    }
    return -1;
}
void s32_board_converters_init(int dbl)
{
    if (deaf()) return;
    assert(reg[R_CLKCTL / 4] & S32_CLK_CONV);            /* in reset they hear nothing */
    assert(silence() && !(reg[R_CLKCTL / 4] & S32_CLK_DBL) == !dbl);
    note(CONVERTERS, (uint32_t)dbl);
}
void s32_board_outputs_mute(int mute)
{
    if (mute == muted) return;
    muted = mute; us += 20000;
    note(mute ? MUTE : OPEN, 0);
}
static uint8_t settings[32];
void s32_board_preamp_write(const uint8_t s[32])
{
    uint32_t p48 = 0;
    memcpy(settings, s, 32);
    for (unsigned i = 0; i < 32; i++) if (s[i] & S32_PREAMP_PHANTOM) p48 |= 1u << i;
    note(PREAMPS, p48);
}

/* ---- the FPGA, as far as the program looks at it */
static uint32_t asked_ms;                /* the last write of R_NETWORK, by which the gateware knows that the program runs */
static uint64_t stood, sign_at, sign_stood, sign_gap;      /* us: that the flash has held up the processor; the last such write in real time, `stood` then, and the longest pause with an erase in it */
static void holds_up(uint32_t t) { stood += t; }
uint32_t s32_reg_read(unsigned off)
{
    us += 20;
    uint32_t hz = reg[R_ST / 4] ? reg[R_ST / 4] : 48000;
    if (deaf()) return 0;
    switch (off) {
    case R_STATUS: return cable | 6u << 16;
    case R_NETWORK: return (reg[off / 4] & (S32_NET_ONE | S32_NET_CLEAR)) | (cable ? S32_NET_CABLE_A : 0) | S32_NET_SHUT_B;
    case R_RX: case R_TX: return 0;
    case R_ST: return (uint32_t)(us * hz / 1000000);
    case R_RATE: return hz;
    case R_PRE: return reg[R_PRE / 4] == PRE_KEY ? 3 : 0;
    case R_ADDA: return 128u << 16;
    case AUD(AUD_CTL): return (reg[AUD(AUD_CTL) / 4] & AUD_RECEIVE) && !silent ? (uint32_t)(us / 333) << 16 : 0;     /* somebody sends all the time */
    case R_MCU_RUN: case R_CLKCTL: case R_MAC_LO: case R_MAC_HI: case R_LED: return reg[off / 4];
    }
    return 0;
}
void s32_reg_write(unsigned off, uint32_t v)
{
    us += 20;
    if (deaf()) { lost++; return; }
    if (off == R_CLKCTL) {
        assert(!(v & S32_CLK_PHY) || reg[R_MAC_LO / 4]);                 /* no PHY before the gateware knows our address */
        assert(silence() || !((v ^ reg[off / 4]) & ~S32_CLK_PHY));       /* the PHYs have no part in the sound */
        note(CLKCTL, v);
    }
    if (off == R_ST) { assert(silence() || v == reg[off / 4]); note(RATE, v); }
    if (off == AUD(AUD_LEVEL)) { assert(v >> 16 < 48); level[v >> 16] = (uint16_t)v; }
    if (off == R_NETWORK) { assert(!((v ^ reg[off / 4]) & S32_NET_ONE) || !(reg[R_CLKCTL / 4] & S32_CLK_PHY)); asked_ms = (uint32_t)(us / 1000);
        if (stood != sign_stood && us + stood - sign_at > sign_gap) sign_gap = us + stood - sign_at;
        sign_at = us + stood; sign_stood = stood;
    }
    if (off == R_PRE) note(UNLOCK, v);
    if (off == R_MAC_LO) note(MAC, v);
    if (off == AUD(AUD_CTL)) note(AUDIO, v);
    if (off < 256) reg[off / 4] = v;
}
void s32_frame_read(uint8_t *buf, unsigned len) { (void)buf; (void)len; assert(!"no frame is there"); }
void s32_frame_write(const uint8_t *buf, unsigned len) { assert(len >= 42 && len <= 1024 && !memcmp(buf + 6, "\x02\x53\x11\x22\x33\x44", 6)); frames++; }

/* Levels of the inputs after the start: 0 dB, and the lowest trim for 17 to 32 (SG_SAFE_FIRST), which goes with relay step 0. */
static void levels_right(void) { for (unsigned ch = 0; ch < 32; ch++) assert(level[ch] == (ch < 16 ? SG_LEVEL_0DB : 7734)); }

/* A gateware that answers only when the program has stopped waiting for it: written again as soon as it is there. In a process of its own, because the program has one set of variables. */
static void late_gateware(void)
{
    int how = 0;
    if (!fork()) {
        deaf_ms = 2500; end_ms = 5000;
        if (!setjmp(over)) s32_main();
        assert(lost > 20 && reg[R_MAC_LO / 4] == 0x22115302u && reg[R_CLKCTL / 4] == (S32_CLK_WCLK | S32_CLK_CONV | S32_CLK_PHY) && muted);
        levels_right();
        exit(0);
    }
    assert(wait(&how) > 0 && how == 0);
}

/* ---- boxes with something in their flash, each in a process of its own; `kept` is the flash from one to the next */
static uint8_t *kept;
static uint64_t *worst;                  /* the longest `sign_gap` of all of them */
static void other_box(void (*story)(uint32_t), uint32_t until, void (*end)(void))
{
    int how = 0;
    fflush(stdout);
    if (!fork()) {
        memcpy(chip.flash, kept, MODEL_BYTES);
        scene = story; end_ms = until;
        if (!setjmp(over)) s32_main();
        end();
        assert(!chip.wrong && !model_open() && !model_damage());
        if (sign_gap > worst[0]) worst[0] = sign_gap;
        memcpy(kept, chip.flash, MODEL_BYTES);
        exit(0);
    }
    assert(wait(&how) > 0 && how == 0);
}
static void sets_it_up(uint32_t ms)      /* a controller and the page */
{
    static int done;
    if (done || ms < 8000) return;
    done = 1;
    dev.next_rate = &rates[RATE_96]; dev.latency_ns = 2000000;
    sg_gain_want(0, 60); sg_gain_want(20, 81); sg_out_full(3, 0); sg_phantom_set(2, 1);
}
static void is_kept(void) { assert(s32_save_state() == SAVE_DONE && chip.writes && clk.locked); }
static void looks_only(uint32_t ms) { (void)ms; }
static void looks_nothing(void) { }
static void was_open(void) { assert(s32_flash_was_open && !chip.steps); }
static void is_in_force(void)
{
    enum { WCLK = S32_CLK_WCLK, CONV = S32_CLK_CONV, PHY = S32_CLK_PHY, DBL = S32_CLK_DBL };
    /* As every start: at 48 kHz, and only then the kept rate, the way of a controller, with nothing to be heard (s32_reg_write()). */
    unsigned phy = find(0, CLKCTL, WCLK | CONV | PHY), rate = find(phy, RATE, 96000), fast = find(rate, CLKCTL, WCLK | PHY | DBL), out = find(fast, CLKCTL, WCLK | PHY | DBL | CONV);
    unsigned set = find(out, CONVERTERS, 1), open = find(0, OPEN, 0);
    assert(notes[out].ms - notes[fast].ms >= 470 && notes[set].ms - notes[out].ms >= 250 && open > set && notes[open].ms - notes[find(set, AUDIO, AUD_RECEIVE | AUD_SEND)].ms >= 3000);
    for (unsigned i = 0; i < n_notes; i++) assert(notes[i].what != PREAMPS || !notes[i].v);         /* 48 V was on when it was kept */
    assert(dev.rate->hz == 96000 && dev.latency_ns == 2000000 && sg_gain_asked(0) == 60 && sg_gain_asked(20) == 81 && sg_out_low() == 8 && !sg_phantom());
    assert(settings[0] == 11 && settings[20] == 16 && settings[1] == 1 && settings[21] == 0 && level[35] == SG_LEVEL_0DB / 2 && level[34] == SG_LEVEL_0DB);
    assert(!chip.steps);                 /* nothing new, nothing written */
}
static void is_ignored(void) { assert(dev.rate->hz == 48000 && sg_gain_asked(0) == 6 && !sg_out_low() && s32_save_state() == SAVE_OFF && !chip.steps); }
static void is_cleared(void) { assert(dev.rate->hz == 48000 && sg_gain_asked(0) == 6 && sg_gain_asked(20) == 0 && !sg_out_low() && s32_save_state() == SAVE_DONE && chip.erases && chip.flash[0x1E000] == 0xff && chip.flash[0x1F000] == 0xff); }
/* With a computer at the USB socket, then without a clock: nothing goes into the flash, and it does as soon as that is over. */
static void waits_for_usb(uint32_t ms)
{
    sets_it_up(ms);
    host = ms < 50000;
    if (ms > 25000 && host) assert(clk.locked && !chip.steps && s32_save_state() == SAVE_USB);
}
static void waits_for_the_clock(uint32_t ms)
{
    sets_it_up(ms);
    cable = ms >= 50000;
    if (ms > 25000 && !cable) assert(!clk.locked && !chip.steps && s32_save_state() == SAVE_WAITS);
}
/* MUTE ALL is held from power-on, with 48 V on: off with the clearing, and all four LEDs from then on until the flash is empty. */
static uint32_t dark_ms;                 /* they were first seen in another state after 11 s */
static void is_clearing(uint32_t ms)
{
    static int on;
    if (!on && ms >= 5000) { on = 1; sg_phantom_set(2, 1); }
    if (ms > 5100 && ms < 9900) assert(sg_phantom() == 4 && leds != 0x0f);
    if (ms > 10200) assert(!sg_phantom());
    if (ms > 11000 && leds != 0x0f && !dark_ms) { dark_ms = ms; assert(s32_save_state() == SAVE_DONE && ms > 20000 && chip.flash[0x1E000] == 0xff && chip.flash[0x1F000] == 0xff); }
}
static void was_cleared(void)
{
    assert(dark_ms && dark_ms < 23000 && notes[find(0, PREAMPS, 4)].ms < 5100);
    unsigned last = n_notes; while (notes[--last].what != PREAMPS) { } assert(!notes[last].v);
    is_cleared();
}
static void went_too_early(void) { assert(leds == 0x0f && s32_save_state() == SAVE_SOON && !chip.steps); }
static void cannot_be_cleared(uint32_t ms)       /* the USB cable is in: they blink */
{
    static unsigned on, off;
    host = 1;
    if (ms > 11000) { assert(leds == 0x0f || !leds); if (leds) on++; else off++; }
    if (ms > 39000) assert(on > 100 && off > 100 && !chip.steps);
}
static void is_empty(void) { assert((info_two & TWO_NOW) && s32_save_state() == SAVE_DONE && chip.flash[0x1E000] == 0xff && chip.flash[0x1F000] == 0xff); }
static void is_not_cleared(void) { assert(dev.rate->hz == 96000 && s32_save_state() == SAVE_DONE && !chip.steps); }

/* The settings of now on a chip that takes the longest time of its data sheet for each erase (s32_flash.h), and then the clearing, with one network on both sockets. */
static void slowly(void) { chip.erase_us = 800000; chip.spent = holds_up; }
static void changes(uint32_t ms) { static int done; slowly(); if (!done && ms >= 25000) { done = 1; sg_gain_want(5, sg_gain_asked(5) == 30 ? 31 : 30); } }
static void has_changed(void) { assert(s32_save_state() == SAVE_DONE && chip.writes && !(info_two & TWO_NOW)); }
static void clears(uint32_t ms) { static int done; slowly(); if (!done && ms >= 25000) { done = 1; web_forget(ms); } }

/* A controller orders one network and a restart, and later two again. */
static unsigned bits(void) { return (info_two & TWO_NOW ? 1u : 0) | (info_two & TWO_NEXT ? 2u : 0) | (reg[R_NETWORK / 4] & S32_NET_ONE ? 4u : 0) | (s32_chain.state ? 8u : 0); }
static void orders(unsigned two, uint32_t ms)
{
    uint8_t choice[40] = { [31] = 100, [37] = 1, [39] = (uint8_t)two }, restart[36] = { [33] = 1 };
    info_order(0x13, choice, sizeof choice, ms);
    assert((info_two & TWO_NOW ? 1u : 0) == !two);       /* only said until the restart */
    info_order(0x90, restart, sizeof restart, ms);
}
static unsigned phy_off;
static void chooses(uint32_t ms)
{
    static int step;
    if (step == 0 && ms >= 9000) { step++; assert(bits() == 3); sg_phantom_set(2, 1); orders(0, ms); }
    if (step == 1 && ms >= 13000) { step++; assert(bits() == 12 && sg_phantom() == 4); phy_off = find(find(0, CLKCTL, S32_CLK_WCLK | S32_CLK_CONV | S32_CLK_PHY) + 1, CLKCTL, S32_CLK_WCLK | S32_CLK_CONV); assert(phy_off); }
    if (step == 2 && ms >= 20000) { step++; assert(ms - asked_ms < 100); orders(1, ms); }
    if (step == 3 && ms >= 24000) { step++; assert(bits() == 3); }
    if (step == 2 && ms >= 13000) assert(ms - asked_ms < 200);           /* the sign of life of the program, for which the gateware waits a second */
}
static void chooses_one(uint32_t ms) { static int done; if (!done && ms >= 9000) { done = 1; orders(0, ms); } }
static void has_one(void) { assert(bits() == 12 && s32_save_state() == SAVE_DONE && chip.erases + chip.writes); }
static void has_chosen(void) { assert(bits() == 3 && dev.rate->hz == 48000); }

int main(int argc, char **argv)
{
    enum { WCLK = S32_CLK_WCLK, CONV = S32_CLK_CONV, PHY = S32_CLK_PHY, DBL = S32_CLK_DBL };
    (void)argv; verbose = argc > 1;
    model_new(256, 2048);
    late_gateware();
    kept = mmap(0, MODEL_BYTES, PROT_READ | PROT_WRITE, MAP_SHARED | MAP_ANON, -1, 0);
    worst = mmap(0, 4096, PROT_READ | PROT_WRITE, MAP_SHARED | MAP_ANON, -1, 0);
    memcpy(kept, chip.flash, MODEL_BYTES);
    chip.control = 2; other_box(looks_only, 2000, was_open); model_new(256, 2048);       /* the update mode has left the controller open, with an order in it */
    other_box(waits_for_usb, 65000, is_kept); memcpy(kept, chip.flash, MODEL_BYTES);
    other_box(waits_for_the_clock, 90000, is_kept); memcpy(kept, chip.flash, MODEL_BYTES);
    other_box(sets_it_up, 40000, is_kept);
    other_box(looks_only, 30000, is_in_force);
    faults = 3; other_box(looks_only, 40000, is_ignored); faults = 0;
    held_ms = 9000; other_box(looks_only, 30000, is_not_cleared);
    /* After a crash the button is for the silence, after the third one it clears. Whoever switches off before the LEDs are back finds everything again. */
    held_ms = 12000;
    faults = 1; other_box(looks_only, 30000, is_not_cleared); faults = 0;
    other_box(looks_only, 15000, went_too_early);
    other_box(cannot_be_cleared, 40000, looks_nothing); host = 0;
    held_ms = 0; other_box(looks_only, 30000, is_in_force); held_ms = 12000;
    uint8_t *full = malloc(MODEL_BYTES); memcpy(full, kept, MODEL_BYTES);
    faults = 3; other_box(looks_only, 40000, is_cleared); faults = 0;
    memcpy(kept, full, MODEL_BYTES); free(full);
    other_box(is_clearing, 40000, was_cleared); held_ms = 0;
    for (chip.page = 1024; chip.page <= 4096; chip.page *= 2) {
        other_box(chooses_one, 40000, has_one);
        other_box(changes, 45000, has_changed); other_box(changes, 45000, has_changed);      /* the second one over a copy that is there */
        other_box(clears, 40000, is_empty);
    }
    chip.page = 2048;
    unsigned gap = (unsigned)(worst[0] / 1000);
    assert(gap >= 800 && gap < 1000);    /* then the gateware parts the sockets */
    other_box(chooses, 26000, has_chosen);
    end_ms = 75000;
    if (!setjmp(over)) s32_main();
    assert(notes[0].what == INIT && !lost);
    levels_right();
    /* 48 V has been on for input 5 alone, when it was asked for, and inputs 17 to 32 are at the lowest step, the others at the next one, 0 dB. */
    for (unsigned i = 0; i < n_notes; i++) assert(notes[i].what != PREAMPS || !notes[i].v || (notes[i].v == 1u << 4 && notes[i].ms >= 60000 && notes[i].ms < 65000));
    assert(notes[find(find(0, PREAMPS, 1u << 4), PREAMPS, 0)].ms < 65010);
    for (unsigned i = 0; i < 32; i++) assert(settings[i] == (i < 16));
    /* Sent when the main loop begins, which is at 1 s here, and again at 2, 4 and 8 s. */
    unsigned sent = 0;
    for (unsigned i = 0; i < n_notes; i++) if (notes[i].what == PREAMPS && notes[i].ms < 9000) { static const unsigned at_ms[4] = { 1000, 2000, 4000, 8000 }; assert(sent < 4 && notes[i].ms >= at_ms[sent] && notes[i].ms < at_ms[sent] + 400); sent++; }
    assert(sent == 4);
    /* The start: address, converters out of reset, 250 ms later their set-up, then the PHYs. */
    unsigned at = find(0, UNLOCK, PRE_KEY);
    at = find(at, MAC, 0x22115302u);
    unsigned conv = find(at, CLKCTL, WCLK | CONV), set = find(conv, CONVERTERS, 0), phy = find(set, CLKCTL, WCLK | CONV | PHY);
    assert(find(0, CLKCTL, WCLK | CONV) == conv && notes[conv].ms >= 750 && notes[set].ms - notes[conv].ms >= 249);
    for (unsigned i = 0; i < phy; i++) assert(notes[i].what != CLKCTL || !(notes[i].v & PHY));
    /* The outputs open once, 3 s after the audio does. */
    unsigned audio = find(0, AUDIO, AUD_RECEIVE | AUD_SEND), open = find(0, OPEN, 0);
    assert(open > audio && notes[open].ms - notes[audio].ms >= 3000 && notes[open].ms - notes[audio].ms < 3600);
    /* Another rate: faded, soft mute and relay, audio closed, converters in reset while the clocks change and 500 ms more, set up 250 ms after that, and the PHYs stay. */
    unsigned mute = find(open, MUTE, 0), closed = find(mute, AUDIO, 0), reset = find(closed, CLKCTL, WCLK | PHY), rate = find(reset, RATE, 96000);
    unsigned fast = find(rate, CLKCTL, WCLK | PHY | DBL), out = find(fast, CLKCTL, WCLK | PHY | DBL | CONV), again = find(out, CONVERTERS, 1);
    assert(notes[closed].ms - notes[mute].ms < 50 && notes[mute].ms >= 40000 && notes[rate].ms - notes[reset].ms >= 19 && notes[out].ms - notes[fast].ms >= 470 && notes[again].ms - notes[out].ms >= 250);
    unsigned reopen = find(again, OPEN, 0);
    /* MUTE ALL: a knock does nothing; held, the outputs close at once; after the release they open once, 3 s later. */
    unsigned pressed = find(reopen, MUTE, 0), released = find(pressed, OPEN, 0);
    assert(notes[reopen].ms < KNOCK && notes[pressed].ms >= PRESS && notes[pressed].ms < PRESS + 60);
    assert(notes[released].ms >= RELEASE + 3000 && notes[released].ms < RELEASE + 3800);
    assert(notes[reopen].ms - notes[again].ms >= 1000 && dev.rate->hz == 96000);
    /* Nobody sends any more: muted within a second. */
    assert(notes[find(released, MUTE, 0)].ms - 70000 < 1000 && muted);
    assert(clk.locked && net.ip && frames > 100);
    unsigned pressed_ms = notes[pressed].ms, released_ms = notes[released].ms, open_ms = notes[open].ms, conv_ms = notes[set].ms - notes[conv].ms;
    /* After a crash the start waits 3 s with everything safe before it goes on. (The variables of the program are used: only the beginning is looked at.) */
    us = 0; n_notes = 0; end_ms = 3400; deaf_ms = 0; crashed = 1; muted = 1;
    if (!setjmp(over)) s32_main();
    assert(n_notes == 1 && notes[0].what == INIT);
    puts("start: what is kept is in force after the next start, at 96 kHz too, never 48 V; not after three crashes; MUTE ALL held for 10 s from power-on clears it, 9 s do not");
    puts("start: nothing goes into the flash with a computer at the USB socket or without a clock; the LEDs say when it is empty");
    printf("start: with 800 ms for an erase, the most in the data sheet, the gateware waits %u ms at most for a sign of life, and would 1000\n", gap);
    puts("start: one network in place of two and back with a restart of the network part, the PHYs in reset meanwhile, 48 V and sound untouched");
    printf("start: nothing written before the registers answer, and the levels right even when they answer late\n");
    printf("start: MUTE ALL closes the outputs %u ms after the press, they open %.1f s after the release\n", pressed_ms - PRESS, (released_ms - RELEASE) / 1000.0);
    printf("start: outputs open after %.1f s, 48 V off, converters set up %u ms after their reset, PHYs last\n", open_ms / 1000.0, conv_ms);
    return 0;
}
