/* Copyright (c) 2026 Rieger Gergő and the OpenStagebox contributors
 * License: PolyForm Noncommercial 1.0.0.
 *
 * s32_save.c with the program around it, on a model of the flash (flash_model.h). A box here is a process: it starts from a flash, is told things, and what it leaves behind is the flash of the next one.
 *   - the power goes in the middle of every single step of a write, and of a clearing: the next start has all of the old settings or all of the new ones, never a part, and goes on writing;
 *   - 48 V is never kept; a damaged or foreign copy, that of another program and that of another write over USB are ignored;
 *   - when it writes: after 10 quiet seconds, not with a computer at the USB socket, not without a clock, also when either comes in the middle, 6 times an hour, and never when nothing has changed. */
#include "address.h"
#include "device.h"
#include "flash_model.h"
#include "info.h"
#include "names.h"
#include "net.h"
#include "rx_parts.h"
#include "s32_board.h"
#include "s32_fault.h"
#include "s32_flash.h"
#include "s32_save.h"
#include "sg.h"
#include "sg_gain.h"
#include "txflow.h"
#include <assert.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/mman.h>
#include <sys/wait.h>
#include <unistd.h>

/* ---- a board that does nothing: only s32_save.c is looked at */
static uint32_t now;
uint32_t s32_millis(void) { return now; }
uint32_t s32_micros(void) { return now * 1000; }
void s32_usb_poll(void) { }
void s32_usb_init(void) { }
int s32_usb_host(void) { return 0; }
void s32_board_init(void) { }
void s32_board_systick_init(void) { }
int s32_board_fpga_load(void) { return 1; }
void s32_board_delay_ms(uint32_t ms) { (void)ms; }
uint32_t s32_board_uid_word(unsigned i) { return i; }
void s32_board_uid_mac(uint8_t mac[6]) { memset(mac, 2, 6); }
void s32_board_leds(uint8_t mask) { (void)mask; }
unsigned s32_board_reset_cause(void) { return 8; }
unsigned s32_faults(void) { return 0; }
int s32_fault_pause(void) { return 0; }
int s32_board_mute_all(void) { return 0; }
uint32_t s32_board_pins(unsigned port) { return port; }
uint32_t s32_board_memory(void) { return 0; }
void s32_console_putc(char c) { (void)c; }
int s32_console_getc(void) { return -1; }
void s32_board_converters_init(int dbl) { (void)dbl; }
void s32_board_outputs_mute(int mute) { (void)mute; }
void s32_board_preamp_write(const uint8_t s[32]) { (void)s; }
uint32_t s32_reg_read(unsigned off) { (void)off; return 0; }
void s32_reg_write(unsigned off, uint32_t v) { (void)off; (void)v; }
void s32_frame_read(uint8_t *buf, unsigned len) { (void)buf; (void)len; }
void s32_frame_write(const uint8_t *buf, unsigned len) { (void)buf; (void)len; }

/* ---- a box */
static int cut = -1;                     /* the step at which its power goes */
static uint8_t *shared;                  /* the flash from one box to the next */
static uint32_t net_buf[1600 / 4];
static void start(void)
{
    static const uint8_t mac[6] = { 2, 0x53, 1, 2, 3, 4 };
    memcpy(chip.flash, shared, MODEL_BYTES);
    now = 800;
    device_init(mac, OUT_1_8);
    address_default();
    s32_save_load(1);
    net_init(&dev, net_buf, 1);
    const rate_t *r = s32_save_rate();
    if (r) dev.rate = r;
}
static void leave(void) { memcpy(shared, chip.flash, MODEL_BYTES); _exit(0); }
/* The main loop for `ms` milliseconds, a turn every 20. */
static void run(uint32_t ms, int locked, int usb) { for (uint32_t end = now + ms; now < end; now += 20) s32_save_step(now, locked, usb); }
/* Runs `f` in a box of its own. */
static void box(void (*f)(int), int k)
{
    int how;
    fflush(stdout);
    srand((unsigned)cut * 7919u + 1);
    if (!fork()) { f(k); leave(); }
    assert(wait(&how) > 0 && how == 0);
}

/* The settings number `k`: 0 those of a box that nobody has touched. */
static void settle(int k)
{
    char a[NAME_MAX_LEN] = "Vox 0", b[NAME_MAX_LEN] = "Stage-0", *label = names_all();
    a[4] = (char)('0' + k); b[6] = (char)('0' + k);
    if (!k) return;
    names_unit(b);
    for (unsigned ch = 0; ch < TX_CHANNELS + RX_CHANNELS; ch += 5) { strcpy(label + NAME_MAX_LEN * ch, a); label[NAME_MAX_LEN * ch + 5] = (char)('A' + ch); label[NAME_MAX_LEN * ch + 6] = 0; }
    for (unsigned out = 0; out < RX_CHANNELS; out++) rx_set(out, out % 3 ? a : "", out % 3 ? b : "", now);
    dev.latency_ns = 1000000u * (unsigned)k; dev.preferred = k & 1;
    dev.next_rate = &rates[k == 2 ? RATE_96 : 0];
    info_two = k & 1 ? TWO_NOW : TWO_NOW | TWO_NEXT;
    assert(address_fix(0, IPV4(10, 0, k, 7), IPV4(255, 255, 255, 0), IPV4(10, 0, k, 1)));
    if (k == 2) assert(address_fix(1, IPV4(10, 9, k, 7), IPV4(255, 255, 0, 0), 0)); else address_free(1);
    for (unsigned ch = 0; ch < SG_NPRE; ch++) sg_gain_want(ch, 6 + 10 * (unsigned)k + ch);
    for (unsigned out = 0; out < SG_NOUT; out++) sg_out_full(out, !(out % 2 && k));
    txflow_group_end(0);
    static const uint8_t pair[4] = { 0, 3, 0, 4 };
    assert(txflow_group((unsigned)k + 1, pair, 2) == MSG_OK);
    for (unsigned ch = 0; ch < SG_NPRE; ch++) sg_phantom_set(ch, 1);     /* and 48 V everywhere, which nobody may find again */
}
/* Which settings are in force: all of number k, or it is an error. */
static int found(void)
{
    char *label = names_all(), b[] = "Stage-0";
    uint32_t v[3];
    int k = !strncmp(dev.name, "Stage-", 6) ? dev.name[6] - '0' : 0;
    b[6] = (char)('0' + k);
    assert(!sg_phantom());
    assert(dev.latency_ns == (k ? 1000000u * (unsigned)k : LATENCY_START) && dev.preferred == (k & 1) && dev.rate->hz == (k == 0 ? 48000 : k == 2 ? 96000 : 44100));
    assert(info_two == (k & 1 ? 0 : TWO_NOW | TWO_NEXT));
    address_fixed(0, v); assert(v[0] == (k ? IPV4(10, 0, k, 7) : 0) && v[2] == (k ? IPV4(10, 0, k, 1) : 0));
    address_fixed(1, v); assert(v[0] == (k == 2 ? IPV4(10, 9, k, 7) : 0));
    for (unsigned ch = 0; ch < SG_NPRE; ch++) assert(sg_gain_asked(ch) == (k ? 6 + 10 * (unsigned)k + ch : ch < 16 ? 6 : 0));
    for (unsigned ch = 0; ch < TX_CHANNELS + RX_CHANNELS; ch++) assert(ch % 5 || !k ? !label[NAME_MAX_LEN * ch] : label[NAME_MAX_LEN * ch + 4] == '0' + k && label[NAME_MAX_LEN * ch + 5] == (char)('A' + ch));
    for (unsigned out = 0; out < RX_CHANNELS; out++) assert(out % 3 && k ? rx_out[out].channel[4] == '0' + k && !strcmp(rx_out[out].unit, b) && rx_out[out].state == RX_SEARCH : !rx_out[out].channel[0] && !rx_out[out].state);
    assert(sg_out_low() == (k ? 0xaaaau : 0));
    for (unsigned i = 0; i < TX_FLOWS; i++) assert((txflow[i].group != 0) == (k && i == (unsigned)k) && (!txflow[i].group || (txflow[i].slots == 2 && txflow[i].input[0] == 3 && txflow[i].input[1] == 4)));
    return k;
}
static void fine(void) { assert(!chip.wrong && !model_open() && !model_damage()); }

/* ---- what the boxes do */
static unsigned page = 2048, *steps;     /* shared too: how many steps the last write took */
static int saw_old, saw_new;
static void power_gone(void) { memcpy(shared, chip.flash, MODEL_BYTES); _exit(chip.wrong || model_damage()); }

static void writes(int k)                /* a box with the settings of before is told number k; the power goes at step `cut` */
{
    start(); found();
    settle(k);
    chip.left = cut; chip.dead = power_gone; chip.steps = 0;
    run(40000, 1, 0);
    assert(s32_save_state() == SAVE_DONE);
    *steps = chip.steps;
    fine();
}
static void forgets(int k)
{
    (void)k;
    start(); assert(found());
    chip.left = cut; chip.dead = power_gone; chip.steps = 0;
    s32_save_forget(now);
    run(18000, 0, 0); assert(!chip.steps && s32_save_state() == SAVE_SOON);
    run(5000, 0, 0);                     /* 20 s after the start as all else, but without a clock: a box without a network can be cleared */
    assert(s32_save_state() == SAVE_DONE);
    *steps = chip.steps;
    run(60000, 1, 0);
    assert(chip.steps == *steps);       /* what is as after a start is not worth a write */
    fine();
}
static void looks(int k) { start(); steps[1] = (unsigned)found(); assert(k < 0 || steps[1] == (unsigned)k); fine(); }
static void nothing_to_do(int k) { start(); assert(found() == k); run(100000, 1, 0); assert(!chip.steps && s32_save_state() == SAVE_DONE); }

static void fresh(unsigned bytes) { page = bytes; model_new(128, page); memcpy(shared, chip.flash, MODEL_BYTES); chip.left = -1; cut = -1; }

/* The power goes at every step of `f`, from the flash as it is now: afterwards it is number `from` or number `to`, and the box can still write. */
static unsigned every_step(void (*f)(int), int from, int to)
{
    static uint8_t before[MODEL_BYTES];
    memcpy(before, shared, MODEL_BYTES);
    cut = -1; box(f, to);
    unsigned n = *steps;
    box(looks, to);
    for (cut = 0; cut < (int)n; cut++) {
        memcpy(shared, before, MODEL_BYTES);
        box(f, to);
        box(looks, -1);
        int k = (int)steps[1];
        assert(k == from || k == to);
        if (k == from) saw_old++; else saw_new++;
        if (cut % 16 == 0) { int c = cut; cut = -1; box(writes, 3); box(looks, 3); cut = c; }
    }
    memcpy(shared, before, MODEL_BYTES);
    cut = -1; box(f, to);
    return n;
}

static void when(int k)
{
    (void)k;
    start();
    run(60000, 1, 0);
    assert(!chip.steps && s32_save_state() == SAVE_DONE);               /* a new box: nothing is worth a write */
    sg_gain_want(3, 40);
    run(9000, 1, 0); assert(!chip.steps && s32_save_state() == SAVE_SOON);
    sg_gain_want(3, 42);                                                 /* somebody is still at it: ten more */
    run(9000, 1, 0); assert(!chip.steps);
    run(2000, 1, 0); assert(chip.steps);
    run(3000, 1, 0); assert(s32_save_state() == SAVE_DONE);
    unsigned n = chip.steps;
    sg_gain_want(3, 44); run(5000, 1, 0); sg_gain_want(3, 42); run(30000, 1, 0);
    assert(chip.steps == n);                                            /* and back again */
    sg_phantom_set(5, 1); run(30000, 1, 0);
    assert(chip.steps == n);                                            /* 48 V is nothing that is kept */
    sg_gain_want(3, 50); run(60000, 0, 0); assert(chip.steps == n && s32_save_state() == SAVE_WAITS);
    run(60000, 1, 1); assert(chip.steps == n && s32_save_state() == SAVE_USB);
    run(800, 1, 0); assert(chip.steps > n);                             /* the cable goes in again in the middle of a write */
    n = chip.steps; run(60000, 1, 1); assert(chip.steps == n && s32_save_state() == SAVE_USB);
    run(100, 1, 0); assert(chip.steps > n);                             /* the clock of the network goes in the middle of it */
    n = chip.steps; run(60000, 0, 0); assert(chip.steps == n && s32_save_state() == SAVE_WAITS);
    sg_gain_want(4, 33);                                                 /* and something changes meanwhile: no copy of half of it is ever finished */
    run(5000, 1, 0); assert(s32_save_state() == SAVE_SOON);
    run(15000, 1, 0); assert(s32_save_state() == SAVE_DONE);
    /* Somebody who changes something every 20 s: 6 writes an hour. Four are behind us: one that was thrown away counts too. */
    unsigned erases = chip.erases, written = 0;
    for (unsigned i = 0; i < 100; i++) {
        unsigned e = chip.erases;
        sg_gain_want(7, 10 + i % 50); run(20000, 1, 0);
        written += chip.erases != e;
    }
    assert(written == 3 && s32_save_state() == SAVE_HOUR && chip.erases - erases <= 3 * 4);
    run(3700000, 1, 0); assert(s32_save_state() == SAVE_DONE);
    fine();
}
static void early(int k) { start(); settle(k); run(19000, 1, 0); assert(!chip.steps); run(3000, 1, 0); assert(chip.steps); run(3000, 1, 0); }
static void no_room(int k)               /* a chip that says something else of its size: as before there were settings, and says so */
{
    chip.kb = (unsigned)k;
    start(); assert(found() == 0 && s32_save_state() == SAVE_NO_ROOM);
    settle(1); run(60000, 1, 0); s32_save_forget(now); run(60000, 1, 0);
    assert(!chip.steps); fine();
}
/* A copy with right check sums and another content, which none of our writes makes: what is out of bounds is not taken. */
static void odd_latency(int k) { (void)k; start(); assert(found() == 0); dev.latency_ns = 4290000000u; run(40000, 1, 0); assert(chip.steps && s32_save_state() == SAVE_DONE); }
static void other_write(int k) { chip.sum += (uint32_t)k; start(); assert(found() == 0); settle(2); run(40000, 1, 0); fine(); }
static void after_crashes(int k)         /* not used and not touched, but they can be cleared */
{
    memcpy(chip.flash, shared, MODEL_BYTES);
    static const uint8_t mac[6] = { 2, 0x53, 1, 2, 3, 4 };
    now = 800; device_init(mac, OUT_1_8); address_default(); s32_save_load(0); net_init(&dev, net_buf, 1);
    assert(found() == 0 && s32_save_state() == SAVE_OFF);
    settle(3); run(60000, 1, 0); assert(!chip.steps);
    if (k) { s32_save_forget(now); run(60000, 1, 0); assert(s32_save_state() == SAVE_DONE); }
    fine();
}
static void worn(int k)                  /* a flash that takes nothing any more: three tries, then it is left alone */
{
    (void)k;
    start();
    for (unsigned i = 0x1E000; i < 0x20000; i++) chip.flash[i] = 0;
    chip.busy = 1;
    settle(1); run(200000, 1, 0);
    assert(s32_save_state() == SAVE_FAILED && !chip.steps);
}
static void takes_nothing(int k)         /* the same with a controller that says that all is well: three erases for the settings and three for a clearing, and none in the hour behind each */
{
    (void)k;
    start();
    memset(chip.flash + 0x1E000, 0, 0x2000);
    chip.deaf = 1;
    settle(1); run(200000, 1, 0);
    assert(s32_save_state() == SAVE_FAILED && chip.erases == 3);
    run(3700000, 1, 0); assert(chip.erases == 3);
    s32_save_forget(now); run(60000, 1, 0);
    assert(s32_save_state() == SAVE_FAILED && chip.erases == 6);
    run(3700000, 1, 0); assert(chip.erases == 6);
}
/* No page is erased twice, and none that is empty: what is kept takes less than 3 KB of the 4 of a copy. */
static unsigned pages(void) { return page == 1024 ? 3 : S32_KEEP_COPY / page; }
static void erases_a_copy(int k) { start(); settle(k); run(40000, 1, 0); assert(s32_save_state() == SAVE_DONE && chip.erases == pages()); }
static void erases_all(int k) { (void)k; start(); s32_save_forget(now); run(40000, 1, 0); assert(s32_save_state() == SAVE_DONE && chip.erases == 2 * pages()); }
static void erases_none(int k) { (void)k; start(); s32_save_forget(now); run(40000, 1, 0); assert(s32_save_state() == SAVE_DONE && !chip.erases); }
static void half_way(int k)              /* number 1 becomes number k in the middle of its copy, which never gets a head then: the next one has k, 10 quiet seconds later */
{
    const uint32_t *head = (const uint32_t *)(const void *)(chip.flash + 0x1E000);
    start(); settle(1);
    while (chip.writes < 600) { run(20, 1, 0); assert(now < 40000); }
    settle(k);
    run(9900, 1, 0);
    for (unsigned i = 0; i < 5; i++) assert(head[i] == 0xffffffffu);
    run(5000, 1, 0); assert(s32_save_state() == SAVE_DONE && head[0] != 0xffffffffu);
    fine();
}

int main(int argc, char **argv)
{
    int quick = argc > 1 && !strcmp(argv[1], "quick");   /* for whoever changes the rest of it */
    shared = mmap(0, MODEL_BYTES, PROT_READ | PROT_WRITE, MAP_SHARED | MAP_ANON, -1, 0);
    steps = mmap(0, 4096, PROT_READ | PROT_WRITE, MAP_SHARED | MAP_ANON, -1, 0);
    unsigned all = 0;
    for (unsigned bytes = 1024; bytes <= 4096 && !quick; bytes *= 2) {
        fresh(bytes);
        all += every_step(writes, 0, 1);         /* into an empty flash */
        all += every_step(writes, 1, 2);         /* the second copy beside the first */
        all += every_step(writes, 2, 3);         /* over the first one, which is older now */
        all += every_step(forgets, 3, 0);
        box(writes, 2); box(nothing_to_do, 2);
    }
    if (!quick) printf("save: the power gone at each of %u steps, pages of 1, 2 and 4 KB: %d times the settings of before, %d times the new ones, never a part\n", all, saw_old, saw_new);
    if (!quick) box(looks, 2);
    /* Each byte of the newer copy wrong, one after the other: the older one counts. Then of both: none. */
    fresh(2048); box(writes, 1); box(writes, 2);
    unsigned newer = memcmp(shared + 0x1E000, "\xff\xff\xff\xff", 4) && *(uint32_t *)(void *)(shared + 0x1E000 + 12) == 2 ? 0x1E000 : 0x1F000, older = newer ^ 0x1000, bad = 0;
    assert(*(uint32_t *)(void *)(shared + newer + 12) == 2 && *(uint32_t *)(void *)(shared + older + 12) == 1);
    for (unsigned i = 0; i < 2900; i += i < 200 ? 1 : 37) {
        shared[newer + i] ^= 0x10;
        box(looks, i < steps[2] || steps[2] == 0 ? -1 : 2);
        bad += steps[1] == 1;
        assert(steps[1] == 1 || i > 2700);
        shared[newer + i] ^= 0x10;
    }
    assert(bad > 200);
    shared[newer + 300] ^= 1; shared[older + 900] ^= 1; box(looks, 0); shared[newer + 300] ^= 1; shared[older + 900] ^= 1;
    memset(shared + 0x1E000, 0, 8192); box(looks, 0);
    for (unsigned i = 0; i < 8192; i++) shared[0x1E000 + i] = (uint8_t)rand();
    box(looks, 0);
    puts("save: a wrong byte in the newer copy leaves the older one, wrong ones in both, zeros and noise leave none");
    fresh(2048); box(writes, 1);
    static const int kb[] = { 0, 20, 64, 120, 0xffff };
    for (unsigned i = 0; i < 5; i++) { chip.kb = 128; box(no_room, kb[i]); }
    box(looks, 1);
    box(after_crashes, 0); box(looks, 1); box(after_crashes, 1); box(looks, 0);
    fresh(2048); box(writes, 1); box(other_write, 1);
    puts("save: another size of the chip, another program or another write, and three crashes: not used");
    fresh(2048); box(odd_latency, 0); box(looks, 0);
    fresh(2048); box(when, 0);
    fresh(2048); box(early, 1); box(looks, 1);
    fresh(2048); box(worn, 0); box(takes_nothing, 0);
    for (unsigned bytes = 1024; bytes <= 4096; bytes *= 2) { fresh(bytes); box(erases_none, 0); box(writes, 1); box(writes, 2); box(erases_a_copy, 3); box(erases_all, 0); }
    fresh(2048); box(half_way, 2); box(looks, 2);
    puts("save: a flash that takes nothing is left alone after three erases; no page is erased twice or while it is empty; what changes in the middle of a copy leaves it without a head");
    puts("save: written after 10 quiet seconds, 20 s after the start, with a clock and without USB, 6 times an hour; not for nothing and not for 48 V");
    return 0;
}
