/* Copyright (c) 2026 Rieger Gergő and the OpenStagebox contributors */
/* Whether a date has come, right after any time: for every date that can lie there while nobody looks at it, because a port has no cable, an address is fixed, or there is no network at all.
 *
 * The sign of the difference, (int32_t)(ms - date) >= 0, says of a date older than 2^31 ms, 24.86 days, that it is still to come, and for as long again. It is right, and shorter, for a date that is set
 * anew whenever it begins to count and looked at in every turn from then on: that of net_tcp.c, outputs.c, sg_gain.c, txflow.c, lead.c and the slow work of the main files. */
#ifndef IS_TIME_H
#define IS_TIME_H
#include <stdint.h>

/* The longest wait that such a date may stand for, ms: one further ahead than that has passed. So only a date as old as the whole counter, 49.7 days, is waited for once more, this long at most. */
#define LONGEST_WAIT 65536               /* whoever sets such a date holds its wait to this with a _Static_assert: a longer one would count as over in every turn */
/* The old boxes with 32 inputs have some 20 bytes of program left: as a call it is smaller there than in place (the link keeps one of the copies). */
static ONE_COPY int is_time(uint32_t ms, uint32_t date) { return (date - ms - 1) >> 16 != 0; }

#endif
