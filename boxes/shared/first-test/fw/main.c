/* Copyright (c) 2026 Rieger Gergő and the OpenStagebox contributors */
/* First image for a box that nobody has tried (box.h): an address on both ports, an answer to ping, a name and one web page. Nothing else: the gateware (NO_AUDIO in
 * boxes/behringer-sd16/aoip/rtl/top.v) has no converters, no way to the preamps and never tells the original controller to open its outputs, whatever stands here.
 *
 * The network is that of the SD16, file by file (Makefile). This is a file of its own because that one's main.c is the whole audio unit. */
#include "hal.h"
#include "look.h"
#include "mode.h"
#include "name.h"
#include "net.h"
#include "net_arp.h"
#include "page.h"
#include "rxphase.h"
#include "side.h"
#include "util.h"

uint8_t side_b_used;                     /* side.h: here port B is used as soon as there is one */
static uint8_t mac[6];
static struct rxphase phase[NET_PORTS];
#include "port_look.h"

void con_putc(char c) { R_CONSOLE = (uint8_t)c; }
void arp_answered(uint32_t ip, const uint8_t *from) { (void)ip; (void)from; }

void net_use(unsigned port)
{
    net.port = port; net.ip = net.ips[port]; net.talks = 1;
    memcpy(net.mac, mac, 6);
    if (port) net.mac[2] ^= MAC_B_XOR;
}

/* As that of the SD16: the frame is built where the transmitter reads it, and only what lies elsewhere is copied. */
void net_send(const uint32_t *head, unsigned n, const uint32_t *rest, unsigned len)
{
    volatile uint32_t *to = TX_FRAME;
    (void)head;
    if (len > TX_FRAME_MAX) return;
    if (rest != net.buf + n) for (unsigned i = n; 4 * i < len; i++) to[i] = rest[i - n];
    __asm__ volatile ("" ::: "memory");
    R_TX = len | (net.port ? TX_ON_B : 0);
}

void page_facts(struct facts *f)
{
    f->seconds = R_MS / 1000;
    f->links = R_STATUS & 3;
    f->pll_hz = R_PLL & 0x3ffff;
    f->controller_writes = R_MCU_CTRL_N & 0xffff; f->controller_word = R_MCU_CTRL;
    f->bus = R_BUS;
    for (unsigned side = 0; side < NET_PORTS; side++) { f->chip_id[side] = steady(&R_CHIP_ID(side)); f->chip_at[side] = steady(&R_CHIP_AT(side)); }
    look_at(1); f->check[1] = steady(&R_RXCHECK); f->phase[1] = R_RXPHASE;
    look_at(0); f->check[0] = steady(&R_RXCHECK); f->phase[0] = R_RXPHASE;
}

static void received(unsigned side, uint32_t ms)
{
    const uint8_t *f = (const uint8_t *)(uintptr_t)RX_FRAME;
    look_at(side);
    net_use(side);
    unsigned len = R_RX & 0x7ff;
    if (!name_question(f, len)) net_frame(f, len, ms);
    __asm__ volatile ("" ::: "memory");
    R_RX = 0;
}

/* The instant at which each port takes its inputs is searched for when nothing comes in whole. */
static void look_for_phase(uint32_t ms, uint32_t links)
{
    static uint32_t next;
    if ((int32_t)(ms - next) < 0) return;
    next = ms + 50;
    for (unsigned side = 0; side < NET_PORTS; side++) {
        look_at(side);
        unsigned now = R_RXPHASE, other = rxphase_step(&phase[side], side, links >> side & 1, steady(&R_RXCHECK), now, ms);
        if (other != now) R_RXPHASE = other;
    }
}

int main(void)
{
    R_ST = 48000;
    R_CLKCTL = 1;                        /* the word clock of the PLL, as the original gives it one */
    while (!(R_DNA_HI >> 31)) ;          /* without the number of the chip two units could have one address: such a one stays silent */
    mode_mac(mac, MODE_BYTE, R_DNA_LO, R_DNA_HI);
    R_MAC_LO = get32(mac); R_MAC_HI = get16(mac + 4);
    side_b_used = 1;
    net_init(0, (uint32_t *)(uintptr_t)TX_FRAME, R_DNA_LO);
    for (unsigned turn = 0;; turn++) {
        uint32_t ms = R_MS, links = R_STATUS;
        look_for_phase(ms, links);
        if (R_TX & 1) continue;          /* one frame at a time: every call below may send one */
        unsigned side = turn & 1;
        if (turn & 2) { net_use(side); net_tick(ms, links >> side & 1); }
        else if (links & (side ? ST_RX_B : ST_RX_A)) received(side, ms);
    }
}
