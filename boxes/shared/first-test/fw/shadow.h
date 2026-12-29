/* Copyright (c) 2026 Rieger Gergő and the OpenStagebox contributors */
/* Included before every file (Makefile), as that of the SD16 (boxes/behringer-sd16/aoip/fw/shadow.h), which says why: the headers that are to win over the neighbours of a shared file come
 * first. A file of its own because that one brings the web state and the event log of the audio unit with it. */
#if !defined SHADOW_H && !defined __ASSEMBLER__
#define SHADOW_H
#define ONE_COPY __attribute__((noinline))
#include "box.h"
#include "sg.h"
#include "hal.h"
#endif
