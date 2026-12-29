/* Copyright (c) 2026 Rieger Gergő and the OpenStagebox contributors */
/* fw/net_turn.h itself, the turn of the network of every box: the queues of both ports under every load, and the request to blink, which has to end once and for all. The registers and whoever gets the frames are
 * stand-ins. */
#include <assert.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#define REG(off)         (off)
static uint32_t reg_read(uint32_t r);
static void reg_write(uint32_t r, uint32_t v);
#define hal_read(r)      reg_read(r)
#define hal_write(r, v)  reg_write(r, v)
#define hal_steady(r)    reg_read(r)
#define hal_ms()         0u
static uint8_t frame[64];
#define hal_frame()      frame
#define hal_fetch(len)   ((void)0)
#include "hal.h"
#include "address.h"
#include "clock.h"
#include "device.h"
#include "igmp.h"
#include "info.h"
#include "mdns.h"
#include "net.h"
#include "restart.h"
#include "rx.h"
#include "sg.h"
#include "side.h"
#include "txflow.h"

struct net net;
device_t dev;
uint8_t side_b_used = 1;
clock_now_t clk;

/* ---- the queues, 16 frames each */
enum { DEPTH = 16, A = 0, B = 1 };
static unsigned queue[2], got[2], lost[2], port, busy, turn, longest;
static unsigned came[DEPTH], first, last;        /* when the frames of B came, turns */
static unsigned jobs;                            /* turns that had time for our own work */

static uint32_t reg_read(uint32_t r)
{
    if (r == R_STATUS) return (queue[A] ? ST_RX_A : 0) | (queue[B] ? ST_RX_B : 0) | 3;
    if (r == R_RX) { assert(queue[port & 1]); return 0x80000000u | 60; }
    return r == R_TX ? busy : 0;
}
static void reg_write(uint32_t r, uint32_t v)
{
    if (r == R_PORT) port = v;
    if (r != R_RX) return;
    unsigned side = port & 1;
    assert(queue[side]);
    queue[side]--; got[side]++;
    if (side) { unsigned waited = turn - came[first++ % DEPTH]; if (waited > longest) longest = waited; }
}
static void arrives(unsigned side)
{
    if (queue[side] == DEPTH) { lost[side]++; return; }
    queue[side]++;
    if (side) came[last++ % DEPTH] = turn;
}

/* ---- everybody whom net_turn() calls */
void net_use(unsigned p) { net.port = p; }
int udp_frame(const uint8_t *f, unsigned len, uint64_t pos, uint32_t ms) { (void)f; (void)len; (void)pos; (void)ms; return 1; }
void address_heard(const uint8_t *f, unsigned len) { (void)f; (void)len; }
void net_frame(const uint8_t *f, unsigned len, uint32_t ms) { (void)f; (void)len; (void)ms; }
int32_t rate_scaled(int32_t v) { return v; }
void clock_departed(uint64_t pos, uint32_t ms) { (void)pos; (void)ms; }
int clock_tick(uint32_t ms, uint32_t st) { (void)ms; (void)st; jobs++; return 0; }
void side_step(unsigned links, unsigned own, uint32_t ms) { (void)links; (void)own; (void)ms; }
void restart_step(uint32_t ms) { (void)ms; }
void address_tick(uint32_t ms, int link) { (void)ms; (void)link; }
void txflow_tick(uint32_t ms) { (void)ms; }
int rx_tick(uint32_t ms) { (void)ms; return 0; }
int igmp_tick(uint32_t ms) { (void)ms; return 0; }
int mdns_tick(uint32_t ms) { (void)ms; return 0; }
int info_tick(uint32_t ms) { (void)ms; return 0; }
static void change_rate(uint32_t ms) { (void)ms; }
static uint8_t sends;
#include "port_look.h"
#include "net_turn.h"

/* Frames in 100 turns; from 50 on more than the program can take, as in a broadcast storm. QUIET: one in some 40 turns, whenever it likes. */
enum { TURNS = 100000, QUIET = 2 };
static void come(unsigned side, unsigned load, unsigned *rest)
{
    if (load == QUIET) { if (rand() % 40 == 0) arrives(side); return; }
    for (*rest += load; *rest >= 100; *rest -= 100) arrives(side);
}

/* `busy_for`: % of the turns in which the transmitter still has a frame. */
static void both_queues(unsigned load_a, unsigned load_b, unsigned busy_for)
{
    unsigned rest_a = 0, rest_b = 0;
    queue[A] = queue[B] = got[A] = got[B] = lost[A] = lost[B] = first = last = longest = jobs = 0;
    for (turn = 0; turn < TURNS; turn++) {
        come(A, load_a, &rest_a);
        come(B, load_b, &rest_b);
        busy = (unsigned)rand() % 100 < busy_for;
        net_turn(turn, 3);
    }
    printf("net turn: in 100 turns %3u frames on A, %3u on B, transmitter busy %2u %%: A read %5u lost %6u, B read %5u lost %6u, waited %u turns at most\n",
           load_a, load_b, busy_for, got[A], lost[A], got[B], lost[B], longest);
    assert(jobs * 100 > TURNS * (100 - busy_for) * 2 / 5);               /* our own jobs have their turns, whatever comes */
    if (load_b == QUIET) assert(!lost[B] && got[B] > TURNS / 40 / 2 && longest < 100);     /* whatever A does, B is heard */
    if (load_a == QUIET) assert(!lost[A] && got[A] > TURNS / 40 / 2);    /* and the other way round */
    assert(load_a >= 50 || load_b != QUIET || busy_for || !lost[A]);
    if (load_a >= 50) assert(got[A] > (load_b == QUIET ? 10 : 2) * got[B]);              /* B gets one after three of A, no more */
    if (load_a >= 100 && load_b >= 100) assert(got[A] < 4 * got[B]);     /* and no less */
}

/* One request: true for 10 s, then never again, over more than one round of the counter. */
static void blinks_once(void)
{
    const uint32_t asked = 5000;
    unsigned true_for = 0;
    busy = queue[A] = queue[B] = 0;
    for (uint64_t t = 0; t < 5000000000ull; t += 500) {
        net_turn((uint32_t)t, 3);
        if (t == asked) sg_identify(&dev, asked);
        if (dev.identify_until) { true_for += 500; assert(t >= asked && t <= asked + 10000); }
    }
    assert(true_for >= 9500 && true_for <= 10500);
    puts("net turn: a request to blink ends after 10 s and does not come back in 57 days");
}

int main(void)
{
    static const rate_t rate = { .hz = 48000 };
    (void)sends;
    dev.rate = &rate; net.ips[A] = 1; net.ips[B] = 2;
    for (unsigned full = 0; full <= 30; full += 30) {
        for (unsigned load = 0; load <= 300; load += load < 100 ? 20 : 100) both_queues(load, QUIET, full);
        both_queues(QUIET, 100, full);
        both_queues(QUIET, 300, full);
        both_queues(300, 300, full);
    }
    blinks_once();
    return 0;
}
