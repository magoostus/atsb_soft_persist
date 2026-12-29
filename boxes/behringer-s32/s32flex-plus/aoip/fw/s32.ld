/* Copyright (c) 2026 S32 AoIP port contributors
 * License: PolyForm Noncommercial 1.0.0.
 *
 * S32 GD32F303 AoIP application image linker script.
 * The Makefile says where the image lies, SLOT_BASE and SLOT_BYTES: alone in
 * the box at 0x08002000, where the stock bootloader starts it, or behind the
 * SoundGrid program at 0x0801D000, where the loader of ../../mcu/s32-loader
 * does. The image is packed with mcu_image.py before flashing.
 * RAM: 20 KB. One kind of S32 has 48 KB, the other one less: programs linked
 * for 48 and for 32 KB did not start there, one for 20 KB did (found by
 * Eq-Libre, public issue 3 of ATSB). So this one stays within 20 KB on both.
 * Nothing here flashes the box. */
MEMORY
{
    FLASH (rx) : ORIGIN = SLOT_BASE, LENGTH = SLOT_BYTES
    RAM  (rwx) : ORIGIN = 0x20000000, LENGTH = 20K
}

ENTRY(Reset_Handler)

_estack = ORIGIN(RAM) + LENGTH(RAM);
_min_stack = 0x1000;

SECTIONS
{
    .vector_table ORIGIN(FLASH) :
    {
        KEEP(*(.vector_table))
    } > FLASH

    .text :
    {
        *(.text .text.*)
        . = ALIGN(4);
    } > FLASH

    .rodata :
    {
        *(.rodata .rodata.*)
        *(.data.rel.ro .data.rel.ro.*)
        . = ALIGN(4);
    } > FLASH

    .data : ALIGN(4)
    {
        _sdata = .;
        *(.data .data.*)
        . = ALIGN(4);
        _edata = .;
    } > RAM AT > FLASH
    _sidata = LOADADDR(.data);

    /* Kept over a reset (s32_fault.c), if the bootloader leaves it alone. Low in the RAM, because the loader has its stack and two buffers of 4 KB at the top; its variables are a few
     * bytes at the bottom, below these. */
    .noinit (NOLOAD) : ALIGN(4)
    {
        *(.noinit)
        _enoinit = .;
    } > RAM

    .bss (NOLOAD) : ALIGN(4)
    {
        _sbss = .;
        *(.bss .bss.*)
        *(COMMON)
        . = ALIGN(4);
        _ebss = .;
    } > RAM

    /DISCARD/ :
    {
        *(.ARM.exidx .ARM.exidx.*)
        *(.ARM.extab .ARM.extab.*)
    }
}

ASSERT(ADDR(.vector_table) == ORIGIN(FLASH), "vector table must sit at the app base")
/* The settings lie behind the program and never in it (s32_flash.h), and nowhere if KEEP_AT is 0. */
ASSERT(KEEP_AT == 0 || ORIGIN(FLASH) + LENGTH(FLASH) <= KEEP_AT, "the program reaches into the place of the settings")
ASSERT(SIZEOF(.vector_table) == 84 * 4, "vector table must hold 16 + 68 entries")
/* How deep the stack can get is worked out by check_stack.py for each program: some 800 bytes. */
ASSERT(_ebss + _min_stack <= _estack, "less than 4 KB RAM left for the stack")
/* 12 KB at the top for the loader, if it has 20 KB too. */
ASSERT(_enoinit <= 0x20002000, "the loader would write over .noinit")
