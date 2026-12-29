# Copyright (c) 2026 Rieger Gergő and the OpenStagebox contributors
"""The boards of the test image for SD8, SD16 (revision B) and DL8: every ball towards converters and preamps has a fixed level, and the right one. The levels are written here a second time on
purpose: as the original image has them from the end of the configuration until the controller speaks, read from that image, not measured on a box (the four data lines of the DL8 come from memories there: low is our choice). Whether a finished file has them is the
business of ../../lattice/check/image_check.py, which gets BOARD_LEVELS."""
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
LATTICE = HERE.parents[1] / 'lattice'
sys.path.insert(0, str(LATTICE / 'check'))
import image_check  # noqa: E402

# Preamps off and latch high; converters in reset; selects and control clock high, control data low; all else low.
WANT = {'sd_rev_b': dict(preamp_off='D1', preamp_latch='E1', converter_rst_n='F1', adc_cs_n='C1', dac_cs_n='C2', control_sck='G1', control_sdo='H1'),
        'dl8': dict(preamp_off='D1', preamp_latch='D2', converter_rst_n='E2', adc_cs_n='C1', dac_cs_n='C2', control_sck='E1', control_sdo='F2', held_low='T1')}
HIGH = {'preamp_off', 'preamp_latch', 'adc_cs_n', 'dac_cs_n', 'control_sck'}


for board, named in WANT.items():
    shared = (LATTICE / f'boards/{board}.lpf.txt').read_text()
    ball = {port: b for b, port in image_check.of_board(shared).items()}
    original = image_check.of_original((LATTICE / f'boards/{board}.original.txt').read_text())
    driven = {p for p, b in ball.items() if not p.startswith('adc_d')}
    levels = dict(re.findall(r'(\w+)=([01])', re.search(r'^BOARD_LEVELS := (.*)$', (HERE / f'{board}.mk.txt').read_text(), re.M)[1]))
    assert named.items() <= ball.items(), (board, named.items() - ball.items())
    assert levels == {ball[p]: '1' if p in HIGH else '0' for p in driven}, (board, levels)
    assert all(original.get(b) == 'output' for b in levels), 'a ball that the original does not drive'
print('OK boards of the test image: every ball towards converters and preamps at the level that the original starts with')
