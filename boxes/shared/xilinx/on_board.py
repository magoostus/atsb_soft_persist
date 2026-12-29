#!/usr/bin/env python3
# Copyright (c) 2026 Rieger Gergő and the OpenStagebox contributors
"""Puts the gateware of the SD16 on the board of another box with the same FPGA. put() works on the flat folder for ISE that a firmware has filled for an SD16; ise/stage.py of the AoIP
firmware calls it. As a program it makes such a folder for the SoundGrid firmware:

    on_board.py <box> <folder of the program> <folder>

The settings are boards/<box>.mk.txt, for the gateware and the program. The board is three files beside it, called after BOARD of the settings, the box itself or one with the same board: <board>.v, a module `board` around `top`, or BOARD_FILE of the settings where the new revision of the box has the same one; <board>.ucf, its balls;
<board>.pads.txt, in the place of pads.txt. A line `#firmware` in the constraints or the pads stands for what the firmware has
there: its limits, with the names of the clocks as they are one level deeper in the design, or its pads. Both speak of the lines of `top`; a board may call them something else.

What the box itself asks of the gateware comes from ../lineup/box.mk.txt: BOX_V, its definitions; BOX_RTL_MORE and BOX_RTL_WITHOUT, the sources that it adds to those of the firmware and
the names of those that they replace. The Makefile here hands them on, with the settings of the board."""
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
SHARED = HERE.parent
SOUNDGRID = SHARED.parent / 'behringer-sd16/soundgrid'
sys.dont_write_bytecode = True
sys.path.insert(0, str(SHARED / 'lineup'))
import lineup  # noqa: E402

FIRMWARE = '#firmware\n'


def settings():
    """What the Makefile here says of the box and its board, {name: [...]}. make alone reads those files, so that a program and a gateware never have two opinions."""
    names = 'BOARD', 'BOARD_DEFINES', 'BOARD_FWDEFS', 'BOARD_FILE', 'BOX_V', 'BOX_RTL_MORE', 'BOX_RTL_WITHOUT'
    if not all(n in os.environ for n in names):
        sys.exit('the Makefile of boxes/shared/xilinx makes this folder: make stage BOX=... KIND=...')
    return {n: os.environ[n].split() for n in names}


def lines_of_top(board, defines):
    """{line of `top`: what the board calls it, as ISE names it}, of the lines that reach a ball."""
    text = subprocess.run(['iverilog', '-E', '-o', '-', *['-D' + d for d in defines], str(board)], capture_output=True, text=True, check=True).stdout
    unit = text[re.search(r'\btop\s+(#|\w+\s*\()', text).start():]
    return {inner: re.sub(r'\[(\d+)\]', r'<\1>', outer) for inner, outer in re.findall(r'\.(\w+)\((\w+(?:\[\d+\])?)\)', unit)}


def limits(ucf, names, jtag):
    """The constraints of a firmware without its balls; nets and instances inside `top` with the name that they have on a board. Those of its JTAG clocks (gjtag) only where they exist."""
    kept = [line for line in ucf.splitlines() if line and line[0] != '#' and not re.search(r'\bLOC =', line) and (jtag or 'gjtag' not in line)]
    return '\n'.join(re.sub(r'^(NET|INST) "([^"]+)"', lambda m: f'{m[1]} "{names.get(m[2], "unit/" + m[2])}"', line) for line in kept) + '\n'


def pads(text, names):
    """The pads of a firmware with the names that they have on a board: phy0_txd<1> is a_txd<1> where the board gives a_txd to phy0_txd."""
    def on_ball(m):
        whole, bit = m[1], m[2] or ''
        return names.get(whole, whole) + bit
    return re.sub(r'^(\w+)(<\d+>)?', on_ball, text, flags=re.M)


def put(out, boards):
    """`out`: the folder; `boards`: where the files of the board are."""
    said = settings()
    name = said['BOARD'][0]
    balls = (boards / f'{name}.ucf').read_text()
    board, more = boards / said['BOARD_FILE'][0], said['BOX_RTL_MORE']
    names = lines_of_top(board, said['BOARD_DEFINES'])
    (out / 'top.ucf').write_text(balls.replace(FIRMWARE, limits((out / 'top.ucf').read_text(), names, 'NO_JTAG' not in said['BOARD_DEFINES']) if FIRMWARE in balls else ''))
    (out / 'pads.txt').write_text((boards / f'{name}.pads.txt').read_text().replace(FIRMWARE, pads((out / 'pads.txt').read_text(), names)))
    shutil.copy(board, out / 'board.v')
    xst, prj = (out / 'top.xst').read_text(), (out / 'top.prj').read_text()
    for n in said['BOX_RTL_WITHOUT']:
        if prj.count(f'"{n}"') != 1:
            sys.exit(f'top.prj has changed: where is {n}?')
        prj = prj.replace(f'verilog work "{n}"\n', '')
        (out / n).unlink()
    for path in more:
        shutil.copy(path, out)
    (out / 'top.prj').write_text(prj + ''.join(f'verilog work "{Path(n).name}"\n' for n in [*more, 'board.v']))
    if xst.count('-top top\n') != 1:
        sys.exit('top.xst has changed: the name of the topmost module is not where it was')
    (out / 'top.xst').write_text(xst.replace('-top top\n', '-top board\n'))
    # Before every source: whether a definition of one file holds in the next one is up to the tool. AES_PINS_OFF stays the first line of top.v, where check_reports.sh looks for it.
    defines = ''.join('`define ' + d.replace('=', ' ', 1) + '\n' for d in said['BOARD_DEFINES'] + [d[2:] for d in said['BOX_V'] if d != '-DAES_PINS_OFF'])
    for path in out.glob('*.v'):
        first, text = re.match(r'(`define AES_PINS_OFF\n)?(.*)', path.read_text(), re.S).groups()
        path.write_text((first or '') + defines + text)


def main():
    name, program, out = sys.argv[1], Path(sys.argv[2]), Path(sys.argv[3])
    box, boards = lineup.read(name), HERE / 'boards'
    if not (boards / f'{name}.mk.txt').is_file():
        sys.exit(f'There is no board of a {name} with the Xilinx FPGA in {boards}')
    if f'({name}-soundgrid '.encode() not in (program / 'fw.bin').read_bytes():
        sys.exit(f'{program}: not the SoundGrid program of a {name}')
    out.mkdir(parents=True, exist_ok=True)
    for path in [p for n in re.findall(r'"(.*)"', (SOUNDGRID / 'ise/top.prj').read_text()) for p in (SOUNDGRID / 'rtl').rglob(n)] + \
                [SOUNDGRID / 'ise' / n for n in ('top.prj', 'top.xst', 'build.sh', 'check_reports.sh', 'pads.txt')] + sorted(program.glob('fw*.hex')):
        shutil.copy(path, out)
    shutil.copy(SOUNDGRID / 'constraints/sd16.ucf', out / 'top.ucf')
    if not box['DIGITAL']:
        (out / 'top.v').write_text('`define AES_PINS_OFF\n' + (out / 'top.v').read_text())
    put(out, boards)
    (out / 'image_name.txt').write_text(f'{box["FOLDER"]}-a-soundgrid.bit\n')
    print(f'for ISE: {out}, box {name}. The image that comes out as top.bit has to be called {box["FOLDER"]}-a-soundgrid.bit')


if __name__ == '__main__':
    main()
