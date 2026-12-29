# Copyright (c) 2026 Rieger Gergő and the ATSB contributors
"""The balls that were corrected after a measurement or a second reading: written here a second time on purpose, so that a change of a board file has to say why."""
import re
from pathlib import Path

import image_check

BOARDS = Path(__file__).resolve().parent.parent / 'boards'


def balls(board):
    """{port: ball} of a board file."""
    return {name: ball for ball, name in image_check.of_board((BOARDS / f'{board}.lpf.txt').read_text()).items()}


# Inputs 1 to 8 first. SD8: seen on two real ones, public issues 4 and 6 of ATSB; the SD16 has the same file and board. DL8: one line, on the same main board. DL16: the group number for the
# headphones in the original image (dl16.lpf.txt), not measured.
assert [balls('sd_rev_b')[f'adc_d[{i}]'] for i in range(2)] == ['L1', 'K1']
assert balls('dl8')['adc_d'] == 'L1'
assert [balls('dl16')[f'adc_d{i}'] for i in range(2)] == ['L2', 'K1']

port = balls('dl32')
# Outputs 1/2 to 15/16, heard on a real S32 with the same FPGA image: public issue 3 of ATSB.
assert [port[f'st_d[{i}]'] for i in range(8)] == ['T19', 'T20', 'R20', 'R18', 'P20', 'P19', 'N19', 'N20']
# The lines of the inputs are those of the S32, 1 to 8 first.
assert [port[f'adc_d[{i}]'] for i in range(4)] == ['R1', 'P1', 'P2', 'N1']
# Held high by the original: the gateware has them, and the last check of an image asks for that level.
held = {port[f'held_high[{i}]'] for i in range(4)}
levels = re.search(r'^BOARD_LEVELS := (.*)$', (BOARDS / 'dl32.mk.txt').read_text(), re.M)[1].split()
assert held == {'D2', 'E2', 'F2', 'E19'} and set(levels) == {f'{ball}=1' for ball in held}, levels

print('OK boards: input lines of SD8, SD16, DL8 and DL16; outputs, inputs and held lines of the new DL32')
