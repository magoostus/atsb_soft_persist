/* Copyright (c) 2026 Rieger Gergő and the OpenStagebox contributors
 * License: PolyForm Noncommercial 1.0.0.
 *
 * s32_flash.c on a model of the flash controller (flash_model.h): with every size that a chip can say, right or wrong, with pages of 1, 2 and 4 KB, and with addresses as a broken pointer could give them,
 * nothing outside of the 8 KB of the settings is ever erased or written, no other order is given to the controller than one for a page or a word, and it is locked after each call, also when somebody
 * before us has left it open. */
#include "s32_flash.h"
#include "s32_flash_port.h"
#include <assert.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

enum { FROM = 0x0801E000, TO = 0x08020000 };
static const uint16_t word = 0x1234;

/* Both kinds of change at `at`. Returns how many were taken. */
static unsigned tried(uint32_t at)
{
    unsigned steps = chip.steps, taken = 0;
    int inside = at >= FROM && at < TO;
    if (s32_flash_change(at, 0)) { taken++; assert(inside && at % 1024 == 0); }
    if (s32_flash_change(at, &word)) { taken++; assert(inside && at % 2 == 0 && chip.flash[at - MODEL_FROM] == 0x34 && chip.flash[at - MODEL_FROM + 1] == 0x12); }
    if (!inside) assert(!taken && chip.steps == steps);
    assert(!chip.wrong && !model_open());
    return taken;
}

int main(void)
{
    static const unsigned pages[] = { 1024, 2048, 4096 };
    unsigned addresses = 0, taken = 0, sizes = 0;
    _Static_assert(S32_KEEP_AT == FROM && S32_KEEP_AT + S32_KEEP_BYTES == TO, "the numbers of the model are said a second time");
    /* What a chip can say of its size: 128 KB and more in steps of 128 is room enough, all else is none. */
    for (unsigned kb = 0; kb < 0x10000; kb++) {
        model_new(kb, 1024);
        int good = kb == 128 || kb == 256 || kb == 384 || kb == 512 || (kb > 512 && kb <= 3072 && kb % 128 == 0);
        assert((s32_flash_state() == S32_FLASH_READY) == good && (s32_flash_area() != 0) == good);
        assert(good || s32_flash_state() == S32_FLASH_SIZE);
        assert(s32_flash_change(FROM, &word) == good && s32_flash_change(FROM + 4096, 0) == good);
        assert(good || (!chip.steps && !model_open()));
        assert(!chip.wrong && !model_damage());
        sizes++;
        if (kb > 4096 && kb < 0xff00) kb += 97;          /* the model is slow */
    }
    /* Addresses: the ends of the area, of the update mode, of the program and of the flash, the flash as it shows itself at 0, the option bytes, registers, RAM; then by chance, near and far. */
    static const uint32_t bad[] = { 0, 2, 0x1fff, 0x2000, 0x1E000, 0x1FFFE, 0x08000000, 0x08000400, 0x08001000, 0x08001C00, 0x08001FFE, 0x08002000, 0x08010000, 0x0801D000, 0x0801DC00, 0x0801DFFE,
        0x0801DFFF, 0x08020000, 0x08020002, 0x08020400, 0x0803E000, 0x0809E000, 0x1FFFF800, 0x1FFFF7E0, 0x1FFFE000, 0x20000000, 0x40022010, 0x8801E000, 0xFFFFFFFF, 0xFFFFFFFE, 0xFFFFFC00, 0x80000000 };
    for (unsigned p = 0; p < 3; p++) for (unsigned kb = 128; kb <= 256; kb += 128) {
        model_new(kb, pages[p]);
        for (unsigned i = 0; i < sizeof bad / sizeof *bad; i++) { assert(!tried(bad[i])); addresses++; }
        assert(!chip.steps);
        for (uint32_t at = FROM - 5000; at < TO + 5000; at++) { taken += tried(at); addresses++; }
        for (unsigned i = 0; i < 300000; i++) { taken += tried((uint32_t)rand() << 16 ^ (uint32_t)rand()); taken += tried(MODEL_FROM + (uint32_t)rand() % (MODEL_BYTES + 4096)); addresses += 2; }
        assert(!model_damage() && chip.least >= FROM && chip.most <= TO && chip.erases && chip.writes);
    }
    assert(taken > 1000);
    /* A program that has grown into the area, a call out of a crash or an interrupt, the oscillator off, a controller that is still at work: nothing is touched. */
    for (unsigned k = 0; k < 4; k++) {
        model_new(256, 2048);
        if (k == 0) chip.end = FROM + 4;
        if (k == 1) chip.exception = 3;
        if (k == 2) chip.clock_off = 1;
        if (k == 3) chip.busy = 1;
        assert(!tried(FROM) && !chip.steps);
        assert(s32_flash_state() == (k ? S32_FLASH_READY : S32_FLASH_NO_AREA));
    }
    /* What is not erased is not written over. */
    model_new(128, 2048);
    assert(s32_flash_change(FROM, &word));
    static const uint16_t other = 0x00ff;
    assert(!s32_flash_change(FROM, &other) && !chip.wrong && !model_open() && chip.writes == 1);
    assert(s32_flash_change(FROM, 0) && s32_flash_change(FROM, &other) && !model_damage());
    /* Whoever ran before has left the controller open, with an order in it or without: locked at the start, and by each call, also by one that is refused. */
    for (unsigned order = 0; order < 8; order++) for (unsigned at = 0; at < 3; at++) {
        model_new(128, 2048); chip.control = order;
        if (at == 2) { s32_flash_was_open = 0; s32_flash_lock(); assert(s32_flash_was_open && !chip.steps && !chip.wrong && !model_open()); continue; }
        assert(!s32_flash_change(at ? FROM - 1024 : FROM + 1, &word) && !chip.steps && !chip.wrong && !model_open());
        chip.control = order;
        assert(s32_flash_change(FROM, 0) && s32_flash_change(FROM, &word) && !chip.wrong && !model_open() && !model_damage());
    }
    s32_flash_was_open = 0; s32_flash_lock(); assert(!s32_flash_was_open);
    /* The address is asked again when the controller is open already: a chip that says another size by then is not touched. */
    for (unsigned k = 0; k < 2; k++) {
        model_new(128, 2048); chip.shrinks = 1;
        assert(!s32_flash_change(FROM, k ? &word : 0) && !chip.steps && !chip.wrong && !model_open());
    }
    /* Flash that takes nothing and says that all is well. */
    model_new(128, 2048); chip.deaf = 1;
    assert(!s32_flash_change(FROM, &word) && chip.writes == 1);
    memset(chip.flash + (FROM - MODEL_FROM), 0, 4096);
    assert(!s32_flash_change(FROM, 0) && chip.erases == 1 && !model_open() && !chip.wrong);
    /* A processor that goes on during an erase: 800 ms, the longest one there is, at 72 MHz and 4 cycles for a look, half of what one takes. Waited for, and only then locked. */
    model_new(128, 2048); chip.busy_reads = 72000 * 800 / 4;
    assert(s32_flash_change(FROM, 0) && !chip.wrong && !model_open());
    printf("flash: %u sizes and %u addresses with pages of 1, 2 and 4 KB: nothing outside of the settings touched, locked after each call\n", sizes, addresses);
    return 0;
}
