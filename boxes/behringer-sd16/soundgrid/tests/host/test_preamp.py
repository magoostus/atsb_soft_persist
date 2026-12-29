#!/usr/bin/env python3
# Copyright (c) 2026 Norman Alié and the OpenStagebox contributors
# SD16 port: Rieger Gergő
"""Checks the auxiliary message of type 1 (gain and 48 V to the original MCU) against the way the MCU application 3.1
reads it: type, length 15, check, one byte per channel, channel 1 in the least significant byte.
INPUTS=32: that of a DL32.
Usage: test_preamp.py <preamptest executable> [off]      off: built with BOX_PREAMPS_OFF, no message ever asks for anything"""
import os
import subprocess
import sys

INPUTS = int(os.environ.get('INPUTS', 16))


def check(words, expect):
    w0, w1, data = words[0], words[1], words[2:]
    c = (w1 ^ (w1 >> 16)) & 0xFFFF
    for m in data:
        c = (c - (m ^ (m >> 16))) & 0xFFFF
    b = b''.join(m.to_bytes(4, 'little') for m in data)
    first = chr(w1 >> 24)
    return (w0 & 0xFF == 1 and (w0 >> 8) & 0xFF == 15 and (~c & 0xFFFF) == w0 >> 16
            and first not in 'AG' and chr((w1 >> 16) & 0xFF) not in 'AG'
            and list(b[:INPUTS]) == expect and not any(b[INPUTS:]))


out = subprocess.run([sys.argv[1]], capture_output=True, text=True, check=True).stdout.split('\n')
m0 = [int(x, 16) for x in out[0].split()]
m1 = [int(x, 16) for x in out[1].split()]
res = [('locked board: gain step 0 and 48 V off for all, whatever is asked for', check(m0, [0] * INPUTS) and check(m1, [0] * INPUTS))] if sys.argv[2:] == ['off'] else [
    ('at the start: %d channels at 0 dB (step 1), 48 V off' % INPUTS, check(m0, [1] * INPUTS)),
    ('channels 1, 8, 16 with 48 V, 4 and 10 without, channel %d ignored' % (INPUTS + 1),
     check(m1, [0x93, 1, 1, 7, 1, 1, 1, 0x80, 1, 5, 1, 1, 1, 1, 1, 0x82] + ([0x83] + [1] * 14 + [0x84] if INPUTS == 32 else []))),
]
for name, ok in res:
    print('  %-62s %s' % (name, 'right' if ok else 'WRONG'))
sys.exit(0 if all(ok for _, ok in res) else 1)
