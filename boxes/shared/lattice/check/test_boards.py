# Copyright (c) 2026 Rieger Gergő and the ATSB contributors
"""The balls of the new DL32 that were corrected after a measurement: written here a second time on purpose, so that a change of the board file has to say why."""
import re
from pathlib import Path

import image_check

BOARDS = Path(__file__).resolve().parent.parent / 'boards'
port = {name: ball for ball, name in image_check.of_board((BOARDS / 'dl32.lpf.txt').read_text()).items()}

# Outputs 1/2 to 15/16, heard on a real S32 with the same FPGA image: public issue 3 of ATSB.
assert [port[f'st_d[{i}]'] for i in range(8)] == ['T19', 'T20', 'R20', 'R18', 'P20', 'P19', 'N19', 'N20']
# The lines of the inputs are those of the S32, 1 to 8 first.
assert [port[f'adc_d[{i}]'] for i in range(4)] == ['R1', 'P1', 'P2', 'N1']
# Held high by the original: the gateware has them, and the last check of an image asks for that level.
held = {port[f'held_high[{i}]'] for i in range(4)}
levels = re.search(r'^BOARD_LEVELS := (.*)$', (BOARDS / 'dl32.mk.txt').read_text(), re.M)[1].split()
assert held == {'D2', 'E2', 'F2', 'E19'} and set(levels) == {f'{ball}=1' for ball in held}, levels

print('OK boards: outputs, inputs and held lines of the new DL32')
