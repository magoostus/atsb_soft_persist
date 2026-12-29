#!/usr/bin/env python3
# Copyright (c) 2026 Rieger Gergő and the OpenStagebox contributors
# License: PolyForm Noncommercial 1.0.0.
"""One function of the finished program changes the flash, s32_flash_change(). Looked for in the machine code and in every byte of its tables, whatever the sources say:

  - the keys, without which the controller stays locked, are nowhere else, in no other function and in no table;
  - nor is an address of the controller, not even the first one, from which code and tables reach the others. But in s32_flash_lock(), which locks it, and in the one that sets how fast the flash
    is read, which may use that first address for that one register alone;
  - the program lies behind the update mode and before the settings, and entry 13 of its vector table asks ATSB Flasher for the number of the write (S32_KEEP_WORD in s32_flash.h).

What it cannot see: a key or an address that is put together from other numbers while the program runs. Nobody does that by mistake, and without a key nothing in the flash can be changed.

usage: check_flash_alone.py <prefix of the tools> <program.elf> <address of the settings, 0: none>"""
import re
import struct
import subprocess
import sys
import tempfile
from pathlib import Path

CONTROLLER = range(0x40022000, 0x40022400)
CLOCKS = {'s32_board_init', 'init_clocks'}       # they set how fast the flash is read, the register at the start of the controller
CHANGE, LOCK = 's32_flash_change', 's32_flash_lock'
KEYS = 0x45670123, 0xCDEF89AB
UPDATE_END = 0x08002000
NUMBER, KEEP_WORD = 0x34, 0x5045454B


def tool(cross, name, *arguments):
    """What a program of the tools says."""
    return subprocess.run([cross + name, *map(str, arguments)], capture_output=True, text=True, check=True).stdout


def constants(cross, elf):
    """{function: constants of 32 bits in it}, from its tables, from movw with movt, and from what is added to one of these."""
    found, name, half = {}, None, {}
    for line in tool(cross, 'objdump', '-d', '--no-show-raw-insn', elf).splitlines():
        if m := re.match(r'[0-9a-f]+ <(.+)>:', line):
            name, half = m[1], {}
            found[name] = set()
        elif m := re.search(r'\.word\s+0x([0-9a-f]+)', line):
            found[name].add(int(m[1], 16))
        elif m := re.search(r'\tmovw\t(\w+), #(\d+)', line):
            half[m[1]] = int(m[2])
        elif m := re.search(r'\tmovt\t(\w+), #(\d+)', line):
            found[name].add(int(m[2]) << 16 | half.get(m[1], 0))
        elif m := re.search(r'\tmov(?:s|\.w)?\t(\w+), #(\d+)', line):
            found[name].add(int(m[2]))
            half[m[1]] = int(m[2]) & 0xffff
    return found


def places(cross, elf):
    """{function: its addresses} of those that may touch the controller, as far as they are in the program."""
    return {m[3]: range(int(m[1], 16), int(m[1], 16) + int(m[2], 16)) for m in re.finditer(r'^(\w{8}) (\w{8}) \w (\S+)$', tool(cross, 'nm', '-S', elf), re.M) if m[3] in {CHANGE, LOCK} | CLOCKS}


def beside_the_clocks(cross, elf):
    """What the functions of CLOCKS do with the address of the controller besides reading and writing its first register. Read line by line, without a look at jumps: a register has the address from
    the line that loads it to the one that puts something else there."""
    lines = tool(cross, 'objdump', '-d', '--no-show-raw-insn', elf).splitlines()
    words = {int(m[1], 16): int(m[2], 16) for x in lines if (m := re.match(r'\s*([0-9a-f]+):\t\.word\s+0x([0-9a-f]+)', x))}
    name, has, wrong = None, set(), []
    for line in lines:
        if m := re.match(r'[0-9a-f]+ <(.+)>:', line):
            name, has = m[1], set()
        if name not in CLOCKS or not (m := re.match(r'\s*[0-9a-f]+:\t([a-z][\w.]*)\t([^@]*)', line)):
            continue
        what, (to, *rest) = m[1], [x.strip() for x in m[2].split(',', 1)]
        used = {r for r in has if re.search(rf'\b{r}\b', m[2])}
        table = re.search(r'@ \(?([0-9a-f]+) <', line)
        if re.match('ldr|mov(s|w|\\.w)?$', what) and not any(re.search(rf'\b{r}\b', x) for r in used for x in rest):
            has.discard(to)
            if what.startswith('ldr') and table and words.get(int(table[1], 16)) == CONTROLLER[0]:
                has.add(to)
        elif used and not (re.match(r'(ldr|str)(\.w)?$', what) and to not in used and re.fullmatch(r'\[\w+(, #0)?\]', rest[0])):
            wrong.append(f'{name}: {line.strip()}')
        elif what == 'movt' and rest[0] == f'#{CONTROLLER[0] >> 16}':
            wrong.append(f'{name}: {line.strip()}')
    return wrong


def loaded(cross, elf):
    """First address, and all bytes from there on that go into the flash: code, constants, start values of the variables."""
    headers = tool(cross, 'objdump', '-h', elf)
    first = min(int(m[1], 16) for m in re.finditer(r'^\s*\d+ \S+\s+\w{8}\s+\w{8}\s+(\w{8})\s+\w{8}\s+\S+\n.*\bLOAD\b', headers, re.M))
    with tempfile.TemporaryDirectory() as folder:
        out = Path(folder) / 'image'
        tool(cross, 'objcopy', '-O', 'binary', elf, out)
        return first, out.read_bytes()


def main():
    cross, elf, keep = sys.argv[1], sys.argv[2], int(sys.argv[3], 0)
    found, where = constants(cross, elf), places(cross, elf)
    keys = {f for f, c in found.items() if c & set(KEYS)}
    assert keys == ({CHANGE} if keep else keys & {CHANGE}), f'a key of the flash in {keys}'
    controller = {f: c for f, c in found.items() if any(x in CONTROLLER for x in c)}
    assert controller.keys() - {CHANGE, LOCK} <= CLOCKS and (keep == 0 or CHANGE in controller), f'the controller of the flash in {controller.keys()}'
    assert all(x == CONTROLLER[0] for f, c in controller.items() if f in CLOCKS for x in c if x in CONTROLLER), controller
    assert not (wrong := beside_the_clocks(cross, elf)), f'more than the first register of the controller of the flash: {wrong}'
    first, image = loaded(cross, elf)
    seen = []
    for i in range(len(image) - 3):              # at every byte: a table can be packed
        word, at = struct.unpack_from('<I', image, i)[0], first + i
        if word in KEYS:
            assert at in where.get(CHANGE, ()), f'a key of the flash at {at:#x}'
            seen.append(word)
        elif word in CONTROLLER:
            assert any(at in w for f, w in where.items() if word == CONTROLLER[0] or f not in CLOCKS), f'an address of the controller of the flash at {at:#x}'
    assert len(seen) == len(set(seen)), 'a key of the flash twice'
    end = first + len(image)
    assert first >= UPDATE_END and (not keep or end <= keep), (hex(first), hex(end))
    asks = struct.unpack_from('<I', image, NUMBER)[0]
    assert asks == (KEEP_WORD if keep else 0), f'entry 13 of the vector table is {asks:#x}: a write would not clear the settings'
    print('flash: %s in the finished program, which ends at %#x' % (f'the keys in {CHANGE}() and nowhere else' if keep else 'no settings', end))


if __name__ == '__main__':
    main()
