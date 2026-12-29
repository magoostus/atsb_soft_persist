#!/usr/bin/env python3
# Copyright (c) 2026 Rieger Gergő and the OpenStagebox contributors
# License: PolyForm Noncommercial 1.0.0.
"""check_flash_alone.py on small programs: one that is right, and those that it must refuse.
usage: test_check_flash_alone.py <prefix of the tools> <folder for the files>"""
import subprocess
import sys
from pathlib import Path

cross, folder = sys.argv[1], Path(sys.argv[2])
folder.mkdir(parents=True, exist_ok=True)
CHECK = Path(__file__).resolve().parent.parent / 'check_flash_alone.py'
CHANGE = 'ldr r1, =0x45670123\nldr r2, =0xCDEF89AB\nldr r3, =0x40022010\nbx lr\n.ltorg'
LOCK = 'ldr r3, =0x40022010\nbx lr\n.ltorg'
CLOCKS = 'ldr r3, =0x40022000\nmovs r1, #0x32\nstr r1, [r3]\nldr r1, [r3]\nldr r3, =0x40021000\nstr r1, [r3, #4]\nbx lr\n.ltorg'
RIGHT = {'s32_flash_change': CHANGE, 's32_flash_lock': LOCK, 's32_board_init': CLOCKS}


def run(more=None, table='', keep=0x0801E000, asks='0x5045454B', at=0x08002000):
    """Exit code and text of the check for the right program with these functions, this table and this entry 13."""
    source, elf = folder / 'prog.S', folder / 'prog.elf'
    source.write_text(f'.syntax unified\n.cpu cortex-m3\n.thumb\n.word 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, {asks}, 0, 0\n'
                      + ''.join(f'.global {n}\n.type {n},%function\n.thumb_func\n{n}:\n{body}\n.size {n}, . - {n}\n' for n, body in (RIGHT | (more or {})).items())
                      + f'.section .rodata\n{table}\n')
    subprocess.run([cross + 'gcc', '-mcpu=cortex-m3', '-mthumb', '-nostdlib', '-static', '-Wl,-e,0', f'-Wl,-Ttext={at:#x}', '-o', elf, source], check=True)
    out = subprocess.run([sys.executable, CHECK, cross, elf, hex(keep)], capture_output=True, text=True)
    return out.returncode, out.stdout + out.stderr


code, said = run()
assert code == 0 and 'nowhere else' in said, said
code, said = run(table='.word 0x40021FFC, 0x45670122, 0x40022400')
assert code == 0, said
for wrong, why in (
        ({'more': {'second': CHANGE}}, 'a key of the flash in'),
        ({'more': {'second': 'movw r1, #0x0123\nmovt r1, #0x4567\nbx lr'}}, 'a key of the flash in'),
        ({'more': {'second': LOCK}}, 'the controller of the flash in'),
        ({'more': {'s32_board_init': LOCK}}, 'AssertionError'),
        ({'table': '.word 0x45670123'}, 'a key of the flash at'),                       # as init_gpio() writes registers: from a table
        ({'table': '.byte 1\n.4byte 0xCDEF89AB'}, 'a key of the flash at'),
        ({'table': '.word 0x40022014'}, 'an address of the controller'),
        ({'table': '.word 0x40022000, 0x14, 0x08000000'}, 'an address of the controller'),    # the start of the controller, a register, a value
        ({'more': {'s32_board_init': CLOCKS.replace('str r1, [r3]', 'str r1, [r3, #20]')}}, 'more than the first register'),
        ({'more': {'s32_board_init': CLOCKS.replace('str r1, [r3]', 'adds r3, #16\nstr r1, [r3]')}}, 'more than the first register'),
        ({'more': {'s32_board_init': CLOCKS.replace('str r1, [r3]', 'mov r2, r3\nstr r1, [r2, #16]')}}, 'more than the first register'),
        ({'more': {'s32_board_init': 'movw r3, #0x2000\nmovt r3, #0x4002\nstr r1, [r3, #16]\nbx lr'}}, 'more than the first register'),
        ({'more': {'s32_flash_lock': CHANGE}}, 'a key of the flash in'),
        ({'asks': '0'}, 'entry 13'), ({'asks': '1'}, 'entry 13'), ({'at': 0x0801DFF0}, 'AssertionError'), ({'at': 0x08001000}, 'AssertionError')):
    code, said = run(**wrong)
    assert code != 0 and why in said, (wrong, said)
print('check_flash_alone: a second place with a key or an address of the controller is found, in code and in a table, and so is a second register where the clocks are set; a program without its mark or in a wrong place is refused')
