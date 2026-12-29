/* Copyright (c) 2026 Norman Alié and the OpenStagebox contributors
 * SD16 port: Rieger Gergő */
/* The start of ../base/sd16/fw/start.S, then nothing up to 35.5 KB: board.c begins in the fifth part of the program memory, the half one,
 * and ends in the sixth, the quarter one. With the large memory (rtl/soc.v) both are whole ones, and it begins at 39.5 KB. */
#include "start.S"
    .section .init
#if RAM_BYTES > 9216
    .org 0x9E00
#else
    .org 0x8E00
#endif
