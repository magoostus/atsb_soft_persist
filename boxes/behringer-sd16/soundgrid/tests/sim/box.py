# Copyright (c) 2026 Norman Alié and the OpenStagebox contributors
# SD16 port: Rieger Gergő
"""The box that the scenarios of test_top.py run for: its numbers, said a second time on purpose, from INPUTS, BOX and BOARD_FWDEFS in the environment."""
import os

# Of the box, sim/tb_top.v has the same: how many inputs, the one whose gain is set (from 0), and the two messages for its controller.
INPUTS = int(os.environ.get('INPUTS', 16))
WIDE = INPUTS == 32                      # a DL32: 16 outputs, another identity (fw/sg_stagegrid.h), no OUT switch
OUTPUTS, IDENT, MODE_NAME = (16, 'STAGEGRID', 'StageGrid') if WIDE else (12, 'IONIC', 'IONIC')
BOX = os.environ.get('BOX') or ('dl32' if WIDE else 'sd%d' % INPUTS)              # its name, as make exports it
GAIN, MAILBOX = {32: (10, [['01010101'] * 8, ['01010101'] * 2 + ['01120101'] + ['01010101'] * 4 + ['81010101']]),
                 16: (10, [['01010101'] * 4, ['01010101', '01010101', '01120101', '81010101']]),
                 8: (2, [['01010101'] * 2 + ['00000000'] * 2, ['01120101', '81010101'] + ['00000000'] * 2])}[INPUTS]
# A program for a board with locks (BOX_PREAMPS_OFF, fw/box.h): only for the scenario `locked`. Its messages ask for no gain and no 48 V, so no input goes silent either.
PREAMPS_OFF = 'BOX_PREAMPS_OFF=1' in os.environ.get('BOARD_FWDEFS', '')
if PREAMPS_OFF:
    MAILBOX = [['00000000'] * 4] * 2
