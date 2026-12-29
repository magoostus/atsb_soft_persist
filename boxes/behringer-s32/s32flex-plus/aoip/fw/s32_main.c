/* Copyright (c) 2026 Rieger Gergő and the OpenStagebox contributors
 * Copyright (c) 2026 S32 AoIP port contributors
 * License: PolyForm Noncommercial 1.0.0. */
/* Firmware of the S32 on an audio network of the PTPv1 kind: start-up, the main loop, and what the network program asks of the hardware. A single loop, without interrupts but for
 * SysTick.
 *
 * What happens on the network is the program of the SD16 (boxes/behringer-sd16/aoip/fw): a turn of net_turn.h handles one received frame or one periodic job and sends one frame at most,
 * and audio_open.h opens the audio while the clock is locked. Special here: the registers are behind SPI (hal.h), the preamps hang on the GD32 itself (s32_preamp.c), and the analogue
 * outputs have a relay and a soft mute, both closed until a stream has settled under a locked clock. 48 V is off after every start. There is no OUT switch: the box starts at 48 kHz and
 * finds its address by itself, or with what somebody has set (s32_save.h). */
#include "address.h"
#include "arc.h"
#include "clock.h"
#include "device.h"
#include "hal.h"
#include "igmp.h"
#include "info.h"
#include "is_time.h"
#include "mdns.h"
#include "mode.h"
#include "net.h"
#include "net_arp.h"
#include "outputs.h"
#include "peaks.h"
#include "restart.h"
#include "rx.h"
#include "rxphase.h"
#include "s32_board.h"
#include "s32_chain.h"
#include "s32_clocks.h"
#include "s32_console.h"
#include "s32_fault.h"
#include "s32_flash.h"
#include "s32_front.h"
#include "s32_led.h"
#include "s32_preamp.h"
#include "s32_save.h"
#include "settle.h"
#include "side.h"
#include "sg_gain.h"
#include "sg_mute.h"
#include "txflow.h"
#include "util.h"
#include "web_state.h"

static const int mode = MODE_NORMAL;     /* nothing here can put the box into another one */
enum { CRASHES = 3 };                    /* since power came: then what is kept is not used, it may be the reason */

/* ---- hardware access of the other modules */
void con_putc(char c) { s32_console_putc(c); }
void aud_write(unsigned n, uint32_t v) { s32_reg_write(AUD(n), v); }
uint32_t aud_read(unsigned n) { return s32_reg_read(AUD(n)); }
uint32_t page_beside(unsigned i) { (void)i; return 0; }          /* nothing lies there */
void arp_answered(uint32_t ip, const uint8_t *mac) { txflow_arp(ip, mac); rx_arp(ip, mac); }

/* 24 addresses for 48 peaks: AUD_PEAK_SEL chooses the half. */
#include "peaks_wide.h"

#include "port_look.h"

static struct rxphase phase[NET_PORTS];  /* sampling instant of the reception, see slow_tick() */
void web_hw(uint32_t w[WEB_HW])
{
    w[HW_PRE] = s32_reg_read(R_PRE); w[HW_PLL] = s32_reg_read(R_PLL); w[HW_CONTROL] = s32_reg_read(R_COUNTERS); w[HW_CHECK] = s32_reg_read(R_RXCHECK);
    w[HW_PHASE] = s32_reg_read(R_RXPHASE) | (uint32_t)phase[SIDE_A].changes << 8;
    w[HW_CELL] = outputs_seen(); w[HW_ADC] = s32_reg_read(R_ADCLINK); w[HW_PORTS] = (s32_reg_read(R_STATUS) & ~4u) | (uint32_t)(!side_used(SIDE_A) && side_used(SIDE_B)) << 2;
    w[HW_CHECK_B] = 0;
    if (s32_chain.state) w[HW_PORTS] = (w[HW_PORTS] & ~7u) | s32_chain.sockets;
    if (w[HW_PORTS] & 2) { look_at(SIDE_B); w[HW_CHECK_B] = s32_reg_read(R_RXCHECK); look_at(SIDE_A); }
}

static uint16_t in_level[SG_NPRE];       /* of the inputs, as last asked for: the gateware does not tell them */
void sg_level(unsigned ch, unsigned level)
{
    if (ch >= SG_NPRE) outputs_level(ch - SG_NPRE, level);
    else aud_write(AUD_LEVEL, ch << 16 | (in_level[ch] = (uint16_t)level));
}

_Alignas(4) uint8_t s32_rx_frame[FRAME_MAX + 4];
static uint32_t tx_built[TX_FRAME_MAX / 4];      /* net.buf */
static uint8_t sends;                    /* frames handed to the transmitter, wraps: net_job() sees by it whether a job has sent */
void net_send(const uint32_t *head, unsigned n, const uint32_t *rest, unsigned len)
{
    _Static_assert(42 + PKT_MAX <= sizeof tx_built && NET_FRAME_MAX <= sizeof tx_built, "the longest frame fits");
    if (len > sizeof tx_built) return;   /* never true today */
    (void)head;                          /* always net.buf: only what lies elsewhere is copied, the data of an echo */
    for (unsigned i = n; rest != tx_built + n && 4 * i < len; i++) tx_built[i] = rest[i - n];
    s32_frame_write((const uint8_t *)tx_built, len);
    s32_reg_write(R_TX, len | (net.port ? TX_ON_B : 0));
    sends++;
}

static int silent;                       /* MUTE ALL is held */
int web_mute_all(void) { return silent; }
unsigned web_kept(void) { return s32_save_state(); }
void web_forget(uint32_t ms) { s32_save_forget(ms); }
unsigned web_chain(void) { return s32_chain.state; }
unsigned web_closed(void) { return s32_chain.closed; }

/* ---- preamps */
static uint8_t pre_dirty;
void sg_preamp_changed(void) { pre_dirty = 1; }
int sg_preamp_taken(void) { return !pre_dirty; }

/* The shift chains take the relay steps and 48 V of all inputs at once. */
static void preamp_send(void)
{
    uint32_t w[15];
    uint8_t settings[SG_NPRE];
    if (!pre_dirty) return;
    /* The message for the controller of the SD16 is not used here. Working it out twice says that the 48 V of now has been sent and read, on which sg_mute.c waits. */
    sg_preamp_msg(w);
    sg_preamp_msg(w);
    for (unsigned ch = 0; ch < SG_NPRE; ch++) {
        unsigned step = sg_gain_relay(ch);
        settings[ch] = (uint8_t)((step < S32_PREAMP_STEPS ? step : 0) | ((sg_phantom() >> ch & 1) ? S32_PREAMP_PHANTOM : 0));
    }
    s32_board_preamp_write(settings);
    pre_dirty = 0;
}

/* What is asked for now is sent once more at 1, 2, 4 and 8 s: whatever the first message met in the preamps, which leaves some 300 ms after power-on, 48 V and the relays are as this program has
 * them, and that is 48 V off unless somebody has switched it on since. The same bits move no relay. From Eq-Libre. */
static void preamp_again(uint32_t ms)
{
    static uint8_t sent;
    if (sent < 4 && ms >= 1000u << sent) { sent++; pre_dirty = 1; }
}

/* ---- clock and audio */
#include "audio_open.h"

/* The order is that of the SD16 (docs/interfaces.md there, section 6), with the converters in reset meanwhile. */
static void change_rate(uint32_t ms)
{
    const rate_t *to = dev.next_rate;
    dev.next_rate = 0;
    if (to == dev.rate) return;
    outputs_pause(1);
    s32_board_outputs_mute(1);           /* before the converters go into reset */
    ms = s32_millis();                   /* the reset is to last as long as before, and the mute has taken 20 ms */
    aud_write(AUD_CTL, 0);
    clock_rate(to, s32_clocks_change(dev.rate, to, ms), ms);     /* sets dev.rate */
    if (to->dbl && dev.latency_ns > LATENCY_MOST_DBL) dev.latency_ns = LATENCY_MOST_DBL;
    restart_all();
    info_changed(0x80); info_changed(0x20); info_changed(0x0102); info_changed(0x0106);
}

/* ---- network */
#include "net_turn.h"

static int one_network(void) { return !(info_two & TWO_NOW); }

/* One network or two: the choice of a controller comes into force with the restart that it orders, in the 2 s in which the network part takes the cables for out (address.h). The box itself goes on. */
static void choose_ports(uint32_t ms)
{
    static uint8_t due;
    if (!address_link(1, ms) && !(info_two & TWO_NOW) != !(info_two & TWO_NEXT)) {
        info_two = info_two & TWO_NEXT ? TWO_NOW | TWO_NEXT : 0;
        side_anew();
        s32_chain_again();
        due = 1;
    }
    if (due && s32_clocks_ports(dev.rate)) { due = 0; con_puts(one_network() ? "ports: one network\n" : "ports: two networks\n"); }
    if (!leaving) s32_chain_step(ms, one_network() && !due, dev.mac);
}

/* The way to clear what is kept without a network: MUTE ALL held from power-on for HOLD_MS. Not behind the loader of the combined version, where the button chooses, and not while the program starts
 * again after a crash, when somebody may hold it for the silence; but after the third one, when what is kept may be the reason and is not used any more. */
static uint8_t clears;                   /* taken, and the flash still has it: the power must stay on */
static void mute_all_clears(uint32_t ms)
{
    enum { HOLD_MS = 10000 };
    static uint8_t over;
    enum s32_save kept = s32_save_state();
    if (kept == SAVE_DONE || kept == SAVE_NO_ROOM) clears = 0;
    if (over) return;
    if (!s32_board_mute_all() || !S32_KEEP_AT || (s32_faults() && s32_faults() < CRASHES)) { over = 1; return; }
    if (ms < HOLD_MS) return;
    over = 1;
    s32_save_forget(ms);
    clears = 1;
    sg_identify(&dev, ms);               /* a box that keeps nothing shows too that the button was seen */
}

/* All four LEDs, and in place of what the ports have to say: steady when somebody looks for the box or it is being cleared, blinking when it cannot be cleared now, for the USB cable or for good. */
static uint8_t leds_for_all(int identify, uint8_t ports, uint32_t ms)
{
    enum s32_save kept = s32_save_state();
    if (clears && (kept == SAVE_USB || kept == SAVE_FAILED)) return ms & 512 ? 0x0f : 0;
    return clears || identify ? 0x0f : ports;
}

/* ---- start-up and slow work */
static void slow_tick(uint32_t ms, uint32_t links)
{
    static uint32_t next, heard_last, active_until;
    if (s32_chain.state) links = s32_chain.sockets;      /* the sampling instants are those of the sockets */
    if ((int32_t)(ms - next) < 0) return;
    next = ms + 50;
    for (unsigned side = 0; side < NET_PORTS; side++) {
        if (side && !(links & 2)) { phase[side].on = 0; break; }
        look_at(side);
        uint32_t check = s32_reg_read(R_RXCHECK), now = s32_reg_read(R_RXPHASE);
        unsigned other = rxphase_step(&phase[side], side, links >> side & 1, check, now, ms);
        if (other != now) s32_reg_write(R_RXPHASE, other);
        if (!side && is_time(ms, active_until)) active_until = ms;       /* or in 24.86 days it would lie in the future again */
        if (!side && (check ^ heard_last) & 0xff00ffff) { heard_last = check; active_until = ms + 100; }         /* a frame has begun, or a whole one has come */
    }
    look_at(SIDE_A);
    int identify = dev.identify_until != 0;
    s32_led_in_t in = { mode, links & 3, identify, (int32_t)(active_until - ms) > 0, side_state(SIDE_B), s32_chain, side_told != 0 };
    unsigned led = s32_led_reg(&in, ms);
    s32_reg_write(R_LED, led);           /* the console shows it */
    s32_board_leds(leds_for_all(identify, s32_led_pins(led), ms));
}

int main(void)
{
    s32_flash_lock();                    /* from here on nothing can change the flash without its keys, which s32_flash_change() alone has */
    uint8_t mac[6];
    s32_board_init();                    /* 48 V off, relays at the lowest step, outputs muted, before all that takes time */
    s32_board_systick_init();
    s32_usb_init();
    if (s32_fault_pause()) s32_wait_ms(3000);
    while (!s32_board_fpga_load()) {
        con_puts("FPGA load failed\n");
        s32_wait_ms(1000);
    }
    if (!s32_clocks_ready()) con_puts("FPGA registers do not answer\n");
    outputs_pause(1);
    aud_write(AUD_CTL, 0);
    pre_dirty = 1;                       /* 0 dB for inputs 1 to 16, the lowest step for 17 to 32 (SG_SAFE_FIRST), 48 V off, whatever was left */
    for (unsigned ch = 0; ch < SG_NPRE + SG_NOUT; ch++) sg_level(ch, SG_LEVEL_0DB);
    s32_wait_ms(250);                    /* the PLLs settle; converters and PHYs are in reset */
    s32_board_uid_mac(mac);
    device_init(mac, OUT_1_8);           /* what that position of the switch means on an SD16: 48 kHz, address by itself */
    address_default();
    s32_save_load(s32_faults() < CRASHES);
    net_init(&dev, tx_built, s32_board_uid_word(0));
    con_puts(dev.name); con_putc('\n');
    s32_clocks_start(dev.rate, mac);
    for (;;) {
        uint32_t ms = s32_millis(), links = s32_reg_read(R_STATUS);
        if ((links >> 19 & 3) == 1) links &= ~2u;        /* B at 10 Mbit/s, which the gateware does not speak: as if there was no cable */
        net_turn(ms, address_link(1, ms) ? links & 3 : 0);
        s32_clocks_tick(dev.rate, ms);
        apply_clock();
        ms = s32_millis();               /* the turn of the network can have taken a while: what follows looks at the hardware as it is now */
        silent = s32_front_mute_all(s32_board_mute_all(), ms);
        if (silent) settle_again();      /* 3 s after the release, as after a pause of the stream; and nothing else opens the outputs meanwhile */
        int settled = heard(ms) && !silent;
        outputs_tick(ms, settled);
        s32_board_outputs_mute(!(settled && clk.locked));
        sg_mute_tick(ms);
        sg_gain_tick(ms);
        preamp_again(ms);
        preamp_send();
        choose_ports(ms);
        mute_all_clears(ms);
        s32_save_step(ms, clk.locked, s32_usb_host());
        slow_tick(ms, links);
        if (s32_clocks_verify(dev.rate, mac, ms)) {
            for (unsigned ch = 0; ch < SG_NPRE; ch++) sg_level(ch, in_level[ch]);        /* with the others, if the start was not heard */
            const rate_t *kept = s32_save_rate();
            if (kept && !dev.next_rate) dev.next_rate = kept;    /* not earlier: the converters are released at 48 kHz until here */
        }
        s32_console_poll(mode);
    }
}
