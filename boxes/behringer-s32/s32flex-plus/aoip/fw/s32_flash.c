/* Copyright (c) 2026 Rieger Gergő and the OpenStagebox contributors
 * License: PolyForm Noncommercial 1.0.0.
 *
 * See s32_flash.h. The registers are those of the STM32F1 and of the GD32F10x and F30x, for their first 512 KB. The order of an erase and of a write is that of their manuals, and ran on an S32 of the
 * second kind in the build of Eq-Libre (public issue 3 of ATSB). */
#include "s32_flash.h"
#include "s32_flash_port.h"

enum { KEY = 0x40022004, STATE = 0x4002200C, CONTROL = 0x40022010, PAGE = 0x40022014, SIZE_KB = 0x1FFFF7E0, CLOCKS = 0x40021000 };
enum { BUSY = 0x01, WRONG = 0x04, PROTECTED = 0x10, DONE = 0x20 };       /* STATE; written back, the last three are cleared */
enum { WRITE = 0x01, ERASE = 0x02, START = 0x40, LOCK = 0x80 };          /* CONTROL */
enum { OWN_CLOCK = 0x02 };                                               /* CLOCKS: the flash is written by the oscillator of the chip itself, which must run */

enum s32_flash s32_flash_state(void)
{
    if (!S32_KEEP_AT || port_program_end() > S32_KEEP_AT) return S32_FLASH_NO_AREA;
    /* These chips have 16, 32, 64, 128, 256 KB and then steps of 128, up to 3 MB. */
    unsigned kb = port_read_half(SIZE_KB);
    return kb % 128 || kb > 3072 || kb * 1024 < (S32_KEEP_AT & 0xffffff) + S32_KEEP_BYTES ? S32_FLASH_SIZE : S32_FLASH_READY;
}

const uint8_t *s32_flash_area(void) { return s32_flash_state() == S32_FLASH_READY ? port_memory(S32_KEEP_AT) : 0; }

uint32_t s32_flash_program(void) { return port_program_sum(); }

/* All `n` bytes from `at` on are in the area, which there is. */
static int inside(uint32_t at, uint32_t n)
{
    return s32_flash_state() == S32_FLASH_READY && at >= S32_KEEP_AT && at - S32_KEEP_AT <= S32_KEEP_BYTES - n && at % n == 0;
}

/* Waits for the end. A turn takes some 8 cycles of 72 MHz, so this gives up after some 4 s: five times the longest erase (s32_flash.h), also if the processor does not stand still meanwhile. */
static int ended(void)
{
    uint32_t state = BUSY;
    for (uint32_t i = 0; i < 40000000 && state & BUSY; i++) state = port_read(STATE);
    return (state & (BUSY | WRONG | PROTECTED)) == 0;
}

uint8_t s32_flash_was_open;

__attribute__((noinline)) void s32_flash_lock(void)
{
    if (port_read(CONTROL) & LOCK) return;
    s32_flash_was_open = 1;
    port_write(CONTROL, LOCK);
}

/* Never in line, as the one above: check_flash_alone.py looks for both in the finished program, and that no other place in it has the keys. */
__attribute__((noinline)) int s32_flash_change(uint32_t to, const uint16_t *half)
{
    volatile uint32_t at = to;               /* read anew for each check and for the write itself */
    const uint32_t n = half ? sizeof *half : S32_KEEP_ERASED;
    const uint16_t v = half ? *half : 0xffff;
    s32_flash_lock();                    /* whatever is asked for, and the keys are taken from a locked controller only */
    if (!inside(at, n) || port_exception() || !(port_read(CLOCKS) & OWN_CLOCK) || port_read(STATE) & BUSY) return 0;
    if (half && port_read_half(at) != 0xffff) return 0;
    port_write(KEY, 0x45670123);
    port_write(KEY, 0xCDEF89AB);
    port_write(STATE, WRONG | PROTECTED | DONE);
    port_write(CONTROL, half ? WRITE : ERASE);
    uint32_t where = at;
    int right = inside(where, n);
    if (right && half) port_write_half(where, v);
    else if (right) {
        port_write(PAGE, where);
        port_write(CONTROL, ERASE | START);
    }
    right = ended() && right;
    port_write(CONTROL, LOCK);
    for (uint32_t i = 0; right && i < n; i += 2) right = port_read_half(where + i) == v;
    return right;
}
