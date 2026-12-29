#!/usr/bin/env python3
# Copyright (c) 2026 Rieger Gergő and the OpenStagebox contributors
"""Every ball that the test image touches, and nothing else. usage: test_folder.py <folder of ise_folder.py> [top_pad.txt of a finished build]

The list is written out here on purpose, not taken from the constraints: a ball that comes in by a change of the SD16 must be looked at by somebody. With the pad report of ISE it also
says what became of every ball in the finished image."""
import re
import sys
from pathlib import Path

OUT = 'C16 F16 F15 F14 K14 N16 N14 P16 C11 E14 P8 P9 T7 T10 C7 R1'.split()       # Ethernet A and B, reset and clock of the PHYs, PLL, the two converter resets
BOTH = 'E16 T14'.split()                                                         # MDIO; answers to the controller, an output that is on only while it reads
IN = 'T8 D16 C15 D14 D15 L14 L16 M15 M16 R14 P10 R5 T4 R9 T11 R11 T12'.split()   # crystal, Ethernet, controller, PLL, its serial line, INIT_B

out = Path(sys.argv[1])
ucf = (out / 'top.ucf').read_text()
balls = {ball: net for net, ball in re.findall(r'^NET "([^"]+)"\s+LOC = (\w+)', ucf, re.M)}
assert sorted(balls) == sorted(OUT + BOTH + IN), set(balls) ^ set(OUT + BOTH + IN)
assert re.search(r'^NET "init_b" LOC = T12 .*PULLUP;', ucf, re.M) and (balls['C7'], balls['R1']) == ('adc_rst_n', 'dac_rst_n')
top = (out / 'top.v').read_text()
assert top.startswith('`define AES_PINS_OFF\n`define NO_AUDIO\n') and "`define MCU_VERSION 32'h80010002\n" in (out / 'mcu_bus.v').read_text()
print('%d balls: %d outputs, %d that are not always driven, %d inputs' % (len(balls), len(OUT), len(BOTH), len(IN)))
if len(sys.argv) > 2:
    head, seen = None, {}
    for line in Path(sys.argv[2]).read_text().splitlines():
        c = [x.strip() for x in line.split('|')]
        if len(c) > 5 and c[1] == 'Pin Number':
            head = c
        elif head and len(c) == len(head):
            r = dict(zip(head, c))
            if r['Signal Name'] and r['Direction'] in ('INPUT', 'OUTPUT', 'BIDIR', 'TRISTATE'):
                seen[r['Pin Number']] = r['Direction']
    assert seen == {**dict.fromkeys(OUT, 'OUTPUT'), 'E16': 'BIDIR', 'T14': 'TRISTATE', **dict.fromkeys(IN, 'INPUT')}, seen
    print('the finished image has the same: every other ball is left alone')
print('OK')
