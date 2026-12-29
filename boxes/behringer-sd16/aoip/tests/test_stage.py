#!/usr/bin/env python3
# Copyright (c) 2026 Rieger Gergő and the OpenStagebox contributors
"""The folder for ISE is the one of this box: length of the preamp chain, balls, and the program inside. usage: test_stage.py <folder made by ise/stage.py>

The balls are compared with the pinout that is documented for the board (boxes/behringer-sd8/docs/fpga-pinout.md), and the gate of the build that looks at the digital
outputs is run on a report as ISE writes it, right and wrong."""
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

from box import CHAIN, NAME, OUTPUTS

STAGE = Path(sys.argv[1])
DIGITAL = {'T13': 'aes_a_p', 'R13': 'aes_a_n', 'P12': 'aes_b_p', 'P13': 'aes_b_n'}
PINOUT = Path(__file__).resolve().parents[3] / 'behringer-sd8/docs/fpga-pinout.md'


def gate(top, rows):
    """What check_reports.sh says of a pad report with these (ball, signal) on the four balls."""
    with tempfile.TemporaryDirectory() as d:
        (Path(d) / 'top.v').write_text(top)
        lines = ['|Pin Number|Signal Name|Pin Usage|Direction|IO Standard|Drive (mA)|Slew Rate|']
        lines += [f'|{ball}|{net}|IOB|OUTPUT|LVCMOS33|6|SLOW|' if net else f'|{ball}||IOB|UNUSED||||' for ball, net in rows.items()]
        (Path(d) / 'top_pad.txt').write_text('\n'.join(lines) + '\n')
        return subprocess.run(['sh', str(STAGE / 'check_reports.sh'), 'aes', d], capture_output=True).returncode == 0


top, ucf = (STAGE / 'top.v').read_text(), (STAGE / 'top.ucf').read_text()
assert re.findall(r'parameter CHAIN = (\d+)', top) == [str(CHAIN)], 'length of the preamp chain'
assert (top.splitlines()[0] == '`define AES_PINS_OFF') == (OUTPUTS == 8)
balls = {ball: net for net, ball in re.findall(r'^NET "([^"]+)"\s+LOC = (\w+)', ucf, re.M)}
documented = {ball: net for ball, net in re.findall(r'^\| (\w+) \| `([^`]+)` \|', PINOUT.read_text().split('## Connected but not declared')[0], re.M)}
documented['B6'] = 'adc_d1'                                  # the second converter of an SD16, an input on both
assert len(documented) == 44 + 1 and balls == {**documented, **(DIGITAL if OUTPUTS > 8 else {})}, set(balls.items()) ^ set(documented.items())
assert re.search(r'^NET "ada_soen_n"\s+LOC = L2 ', ucf, re.M), 'the ball that keeps 48 V off'
none = dict.fromkeys(DIGITAL, '')
assert (gate(top, DIGITAL), gate(top, none)) == ((True, False) if OUTPUTS > 8 else (False, True)), 'gate of the digital outputs'
program = b''.join(int(line[1:], 16).to_bytes(4, 'little') for n in range(6) for line in (STAGE / f'fw{n or ""}.hex').read_text().split())
other = {'SD16': b'SD8-', 'SD8': b'SD16-'}[NAME]             # as names on the network begin: three letters alone turn up by chance in 38 KB
assert NAME.encode() + b'-' in program and other not in program, 'the program of another box'
# What ISE sees of the digital outputs, once `ifdef is worked out.
seen = subprocess.run(['iverilog', '-E', '-o', '-', str(STAGE / 'top.v')], capture_output=True, text=True, check=True).stdout
seen = re.sub(r'//.*', '', seen)
assert ('aes3_tx' in seen, len(re.findall(r'\boutput aes_', seen))) == ((True, 4) if OUTPUTS > 8 else (False, 0)), 'digital outputs in top.v'
image = (STAGE / 'image_name.txt').read_text()
assert re.fullmatch(r'behringer-%s-aoip-\d+\.\d+\.\d+\.bit\n' % NAME.lower(), image), image
# No folder is made for a program of a box that nobody knows.
with tempfile.TemporaryDirectory() as d:
    (Path(d) / 'built_with.txt').write_text('sd9 \n')
    refused = subprocess.run([sys.executable, str(Path(__file__).parent.parent / 'ise/stage.py'), d, d + '/out'], capture_output=True, text=True)
    assert refused.returncode and 'a program for sd9?' in refused.stderr and not (Path(d) / 'out').exists(), refused
# A box with a board of its own: its three files, and the module around top. DL8 with stereo converters stands for all: there is no such box with this FPGA.
with tempfile.TemporaryDirectory() as d:
    d = Path(d)
    (d / 'built_with.txt').write_text('dl8 \n')
    for n in range(6):
        (d / f'fw{n or ""}.hex').write_text('0\n')
    run = [sys.executable, str(Path(__file__).parent.parent / 'ise/stage.py'), str(d), str(d / 'out'), str(d)]
    refused = subprocess.run(run, capture_output=True, text=True)
    assert refused.returncode and 'There is no board of it' in refused.stderr and not (d / 'out').exists(), refused
    (d / 'dl8.mk.txt').write_text('# what it says comes from the environment: boxes/shared/xilinx/Makefile\n')
    refused = subprocess.run(run, capture_output=True, text=True)
    assert refused.returncode and 'make stage' in refused.stderr, refused
    said = {**os.environ, 'BOARD': 'dl8', 'BOARD_DEFINES': "MCU_PLL=3'd2", 'BOARD_FWDEFS': '', 'BOARD_FILE': 'dl8.v', 'BOX_V': '-DAES_PINS_OFF -DSTEREO_LINES=4',
            'BOX_RTL_MORE': str(Path(__file__).parents[3] / 'shared/audio/stereo_out.v'), 'BOX_RTL_WITHOUT': 'flow_delay.v'}
    (d / 'dl8.v').write_text('module board(input x, output [3:0] y);\n top unit (.fpgaclk(x), .st_d(y));\nendmodule\n')
    (d / 'dl8.ucf').write_text('NET "x" LOC = T8;\n')
    (d / 'dl8.pads.txt').write_text('# none\n')
    subprocess.run(run, check=True, capture_output=True, env=said)
    out = d / 'out'
    assert (out / 'top.ucf').read_text() == 'NET "x" LOC = T8;\n' and (out / 'image_name.txt').read_text().startswith('midas-dl8-a-aoip-')
    assert '-top board' in (out / 'top.xst').read_text().splitlines()
    assert (out / 'top.v').read_text().startswith("`define AES_PINS_OFF\n`define MCU_PLL 3'd2\n`define STEREO_LINES 4\n")
    assert not (out / 'flow_delay.v').exists() and '"flow_delay.v"' not in (out / 'top.prj').read_text()
    shutil.copy(Path(__file__).parent.parent / 'rtl/audio/flow_delay.v', out)        # only for the look at the whole
    subprocess.run(['iverilog', '-g2005', '-i', '-t', 'null', '-s', 'board', 'flow_delay.v', *re.findall(r'"(.*)"', (out / 'top.prj').read_text())], cwd=out, check=True)
print(f'stage: {NAME}, chain of {CHAIN} bits, {len(balls)} balls, the digital outputs {"driven" if OUTPUTS > 8 else "left alone"}')
