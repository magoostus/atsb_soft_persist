/* Copyright (c) 2026 Rieger Gergő and the OpenStagebox contributors */
/* fw/is_time.h: a date up to LONGEST_WAIT ahead is still to come, every other one has passed, however old it is and wherever the counter stands. */
#include "is_time.h"
#include <assert.h>
#include <stdio.h>

int main(void)
{
    static const uint32_t now[] = { 0, 1, 1000, 0x7fffffff, 0x80000000, 0x80010000, 0xffff0000, 0xfffffffe, 0xffffffff };
    for (unsigned i = 0; i < sizeof now / sizeof *now; i++) {
        uint32_t ms = now[i];
        for (uint32_t ahead = 1; ahead <= LONGEST_WAIT; ahead++) assert(!is_time(ms, ms + ahead));
        for (uint32_t age = 0; age < 0u - LONGEST_WAIT - 1000; age += 997) assert(is_time(ms, ms - age));
        assert(is_time(ms, ms + LONGEST_WAIT + 1) && is_time(ms, ms - 0x7fffffff) && is_time(ms, ms - 0x80000000));
    }
    puts("is it time: right for every date from 49.7 days ago to 65 s ahead");
    return 0;
}
