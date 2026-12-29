/* Copyright (c) 2026 Norman Alié and the OpenStagebox contributors
 * SD16 port: Rieger Gergő */
/* Following the audio block (rtl/audio/audio.v): when to reprogram it from the control plane
 * (sg.c), and how. No direct I/O: the platform provides audio_hw() and audio_ms(); sg_now()
 * comes from sg.h. Tested on the host by tests/host/audioswitch.c. */
#ifndef AUDIO_H
#define AUDIO_H
#include "sg.h"
#include <stdint.h>

/* Call on every turn of the main loop. `test`: inputs replaced by the test signal (mask).
 * Returns 1 when the audio block was reprogrammed because the clock role changed (the platform
 * then pauses the outputs while the PLL relocks), 0 otherwise. */
int audio_follow(sg_t *s, unsigned test);

/* Provided by the platform. */
void audio_hw(unsigned n, uint32_t v);          /* write register n of the audio block */
uint32_t audio_ms(void);                        /* milliseconds */
/* Changes the time that the outputs wait (sg_play_wait()), when a configuration asks for another one while they play. 1: they have to be
 * silent now (outputs_hold()), 4 ms at 48 kHz. A shorter wait is taken only when the wish has settled. What is sent goes on all the while.
 * `playing`: the outputs are open (outputs_playing()); if not, the new wait is written at once. Call on every turn of the main loop, after audio_follow(). */
int audio_retime(int playing);

#endif
