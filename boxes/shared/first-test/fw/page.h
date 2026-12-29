/* Copyright (c) 2026 Rieger Gergő and the OpenStagebox contributors */
/* What the one web page of the test image shows. */
#ifndef PAGE_H
#define PAGE_H
#include <stdint.h>

struct facts {
    uint32_t seconds;                    /* since the start */
    uint32_t links;                      /* bit 0 port A, bit 1 port B */
    uint32_t check[2], phase[2];         /* R_RXCHECK and R_RXPHASE (hal.h) of each port */
    uint32_t chip_id[2], chip_at[2];     /* R_CHIP_ID and R_CHIP_AT (look.h) of each port */
    uint32_t pll_hz;                     /* sample rate that comes back from the PLL, which the original controller sets up */
    uint32_t controller_writes, controller_word;     /* writes of that controller into its register 0x0E, and the last one: 0 writes mean that it does not talk to us */
    uint32_t bus;                        /* R_BUS (look.h) */
};
/* Provided by main.c. */
void page_facts(struct facts *f);

#endif
