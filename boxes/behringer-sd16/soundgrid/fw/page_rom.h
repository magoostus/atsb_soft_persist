/* Copyright (c) 2026 Rieger Gergő and the OpenStagebox contributors */
/* The packed web page as words, most of it beside the program (rtl/cpu/prog_rom.v), the rest of it in program memory. */
#ifndef PAGE_ROM_H
#define PAGE_ROM_H
#include "box.h"
#include <stdint.h>

#ifdef FEW_BLOCK_RAMS
#define PAGE_BESIDE 896                       /* 32 inputs, and the program memory of an SD16 */
#else
#define PAGE_BESIDE (BOX_WIDE ? 1536 : 896)   /* words there; pack_page.py cuts the page by it (PAGE_BESIDE of the Makefile) */
#endif

/* Word `i` of the first PAGE_BESIDE. Provided by the platform. */
uint32_t page_beside(unsigned i);

#endif
