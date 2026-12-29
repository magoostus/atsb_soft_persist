/* Copyright (c) 2026 S32 AoIP port contributors
 * License: PolyForm Noncommercial 1.0.0.
 *
 * See s32_clocks.h. The orders here ran on a box and are not to be changed without one:
 *  - the CS5368 selects its serial mode only after its reset rises, and the PCM1690 forgets its registers in reset. So the converters are released first and set up 250 ms later, while the
 *    outputs are muted;
 *  - the PHYs start last, when the address is known and the converters are set up;
 *  - the CS5368 finds its speed when its reset rises, so the converters are in reset while the clocks change, and for 500 ms more, until the CS2000 has settled. */
#include "s32_clocks.h"
#include "hal.h"
#include "info.h"
#include "s32_board.h"
#include "s32_conv.h"
#include "util.h"

static uint32_t speed(const rate_t *r) { return S32_CLK_WCLK | (r->dbl ? S32_CLK_DBL : 0); }

void s32_wait_ms(uint32_t ms)
{
    uint32_t start = s32_millis();
    while (s32_millis() - start < ms) s32_usb_poll();
}

static uint32_t network(void) { return info_two & TWO_NOW ? 0 : S32_NET_ONE; }

/* Gains and 48 V are locked in the gateware until PRE_KEY: released here and nowhere else. */
static void write_identity(const uint8_t mac[6])
{
    s32_reg_write(R_PRE, PRE_KEY);
    s32_reg_write(R_MAC_LO, get32(mac));
    s32_reg_write(R_MAC_HI, get16(mac + 4));
    s32_reg_write(R_NETWORK, network());
}

static int identity_right(const uint8_t mac[6])
{
    return (s32_reg_read(R_PRE) & 1) && s32_reg_read(R_MAC_LO) == get32(mac) && s32_reg_read(R_MAC_HI) == get16(mac + 4) && (s32_reg_read(R_NETWORK) & S32_NET_ONE) == network();
}

static void release(const rate_t *r)
{
    s32_reg_write(R_ST, r->hz);
    s32_reg_write(R_CLKCTL, speed(r) | S32_CLK_CONV);
    s32_wait_ms(250);
    s32_board_converters_init(r->dbl);
    s32_reg_write(R_ST, r->hz);
    s32_reg_write(R_CLKCTL, speed(r) | S32_CLK_CONV | S32_CLK_PHY);
}

void s32_clocks_start(const rate_t *r, const uint8_t mac[6])
{
    write_identity(mac);
    release(r);
}

/* DONE rises before the PLL of the gateware has locked, and until then its registers are in reset: what is written meanwhile is lost, and once a value went into the register of the one before
 * (docs/bring-up.md, section 3.2; the gateware does not do that any more, s32_regs.v). A level lost so made input 1 nearly silent until its gain was changed. So nothing is written until the
 * rate reads as it is after the reset and a register that means nothing to anybody has kept what it was given, some times in a row. Found by Eq-Libre (public issue 3 of ATSB). */
int s32_clocks_ready(void)
{
    uint32_t start = s32_millis();
    for (unsigned good = 0; good < 8; ) {
        uint32_t mark = good & 1 ? 0x5 : 0xa;
        int right = s32_reg_read(R_RATE) == 48000;
        if (right && good >= 4) { s32_reg_write(R_LED, mark); right = s32_reg_read(R_LED) == mark; }
        good = right ? good + 1 : 0;
        if (!right) s32_wait_ms(1);
        if (s32_millis() - start > 1000) return 0;
    }
    return 1;
}

/* What was written at the start is read back from the main loop, and written again until it is right. */
int s32_clocks_verify(const rate_t *r, const uint8_t mac[6], uint32_t ms)
{
    static uint8_t right, fails;
    static uint32_t next;
    if (right || (int32_t)(ms - next) < 0) return 0;
    next = ms + 100;
    write_identity(mac);
    if (identity_right(mac)) {
        release(r);
        right = s32_reg_read(R_RATE) == r->hz && (s32_reg_read(R_CLKCTL) & 0x1f) == (speed(r) | S32_CLK_CONV | S32_CLK_PHY) && identity_right(mac);
        if (right) con_puts("aoip regs ok\n");
    }
    if (!right && ++fails >= 10) { fails = 0; con_puts("aoip regs fail\n"); }
    return right;
}

static enum { SETTLED, IN_RESET, RELEASED } conv;
static uint32_t conv_at;

uint32_t s32_clocks_change(const rate_t *from, const rate_t *to, uint32_t ms)
{
    s32_reg_write(R_CLKCTL, speed(from) | S32_CLK_PHY);
    s32_wait_ms(20);
    uint32_t st = s32_reg_read(R_ST);    /* right before the change: what is counted from here on has the new rate */
    s32_reg_write(R_ST, to->hz);
    s32_reg_write(R_CLKCTL, speed(to) | S32_CLK_PHY);
    conv = IN_RESET;
    conv_at = ms + S32_CONV_RESET_HOLD_MS;
    return st;
}

int s32_clocks_ports(const rate_t *r)
{
    if (conv != SETTLED) return 0;
    s32_reg_write(R_CLKCTL, speed(r) | S32_CLK_CONV);
    s32_reg_write(R_NETWORK, network());
    s32_wait_ms(10);                     /* the PHYs ask for 0.5 ms of reset */
    s32_reg_write(R_CLKCTL, speed(r) | S32_CLK_CONV | S32_CLK_PHY);
    return 1;
}

void s32_clocks_tick(const rate_t *r, uint32_t ms)
{
    if (conv != SETTLED && (int32_t)(ms - conv_at) >= 0) {
        if (conv == IN_RESET) {
            s32_reg_write(R_CLKCTL, speed(r) | S32_CLK_CONV | S32_CLK_PHY);
            conv = RELEASED;
            conv_at = ms + S32_CONV_CONFIG_DELAY_MS;
        } else {
            s32_board_converters_init(r->dbl);
            conv = SETTLED;
        }
    }
}
