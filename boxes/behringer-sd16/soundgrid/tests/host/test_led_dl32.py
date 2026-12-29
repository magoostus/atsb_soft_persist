#!/usr/bin/env python3
# Copyright (c) 2026 Rieger Gergő and the OpenStagebox contributors
"""The state for the controller of a DL32 (fw/led.c, BOX_FAULT_MUTES), for every state of the ports and every moment: bit 0 would silence the outputs and is never set; bit 2 would keep gain and
48 V from being read and is set without a link only, and in an error, where there are none; no code that is not known. And no OUT switch: whatever stands in its bits is position 1-8.
usage: test_led_dl32.py <fwtest built for a DL32>"""
import itertools
import subprocess
import sys

KNOWN = {0b0000: ('green', 'green'), 0b1010: ('green', 'off'), 0b1000: ('red', 'green'), 0b1100: ('red', 'red')}     # lamps A and B
states = list(itertools.product((0, 1), (0, 1), (0, 1), (0, 1), (0, 1), (0, 1), (0, 1), (0, 1), (0, 1)))
times = range(0, 4000, 125)
lines = ['L %s %d' % (' '.join(map(str, s)), t) for s in states for t in times] + ['F %d %d' % (m, t) for m in (2, 3) for t in range(0, 4000, 50)]
switch = ['R', 'S 1 0 0', 'S 2 8000 100', 'S 3 c000 200', 'S 4 4000 1099', 'S 5 8000 1100']
out = subprocess.run([sys.argv[1]], input='\n'.join(lines + switch) + '\n', capture_output=True, text=True, check=True).stdout.split('\n')
steady = {}
for (s, t), line in zip(((s, t) for s in states for t in times), out):
    error, _, used, link, _, _, _, _, other = s
    code = int(line.split()[1])
    assert code in KNOWN and bool(code & 4) == bool(error or not link), (s, t, code)
    steady.setdefault(s, []).append(code)
for (used, link, other), lamps in {(0, 1, 1): ('green', 'green'), (0, 1, 0): ('green', 'off'), (1, 1, 1): ('green', 'green'), (1, 1, 0): ('red', 'green'), (0, 0, 0): ('red', 'red')}.items():
    assert {KNOWN[c] for c in steady[0, 0, used, link, 1, 1, 0, 0, other]} == {lamps}, 'in the network'
    if link:                                 # every message can be seen
        assert all(len(set(steady[s])) == 2 for s in ((0, 1, used, 1, 1, 1, 0, 0, other), (0, 0, used, 1, 0, 0, 0, 0, other), (0, 0, used, 1, 1, 1, 1, 0, other), (0, 0, used, 1, 1, 1, 0, 1, other)))
flash = [int(x.split()[1]) for x in out[len(states) * len(times):][:160]]
assert set(flash) == {0b0000, 0b1010} and [sum(a != b and b == 0 for a, b in zip([10] + f, f)) for f in (flash[:80], flash[80:])] == [2, 3], flash
assert [x.split()[-1] for x in out[-7:-1]] == ['ok', '0', '0', '0', '4', '4'], out[-7:]
print('OK state for the controller of a DL32: %d moments' % (len(states) * len(times)))
