/* Copyright (c) 2026 Rieger Gergő and the OpenStagebox contributors */
/* The box that this program is built for. What differs between the boxes is in one description for each, boxes/shared/lineup/<box>.h, the same for every firmware of the box: -DBOX=sd8
 * chooses it, without that it is the SD16. docs/lineup.md has the whole. This file adds what only this program makes of it.
 *
 * BOX_INPUTS is the last word on which preamps exist: no gain and no 48 V is taken for a channel above it. SG_NPRE and SG_NOUT (sg.h) are the numbering of the channels in the
 * gateware, 16 and 12 for every box with the gateware of the SD16. */
#ifndef BOX_H
#define BOX_H

#ifndef BOX
#define BOX sd16
#endif
#define BOX_QUOTED(path)      #path
#define BOX_DESCRIPTION(box)  BOX_QUOTED(../../../shared/lineup/box.h)
#include BOX_DESCRIPTION(BOX)

/* How many values a list of the web page has, as a character from '0' on (web_state.c): for each input, each output, each analogue output; BOX_LIST_DIGITAL: digital outputs. */
#define BOX_LIST_0  "0"
#define BOX_LIST_4  "4"
#define BOX_LIST_8  "8"
#define BOX_LIST_12 "<"
#define BOX_LIST_16 "@"
#define BOX_LIST_32 "P"
#define BOX_LIST_(n)     BOX_LIST_##n
#define BOX_LIST(n)      BOX_LIST_(n)
#define BOX_PER_INPUT    BOX_LIST(BOX_INPUTS)
#define BOX_PER_OUTPUT   BOX_LIST(BOX_OUTPUTS)
#define BOX_PER_ANALOGUE BOX_LIST(BOX_ANALOGUE)
#define BOX_LIST_DIGITAL BOX_LIST(BOX_DIGITAL)

/* The OUT switch, which the original controller reports: a box without one says BOX_NO_SWITCH and begins like an SD16 on 1-8. */
#ifdef BOX_NO_SWITCH
#define BOX_OUT_SWITCH 0
#else
#define BOX_OUT_SWITCH 1
#endif

#define BOX_NAME_LEN     (sizeof BOX_NAME - 1)
_Static_assert(BOX_OUTPUTS == BOX_ANALOGUE + BOX_DIGITAL, "the description of the box");

/* What a board of the box may not do yet, said by the build of its gateware (boxes/shared/lattice/boards/<box>.mk.txt). */
#ifndef BOX_RATES
#define BOX_RATES 4                          /* sample rates offered, in the order of rate.c: 2, 44.1 and 48 kHz only */
#endif
#ifndef BOX_PREAMPS_OFF
#define BOX_PREAMPS_OFF 0                    /* 1: no message ever asks for gain or 48 V. The gateware of such a board has its own lock */
#endif

#endif
