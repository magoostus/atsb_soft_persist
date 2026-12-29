# Copyright (c) 2026 Rieger Gergő and the OpenStagebox contributors
"""The last gate of an image for a Lattice box: what is in the finished file, not what was meant. Without it no image gets its name (../Makefile).

    image_check.py <image> <netlist of yosys> <board>.lpf.txt <board>.original.txt [<ball>=<level> ...]

  - every ball of the board file has its direction, and no other ball does anything; none is driven that the original only reads, or that it does not use;
  - the balls named behind stand at that level, whatever the logic does: D1 of an SD8 or SD16 above all, which lets 48 V on;
  - all seven banks of balls are set to 3.3 V, as in the original;
  - no port of a block RAM with less than 9 bits is in the mode READBEFOREWRITE, which the chip does not have there;
  - THE WAY BACK. The original controller must be able to write the flash of the FPGA whatever this image does. So: no part that reaches the flash, the configuration or JTAG, none
    that starts another image; the flash ports closed as in the original; pull resistors and strength of the drivers as in the original; size and format those of the original."""
import json
import re
import sys
from pathlib import Path

from ecp5_image import balls, commands, drives, package, tiles, unpack

LARGEST = 582690                         # bytes of the shortest original image. Those of the S32 and DL32 have one more, a letter in the name of the design
FORMAT = [(0x3b, 0), (0xe2, 0x41111043), (0x22, 0x40000000), (0x46, 0)]      # IDCODE of the LFE5U-25F; control register as in the original
FRAMES = 7562
# What may be in the gateware. Everything else is refused: USRMCLK (clock of the flash), JTAGG, SEDGA, DTR, EXTREFB, DCUA and what nobody has thought of.
PARTS = {'LUT4', 'TRELLIS_FF', 'PFUMX', 'L6MUX21', 'CCU2C', 'TRELLIS_DPR16X4', 'DP16KD', 'MULT18X18D', 'ALU54B', 'EHXPLLL', 'IDDRX1F', 'ODDRX1F', 'TRELLIS_IO', 'DCCA', '$_TBUF_', '$buf', '$scopeinfo'}
# Every bank of balls is set to 3.3 V in the originals. The tools leave out one without outputs, that of the crystal and of the clock of the PLL; ../Makefile puts it back.
BANKS = {'BANKREF0', 'BANKREF1', 'BANKREF2A', 'BANKREF3', 'BANKREF6', 'BANKREF7A', 'BANKREF8'}
DIRECTIONS = {'input': 'input', 'output': 'output', 'inout': 'bidir'}


def of_board(lpf):
    """{ball: port} of a constraint file."""
    return {ball: port for port, ball in re.findall(r'^LOCATE COMP "([^"]+)" SITE "(\w+)"', lpf, re.M)}


def of_original(text):
    """{ball: direction} of a .original file."""
    return {ball: line.split()[0] for line in text.splitlines() if re.match(r'(input|output|bidir) ', line) for ball in line.split()[1:]}


def of_strength(text):
    """{ball: mA} of a .original file: its lines `drive`. Without one a driver has 8 mA."""
    return {ball: int(line.split()[1]) for line in text.splitlines() if line.startswith('drive ') for ball in line.split()[2:]}


def ports(design):
    """{port, with its index: (direction, level or None)} of the module board, and the parts that it is made of."""
    board = design['modules']['board']
    found = {}
    for name, port in board['ports'].items():
        for i, bit in enumerate(port['bits']):
            found[f'{name}[{i + port.get("offset", 0)}]' if len(port['bits']) > 1 else name] = (port['direction'], int(bit) if bit in ('0', '1') else None)
    parts, open_, seen = set(), ['board'], set()
    # Modules of ours that yosys has left standing have parts of their own, or none: a program memory of zeros is empty. A part of the chip is a module in the netlist as well, some with cells
    # inside that stand for nothing (JTAGG has ten), and yosys marks it as a black box: such a one is always a part, whatever it seems to hold.
    while open_:
        module = open_.pop()
        for kind in {cell['type'] for cell in design['modules'][module]['cells'].values()} - seen:
            seen.add(kind)
            (open_.append if 'blackbox' not in design['modules'].get(kind, {'attributes': {'blackbox': 1}}).get('attributes', {}) else parts.add)(kind)
    return found, parts


def narrow_rams(design):
    """The block RAMs with a port of 1, 2 or 4 bits in the mode READBEFOREWRITE: the guide of the chip (FPGA-TN-02204, A.4) has it for 9, 18 and 36 bits only."""
    return sorted(name for module in design['modules'].values() for name, cell in module['cells'].items() if cell['type'] == 'DP16KD' for p in (cell.get('parameters', {}),)
                  if any(int(p.get(f'DATA_WIDTH_{port}', '0'), 2) in (1, 2, 4) and p.get(f'WRITEMODE_{port}') == 'READBEFOREWRITE' for port in 'AB'))


def banks(text):
    """{bank: voltage} of the text of an image, for the banks that have one."""
    return dict(re.findall(r'^\.tile \S+:(BANKREF\w+)\n(?:(?!\.).*\n)*?enum: BANK\.VCCIO (\S+)', text, re.M))


def check(text, same_again, data, design, lpf, original, levels, places):
    """Everything that is wrong with an image, as a list of sentences."""
    wrong = []
    say = lambda bad, sentence: wrong.append(sentence) if bad else None
    board, theirs, (declared, parts) = of_board(lpf), of_original(original), ports(design)
    found, special = tiles(text)
    used, strength, meant = balls(found, places), drives(found, places), of_strength(original)

    say(set(board.values()) != set(declared), f'ports without a ball, or balls without a port: {sorted(set(board.values()) ^ set(declared))}')
    for ball in sorted(set(board) | set(used)):
        port = board.get(ball)
        kind, pull = used.get(ball, ('unused', 'DOWN'))
        if port is None:
            wrong.append(f'{ball}: {kind}, pull {pull}, and the board file does not name it')
            continue
        want = DIRECTIONS[declared[port][0]] if port in declared else 'nothing'
        # An input that nothing in the gateware reads is left out by the tools: a ball that does nothing.
        say(kind != want and not (kind == 'unused' and want == 'input'), f'{ball} ({port}): {kind}, {want} is meant')
        say(kind != 'unused' and pull != 'NONE', f'{ball} ({port}): pull {pull}, the original has none')
        say(ball not in theirs, f'{ball} ({port}): the original does not use it')
        say(kind in ('output', 'bidir') and theirs.get(ball) == 'input', f'{ball} ({port}): driven, and the original only reads it')
        say(kind in ('output', 'bidir') and strength.get(ball, 8) != meant.get(ball, 8), f'{ball} ({port}): driven with {strength.get(ball, 8)} mA, the original has {meant.get(ball, 8)}')
    for ball, level in levels.items():
        port = board.get(ball)
        say(port is None or declared.get(port) != ('output', level) or used.get(ball, ('',))[0] != 'output', f'{ball} ({port}): not held at {level}')

    say(banks(text) != dict.fromkeys(BANKS, '3V3'), f'not every bank at 3.3 V as in the original: {sorted(BANKS ^ {b for b, v in banks(text).items() if v == "3V3"})}')
    say(narrow_rams(design), f'block RAMs of less than 9 bits in READBEFOREWRITE: {narrow_rams(design)}')
    say(parts - PARTS, f'parts that may not be here: {sorted(parts - PARTS)}')
    say(any(not s.endswith('GSR.GSRMODE ACTIVE_HIGH') for s in special), f'settings of the configuration or of the flash ports: {special}')
    say(not same_again, 'more in the file than its settings')
    say(len(data) > LARGEST, f'{len(data)} bytes, more than the {LARGEST} of the original')
    head = commands(data)
    say([c for c in head if c[0] != 0x02][:-1] != FORMAT or head[-1] not in ((0x82, FRAMES), (0xb8, FRAMES)), f'not the format of the original: {head}')
    return wrong


def main():
    image, netlist, lpf, original = map(Path, sys.argv[1:5])
    levels = {b: int(v) for b, v in (a.split('=') for a in sys.argv[5:])}
    data = image.read_bytes()
    text, same_again = unpack(image)
    wrong = check(text, same_again, data, json.loads(netlist.read_text()), lpf.read_text(), original.read_text(), levels, package())
    if wrong:
        print('REFUSED', *wrong, sep='\n  ')
        return 1
    print(f'image checked: {len(of_board(lpf.read_text()))} balls as the board file says, {" ".join(sys.argv[5:]) or "none"} held, seven banks at 3.3 V; {len(data)} of {LARGEST} bytes, nothing that reaches the flash')
    return 0


if __name__ == '__main__':
    sys.exit(main())
