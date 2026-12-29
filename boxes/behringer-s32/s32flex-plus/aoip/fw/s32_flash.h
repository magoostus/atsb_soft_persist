/* Copyright (c) 2026 Rieger Gergő and the OpenStagebox contributors
 * License: PolyForm Noncommercial 1.0.0.
 *
 * The one place of the program that changes the flash of its processor. Below 0x08002000 in the same flash lies the update mode, the only way back to another firmware: if it is ever hit, the box
 * is lost. So s32_flash_change() takes no address outside of one fixed area, whoever asks and whatever the reason.
 *
 * The area: 8 KB from S32_KEEP_AT on, two copies of 4 KB. fw/Makefile says where, s32.ld refuses a program that reaches into it, and here the same is asked again each time.
 *   - 4 KB is the largest page of this family of processors (1, 2 or 4 KB; which one the second kind of S32 has is not known), and each copy begins at a multiple of it: an erase never
 *     reaches out of its copy, whatever the size is.
 *   - It ends at 128 KB. The second kind of S32 has more than 71 KB: a program of 65,036 bytes ran there from 0x08002000 on, and controllers of this family come with 64 or 128 KB. The settings
 *     of Eq-Libre, which were kept on that unit, lay behind 118 KB too (public issue 3 of ATSB).
 *   - If the chip was smaller than it says and began again behind its end, the area would fall onto our own program, never onto the update mode: checked below for every size from 16 KB on. */
#ifndef S32_FLASH_H
#define S32_FLASH_H
#include <stdint.h>

/* 0: this program has no such area, it is the one behind the loader (SLOT=shared), whose place that is. */
#ifndef S32_KEEP_AT
#define S32_KEEP_AT     0x0801E000u
#endif
#define S32_KEEP_COPY   4096u                /* bytes of a copy, and the largest page there is */
#define S32_KEEP_BYTES  (2 * S32_KEEP_COPY)
#define S32_KEEP_ERASED 1024u                /* what one call erases at least: the smallest page there is */
#define S32_UPDATE_END  0x2000u              /* the update mode lies below, from the start of the flash */
_Static_assert(S32_KEEP_AT % S32_KEEP_COPY == 0, "no page has a part of a copy and a part of something else");
_Static_assert(!S32_KEEP_AT || (S32_KEEP_AT & 0x3fff) >= S32_UPDATE_END, "a smaller flash that repeats itself does not show the update mode there");

/* Whether settings can be kept here. */
enum s32_flash { S32_FLASH_READY, S32_FLASH_NO_AREA, S32_FLASH_SIZE };       /* the last one: the size that the chip says is no size, or too small for the area */
enum s32_flash s32_flash_state(void);
/* The area, to read. 0 unless it is ready. */
const uint8_t *s32_flash_area(void);

/* The check sum in the head of our program, by which settings of another program or of another write are told apart. */
uint32_t s32_flash_program(void);
/* What stands in entry 13 of our vector table, which a Cortex-M does not use: "KEEP". By it ATSB Flasher knows a program that keeps settings, and puts the number of the write in its place
 * (numbered() in s32_packing.py). Programs without it go out as they are in their file. */
#define S32_KEEP_WORD   0x5045454Bu

/* Locks the controller of the flash if whoever ran before us, the update mode, has left it open. The first thing of main(), and s32_flash_change() does it by itself. */
void s32_flash_lock(void);
/* It has been found open since the start: for the console. */
extern uint8_t s32_flash_was_open;

/* Erases the page that begins at the address `at` (`half` 0), or writes the 16 bits `*half` there, which must be erased. Returns 1 if the flash then has it.
 *
 * The processor stands still meanwhile, SysTick too, but not the audio. The data sheets of the maker say 45 ms for a page as a rule and 800 at most, and up to 0.22 ms for 16 bits: GD32F303xB,
 * 128 KB, Rev 1.3, and GD32F303xx, with the xC of 256 KB, Rev 3.5. Nobody has measured it on an S32. The tests take 800, and the gateware takes the program for dead after 1000 without a sign of
 * life. So never two erases without a turn of the main loop and such a sign between them (s32_save.c).
 *
 * Refused, with 0 and no more done to the controller than to lock it: an address that is not in the area or not even, a call out of
 * a crash or an interrupt, a flash that is busy, a place that is not erased, and the area while it is not ready. The controller is locked before and after. */
int s32_flash_change(uint32_t at, const uint16_t *half);

#endif
