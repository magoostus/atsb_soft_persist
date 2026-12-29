/* Copyright (c) 2026 S32 AoIP port contributors
 * Copyright (c) 2026 Rieger Gergő and the OpenStagebox contributors
 * License: PolyForm Noncommercial 1.0.0.
 *
 * What somebody has set, kept over power-off in the flash of the processor (s32_flash.h). From the version of Eq-Libre, on whose S32 subscriptions, names, latency, rate and preferred leader were
 * kept so (public issue 3 of ATSB); the gains, the outputs, fixed addresses and multicast flows are added. The rules: docs/saved-settings.md of the repository.
 *
 *   Kept: names of the unit and of its channels, subscriptions of the outputs, multicast flows, latency, sample rate, preferred leader, fixed addresses, one network or two, gain of
 *   the inputs, full scale of the outputs. Never 48 V: it is off after every start. The outputs open as after any other start, when a stream has settled under a locked clock.
 *
 * Two copies are written in turns, each with a number and a check sum that is written last. When the power goes in the middle, the older one counts. Each belongs to one write of one program: after
 * another write over USB nothing of it is taken, if ATSB Flasher made that write or the program is another one.
 *
 * It is written when nothing has changed for 10 s, only what has changed, and MOST times in an hour, because flash wears out: the 10,000 erases that a page stands are more than four months of nothing but that.
 * And only when the clock of the network is locked, 20 s after the start at the earliest, and with no computer at the USB socket, where the next thing may be a new firmware. */
#ifndef S32_SAVE_H
#define S32_SAVE_H
#include <stdint.h>

/* For the page (`kept`), the console and the tests. */
enum s32_save {
    SAVE_DONE,                           /* all that is in force is kept */
    SAVE_SOON,                           /* something has changed and will be kept in a moment */
    SAVE_WAITS,                          /* for the clock of the network */
    SAVE_USB,                            /* for the USB cable to be taken out */
    SAVE_HOUR,                           /* for the next hour */
    SAVE_NO_ROOM,                        /* this chip has no room for it, or says so: nothing is kept */
    SAVE_FAILED,                         /* the flash has not taken it: nothing more is kept until the next start */
    SAVE_OFF                             /* the program has crashed three times since power came: what is kept is left alone and not used until power-off */
};
enum s32_save s32_save_state(void);

/* Takes over what is kept: after device_init() and address_default(), before the network starts. `use` 0: not now, it may be the reason of crashes (SAVE_OFF). */
void s32_save_load(int use);
/* The sample rate that was kept, if it is another one than after a start, once: the main loop changes to it when the gateware is ready, as for a controller. Else 0. */
const struct rate *s32_save_rate(void);
/* On every turn of the main loop: a look, or the next small step of a write. `locked`: the clock is; `usb`: a computer is at the USB socket. */
void s32_save_step(uint32_t ms, int locked, int usb);
/* Everything back to what it is without anything kept, 48 V off, and both copies go: at once in force, in the flash when s32_save_step() may write, 20 s after the start at the earliest. Until then
 * s32_save_state() is not SAVE_DONE, and whoever switches off finds all of it again. */
void s32_save_forget(uint32_t ms);

#endif
