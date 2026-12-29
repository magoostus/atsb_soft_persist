/* Copyright (c) 2026 S32 AoIP port contributors
 * License: PolyForm Noncommercial 1.0.0.
 *
 * Sample rate, resets of converters and PHYs, and the order in which they come: at the start and when the rate changes. The outputs are muted by whoever calls (s32_main.c). */
#ifndef S32_CLOCKS_H
#define S32_CLOCKS_H
#include "rate.h"
#include <stdint.h>

/* Waits, and lets the USB console go on. */
void s32_wait_ms(uint32_t ms);
/* The start. Our address goes to the gateware, then the converters are released and set up, and the PHYs last. Takes 250 ms. */
void s32_clocks_start(const rate_t *r, const uint8_t mac[6]);
/* The converters go into reset and the clocks change to rate `to`. Returns the sample counter at the change. s32_clocks_tick() releases the converters and sets them up later. */
uint32_t s32_clocks_change(const rate_t *from, const rate_t *to, uint32_t ms);
/* The two ports carry something else from now on, one network or two (info_two, info.h): their PHYs go into reset meanwhile, as if both cables were out for 2 s. The audio clocks go on. 0: not now, a
 * change of the rate is under way; to be called again. */
int s32_clocks_ports(const rate_t *r);
/* On every turn of the main loop: what a change has left to do. */
void s32_clocks_tick(const rate_t *r, uint32_t ms);
/* After the FPGA has started and before anything is written to it: waits until its registers answer, 1 s at most. 0: they do not. */
int s32_clocks_ready(void);
/* On every turn too: writes the start again until the gateware has kept it. 1 once, when it has. */
int s32_clocks_verify(const rate_t *r, const uint8_t mac[6], uint32_t ms);

#endif
