/* Copyright (c) 2026 Rieger Gergő and the OpenStagebox contributors */
/* The box that this program is built for. What differs between the boxes is in one description for each, boxes/shared/lineup/<box>.h, the same for every firmware of the box: -DBOX=sd8
 * chooses it, without that it is the SD16. docs/lineup.md has the whole. This file adds what only this program makes of it.
 *
 * BOX_INPUTS is the last word on which preamps exist: no gain and no 48 V is taken for a channel above it, from LV1, the web page or JTAG.
 * SG_NPRE (sg.h) stays 16 for boxes with fewer: it is the numbering of the channels in the gateware and in the IONIC 16, whose inputs 9 to
 * 16 are silent on an SD8. */
#ifndef BOX_H
#define BOX_H

#ifndef BOX
#define BOX sd16
#endif
#define BOX_QUOTED(path)      #path
#define BOX_DESCRIPTION(box)  BOX_QUOTED(../../../shared/lineup/box.h)
#include BOX_DESCRIPTION(BOX)

#define BOX_WORD_(a, b, c, d) ((uint32_t)(a) | (uint32_t)(b) << 8 | (uint32_t)(c) << 16 | (uint32_t)(d) << 24)
#define BOX_WORD(four)        BOX_WORD_(four)
#define BOX_HOST_WORD         BOX_WORD(BOX_HOST_FOUR)          /* the name in a request of DHCP, as it lies in memory */

/* 32 inputs and 16 outputs: the wide gateware (WIDE in rtl/audio/audio.v), with more memory, another identity (identity.h) and more streams (sg.h). */
#define BOX_WIDE (BOX_INPUTS > 16)

/* What a board of the box may not do yet, said by the build of its gateware (boxes/shared/lattice/boards/<box>.mk.txt). */
#ifndef BOX_RATES
#define BOX_RATES 4                      /* sample rates offered, in the order of sg.c: 2, 44.1 and 48 kHz only */
#endif
#ifndef BOX_PREAMPS_OFF
#define BOX_PREAMPS_OFF 0                /* 1: no message ever asks for gain or 48 V. The gateware of such a board has its own lock */
#endif
#ifndef BOX_SAYS_NO_CLOCK
#define BOX_SAYS_NO_CLOCK 0              /* 1: a board on which the converter clock is not proven. Without it the page says so, and LV1 shows 0.0 as the temperature */
#endif

#endif
