/* Copyright (c) 2026 Rieger Gergő and the OpenStagebox contributors */
/* Our name on the network without a server: BOX_NAME.local, by mDNS. */
#ifndef NAME_H
#define NAME_H
#include <stdint.h>

/* Takes a received frame of `len` bytes without the FCS. Returns 1 if it was one of mDNS and is done; if it asked for our name, the answer has been sent. */
int name_question(const uint8_t *frame, unsigned len);

#endif
