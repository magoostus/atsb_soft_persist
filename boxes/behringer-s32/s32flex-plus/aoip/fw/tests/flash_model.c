/* Copyright (c) 2026 Rieger Gergő and the OpenStagebox contributors
 * License: PolyForm Noncommercial 1.0.0. */
/* See flash_model.h. Registers as in the manuals of STM32F10x and GD32F10x/F30x. */
#include "flash_model.h"
#include <stdlib.h>
#include <string.h>

enum { KEY = 0x40022004, OPTION_KEY = 0x40022008, STATE = 0x4002200C, CONTROL = 0x40022010, PAGE = 0x40022014, SIZE_KB = 0x1FFFF7E0, CLOCKS = 0x40021000 };
enum { BUSY = 1, WRONG = 4, DONE = 0x20, PG = 1, PER = 2, START = 0x40, LOCK = 0x80 };
enum { KEEP = 0x0801E000, KEEP_END = 0x08020000 };       /* a second time, on purpose: s32_flash.h must say the same */

model_t chip;
static uint32_t state, address, keys, busy_left;
static uint8_t before[MODEL_BYTES];

void model_new(unsigned kb, unsigned page)
{
    chip = (model_t){ .kb = kb, .page = page, .end = MODEL_FROM + 0x2000 + 60 * 1024, .sum = 0x5a5a1234, .left = -1, .least = UINT32_MAX, .control = LOCK, .erase_us = 40000 };
    memset(chip.flash, 0xff, sizeof chip.flash);
    for (unsigned i = 0; i < 0x2000 + 60 * 1024; i++) chip.flash[i] = (uint8_t)(i * 37 ^ i >> 8);
    memcpy(before, chip.flash, sizeof before);
    state = 0; keys = 0; busy_left = 0;
}

int model_open(void) { return !(chip.control & LOCK); }

unsigned model_damage(void)
{
    unsigned n = 0;
    for (unsigned i = 0; i < MODEL_BYTES; i++) n += chip.flash[i] != before[i] && (i < KEEP - MODEL_FROM || i >= KEEP_END - MODEL_FROM);
    return n;
}

/* Another step. Returns 1 if the power goes in the middle of it. */
static int begins(void) { chip.steps++; return chip.left >= 0 && chip.left-- == 0; }
static void touched(uint32_t at, uint32_t n)
{
    if (at < chip.least) chip.least = at;
    if (at + n > chip.most) chip.most = at + n;
    if (at < KEEP || at + n > KEEP_END) chip.wrong++;
}

uint32_t port_read(uint32_t at)
{
    switch (at) {
    case STATE: return state | (chip.busy || (busy_left && busy_left--) ? BUSY : 0);
    case CONTROL: return chip.control;
    case CLOCKS: return chip.clock_off ? 0x01000081u : 0x03030083u;
    }
    abort();
}
uint16_t port_read_half(uint32_t at)
{
    if (at == SIZE_KB) return (uint16_t)chip.kb;
    if (at < MODEL_FROM || at - MODEL_FROM >= MODEL_BYTES || at & 1) abort();
    return (uint16_t)(chip.flash[at - MODEL_FROM] | chip.flash[at - MODEL_FROM + 1] << 8);
}
void port_write(uint32_t at, uint32_t v)
{
    switch (at) {
    case KEY:
        /* A wrong key, or one while it is open, and the controller stays shut until the next reset, with a crash: never. */
        if (!(chip.control & LOCK) || v != (keys ? 0xCDEF89ABu : 0x45670123u)) { chip.wrong++; return; }
        if ((keys ^= 1) == 0) chip.control &= ~(uint32_t)LOCK;
        return;
    case OPTION_KEY: chip.wrong++; return;       /* the option bytes, with the protection of the chip among them */
    case STATE: state &= ~(v & (WRONG | 0x10 | DONE)); return;
    case PAGE: address = v; return;
    case CONTROL:
        if (busy_left) { chip.wrong++; return; }         /* it is still at work: no order, and not locked either */
        if (chip.control & LOCK) { if (v != LOCK) chip.wrong++; return; }
        /* Any other bit is one for the whole flash (4), for the option bytes (0x10, 0x20, 0x200) or for interrupts, and no two orders at once. */
        if (v & ~(uint32_t)(PG | PER | START | LOCK) || (v & PG && v & (PER | START)) || (v & START && !(v & PER)) || (v & LOCK && v != LOCK)) { chip.wrong++; return; }
        if (v & LOCK) { chip.control = LOCK; return; }
        chip.control = v & (PG | PER);
        if (chip.shrinks) chip.kb = 64;
        if (v & START && v & PER) {
            uint32_t from = address - address % chip.page, off = from - MODEL_FROM;
            chip.erases++;
            touched(from, chip.page);
            if (from < MODEL_FROM || off >= MODEL_BYTES) { chip.wrong++; return; }
            if (begins()) {              /* the cells are somewhere between */
                for (unsigned i = 0; i < chip.page; i++) chip.flash[off + i] |= (uint8_t)rand();
                chip.dead();
            }
            if (!chip.deaf) memset(chip.flash + off, 0xff, chip.page);
            if (chip.spent) chip.spent(chip.erase_us);
            busy_left = chip.busy_reads;
            state |= DONE;
        }
        return;
    }
    abort();
}
void port_write_half(uint32_t at, uint16_t v)
{
    chip.writes++;
    if (chip.control != PG) { chip.wrong++; return; }
    touched(at, 2);
    if (at < MODEL_FROM || at - MODEL_FROM >= MODEL_BYTES || at & 1) { chip.wrong++; return; }
    uint8_t *p = chip.flash + (at - MODEL_FROM);
    if (p[0] != 0xff || p[1] != 0xff) { chip.wrong++; state |= WRONG; return; }
    if (begins()) {                      /* some of the bits are there */
        v |= (uint16_t)rand();
        p[0] &= (uint8_t)v; p[1] &= (uint8_t)(v >> 8);
        chip.dead();
    }
    if (!chip.deaf) { p[0] = (uint8_t)v; p[1] = (uint8_t)(v >> 8); }
    if (chip.spent) chip.spent(70);
    state |= DONE;
}
const uint8_t *port_memory(uint32_t at) { return chip.flash + (at - MODEL_FROM); }
uint32_t port_exception(void) { return chip.exception; }
uint32_t port_program_end(void) { return chip.end; }
uint32_t port_program_sum(void) { return chip.sum; }
