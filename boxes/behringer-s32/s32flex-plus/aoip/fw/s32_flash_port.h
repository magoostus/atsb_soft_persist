/* Copyright (c) 2026 Rieger Gergő and the OpenStagebox contributors
 * License: PolyForm Noncommercial 1.0.0.
 *
 * How s32_flash.c reaches the flash controller, and nothing else: the tests put a model of it in this place (tests/flash_model.h, which has the same guard). Whoever includes this
 * besides s32_flash.c breaks the one rule of that file. */
#ifndef S32_FLASH_PORT_H
#define S32_FLASH_PORT_H
#include <stdint.h>

static inline uint32_t port_read(uint32_t at) { return *(volatile const uint32_t *)at; }
static inline uint16_t port_read_half(uint32_t at) { return *(volatile const uint16_t *)at; }
static inline void port_write(uint32_t at, uint32_t v) { *(volatile uint32_t *)at = v; }
static inline void port_write_half(uint32_t at, uint16_t v) { *(volatile uint16_t *)at = v; }
/* The flash from `at` on, as memory to read. */
static inline const uint8_t *port_memory(uint32_t at) { return (const uint8_t *)at; }
/* Number of the exception that is being handled, 0 in the main program: a crash and SysTick are none. */
static inline uint32_t port_exception(void) { uint32_t n; __asm__ volatile ("mrs %0, ipsr" : "=r" (n)); return n; }
/* First address behind the program, with the start values of its variables, which come last (s32.ld). */
extern const uint32_t _sidata, _sdata, _edata;
static inline uint32_t port_program_end(void) { return (uint32_t)&_sidata + ((uint32_t)&_edata - (uint32_t)&_sdata); }
/* The check sum that the update mode asks for in the head of the program, entry 9 of the vector table: another one for every program, and with ATSB Flasher for every write. */
extern const void *const __VECTORS[];
static inline uint32_t port_program_sum(void) { return port_read((uint32_t)__VECTORS + 4 * 9); }

#endif
