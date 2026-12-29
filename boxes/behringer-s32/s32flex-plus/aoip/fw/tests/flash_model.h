/* Copyright (c) 2026 Rieger Gergő and the OpenStagebox contributors
 * License: PolyForm Noncommercial 1.0.0. */
/* A model of the flash controller of the S32 in the place of s32_flash_port.h: what s32_flash.c does to the registers happens here to 256 KB of memory, as on the chip. An erase sets a whole page to
 * ones, a write only clears bits and takes place in half words, nothing happens while the controller is locked, and the power may go in the middle of any step. */
#ifndef S32_FLASH_PORT_H
#define S32_FLASH_PORT_H
#include <stdint.h>

enum { MODEL_FROM = 0x08000000, MODEL_BYTES = 256 * 1024 };
typedef struct {
    uint8_t  flash[MODEL_BYTES];
    unsigned kb, page;                   /* what the chip says of its size; bytes of a page */
    uint32_t end, sum;                   /* of the program: its first free address, and the check sum in its head */
    uint32_t exception, clock_off, busy; /* a crash or an interrupt; the oscillator of the chip stands still; never done */
    uint32_t control;                    /* the control register, locked at first: a test can begin with one that somebody has left open */
    int      shrinks, deaf;              /* says another size as soon as a change is prepared; takes nothing, and says that all is well */
    uint32_t busy_reads;                 /* an erase leaves it busy for so many looks at its state, as on a chip whose processor goes on meanwhile */
    int      left;                       /* steps until the power goes, -1: never */
    void   (*dead)(void);                /* what happens then, does not come back */
    unsigned steps, erases, writes;      /* so many have begun */
    unsigned wrong;                      /* what never may happen: a change outside of the settings, a write into what is not erased, a key at the wrong moment, a bit of the controller that is not ours */
    void   (*spent)(uint32_t us);        /* told how long the processor has stood still; 0: nobody asks */
    uint32_t erase_us;                   /* that much for an erase */
    uint32_t least, most;                /* bounds of all that was changed */
} model_t;
extern model_t chip;
/* An empty flash with a program of 60 KB in it and the update mode below, a chip of `kb` KB with pages of `page` bytes. */
void model_new(unsigned kb, unsigned page);
/* Bytes below the settings or behind them that are not as model_new() has made them. */
unsigned model_damage(void);
/* The controller is not locked: never after a call. */
int model_open(void);

uint32_t port_read(uint32_t at);
uint16_t port_read_half(uint32_t at);
void port_write(uint32_t at, uint32_t v);
void port_write_half(uint32_t at, uint16_t v);
const uint8_t *port_memory(uint32_t at);
uint32_t port_exception(void);
uint32_t port_program_end(void);
uint32_t port_program_sum(void);

#endif
