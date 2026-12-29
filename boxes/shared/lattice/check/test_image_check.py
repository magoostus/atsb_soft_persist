# Copyright (c) 2026 Rieger Gergő and the OpenStagebox contributors
"""image_check.py: a right image passes, and each way to spoil one is refused. The images are made here, as the text that ecpunpack gives; no tool is needed."""
import copy
from pathlib import Path

import image_check

BOARDS = Path(__file__).resolve().parent.parent / 'boards'
LPF, ORIGINAL = ''.join((BOARDS / f'{n}.lpf.txt').read_text() for n in ('main_board', 'sd_rev_b')), (BOARDS / 'sd_rev_b.original.txt').read_text()
BOARD, THEIRS = image_check.of_board(LPF), image_check.of_original(ORIGINAL)
EXTRA = ['R2', 'T2', 'A5', 'B4', 'A19', 'N3']                    # select of the flash, its neighbour, AES50, nothing
PLACES = {ball: {'row': 3 * i + 2, 'col': 0, 'pio': 'A'} for i, ball in enumerate([*BOARD, *EXTRA])}
LEVELS = {'D1': 1, 'E1': 0}
HEAD = bytes.fromhex('ff0000ffffffbdb3ffffff3b000000e20000004111104322000000400000004600000002000000' '1122334455667788' 'b8911d8a')
BANK = '.tile MIB_R90C9:%s\n'
INOUT = ('mdio', 'spi_miso')
OF_J1 = f'.tile MIB_R{PLACES["J1"]["row"] + 1}C0:PICL2\n'


def design():
    ports = {}
    for ball, port in BOARD.items():
        name, _, index = port.rstrip(']').partition('[')
        bits = ports.setdefault(name, {'direction': 'inout' if name in INOUT else THEIRS[ball], 'bits': []})['bits']
        bits.append({'D1': '1', 'E1': '0'}.get(ball, len(ports) * 100 + len(bits)))
    return {'modules': {'board': {'ports': ports, 'cells': {'a': {'type': 'LUT4'}, 'r': {'type': 'rom'}}}, 'rom': {'cells': {'m': {'type': 'DP16KD'}}}, 'LUT4': {'cells': {}, 'attributes': {'blackbox': '1'}}}}


def config(**change):
    """The text of an image; change: ball=(direction, pull), or None for a ball that does nothing."""
    text = '.device LFE5U-25F\n\n.tile MIB_R50C4:EFB0_PICB0\nenum: GSR.GSRMODE ACTIVE_HIGH\n' + ''.join(f'\n{BANK % b}enum: BANK.VCCIO 3V3\n' for b in sorted(image_check.BANKS))
    kinds = {b: ('bidir' if p in INOUT else THEIRS[b], 'NONE') for b, p in BOARD.items()} | change
    for ball, what in kinds.items():
        if what:
            text += f'\n.tile MIB_R{PLACES[ball]["row"] + 1}C0:PICL2\nenum: PIOA.BASE_TYPE {what[0].upper()}_LVCMOS33\n' + (f'enum: PIOA.PULLMODE {what[1]}\n' if what[1] != 'DOWN' else '')
    return text


def refused(why, text=None, same=True, data=HEAD, made=None, lpf=LPF, levels=LEVELS, original=ORIGINAL):
    wrong = image_check.check(text or config(), same, data, made or design(), lpf, original, levels, PLACES)
    assert (len(wrong) == 1 and why in wrong[0]) if why else not wrong, (why, wrong)


def with_part(module, kind):
    d = copy.deepcopy(design())
    d['modules'][module]['cells']['x'] = {'type': kind}
    return d


def with_level(name, bit):
    d = design()
    d['modules']['board']['ports'][name]['bits'] = [bit]
    return d


refused('')
refused('', config(B10=None))                                                                        # an input that nobody reads
for made in (with_level('preamp_off', '0'), with_level('preamp_off', 77)):
    refused('D1 (preamp_off): not held at 1', made=made)
wrong = image_check.check(config(D1=None), True, HEAD, design(), LPF, ORIGINAL, LEVELS, PLACES)
assert any('D1 (preamp_off): unused' in w for w in wrong) and any('not held' in w for w in wrong), wrong
refused('E1 (preamp_latch): not held at 1', levels={'D1': 1, 'E1': 1})
refused('R2 (None): not held', levels=LEVELS | {'R2': 1})
refused('R2: output, pull NONE, and the board file does not name it', config(R2=('output', 'NONE')))
refused('T2: input, pull UP', config(T2=('input', 'UP')))
refused('A5: output', config(A5=('output', 'DOWN')))                                                # the original drives it; our board file does not say so
refused('J1 (dac_d): input, output is meant', config(J1=('input', 'NONE')))
refused('K1 (adc_d[1]): pull DOWN', config(K1=('input', 'DOWN')))
refused('J1 (dac_d): driven with 4 mA, the original has 8', config().replace(OF_J1, OF_J1 + 'enum: PIOA.DRIVE 4\n'))
refused('J1 (dac_d): driven with 8 mA, the original has 4', original=ORIGINAL + 'drive 4 J1\n')
refused('', config().replace(OF_J1, OF_J1 + 'enum: PIOA.DRIVE 4\n'), original=ORIGINAL + 'drive 4 J1\n')
refused('J1 (dac_d): bidir, output is meant', config(J1=('input', 'NONE')).replace(OF_J1, OF_J1 + 'enum: PIOA.DRIVE 8\n'))      # so the database calls a ball that goes both ways
made = design()
made['modules']['board']['ports']['adc_d']['direction'] = 'output'
wrong = image_check.check(config(K1=('output', 'NONE'), L1=('output', 'NONE')), True, HEAD, made, LPF, ORIGINAL, LEVELS, PLACES)
assert len(wrong) == 2 and all('driven, and the original only reads it' in w for w in wrong), wrong
for kind in ('USRMCLK', 'JTAGG', 'SEDGA', 'SOMETHING_NEW'):
    refused(kind, made=with_part('board', kind))
    refused(kind, made=with_part('rom', kind))
# A part of the chip as yosys writes it down: a module too, with cells that stand for nothing. A module of ours without cells is a memory of zeros.
for kind in ('JTAGG', 'DTR', 'EXTREFB', 'USRMCLK'):
    made = with_part('rom', kind)
    made['modules'][kind] = {'cells': {'b': {'type': '$buf'}} if kind != 'USRMCLK' else {}, 'attributes': {'blackbox': '00000000000000000000000000000001'}}
    refused(f"parts that may not be here: ['{kind}']", made=made)
made = with_part('board', 'empty_rom')
made['modules']['empty_rom'] = {'cells': {}, 'attributes': {'src': 'prog_rom.v'}}
refused('', made=made)
made['modules']['empty_rom']['cells']['x'] = {'type': 'JTAGG'}
refused('JTAGG', made=made)
# The memory of `design` has no settings; one with a narrow port has the mode that the chip has for it.
for width, mode, why in ((4, 'READBEFOREWRITE', 'less than 9 bits'), (4, 'NORMAL', ''), (9, 'READBEFOREWRITE', '')):
    for port in 'AB':
        made = design()
        made['modules']['rom']['cells']['m']['parameters'] = {f'DATA_WIDTH_{port}': f'{width:032b}', f'WRITEMODE_{port}': mode}
        refused(why, made=made)
for b in sorted(image_check.BANKS):
    refused(f"3.3 V as in the original: ['{b}']", config().replace(BANK % b + 'enum: BANK.VCCIO 3V3\n', ''))
    refused(f"3.3 V as in the original: ['{b}']", config().replace(BANK % b + 'enum: BANK.VCCIO 3V3\n', BANK % b))
    refused(f"3.3 V as in the original: ['{b}']", config().replace(BANK % b + 'enum: BANK.VCCIO 3V3', BANK % b + 'enum: BANK.VCCIO 2V5'))
for line in ('enum: SYSCONFIG.MASTER_SPI_PORT ENABLE', 'word: BOOTADDR 00000001', 'unknown: F46B1', 'enum: SYSCONFIG.BACKGROUND_RECONFIG ON'):
    refused('settings of the configuration', config().replace('enum: GSR', line + '\nenum: GSR'))
refused('more in the file', same=False)
refused('more than the', data=HEAD + bytes(image_check.LARGEST))
for old, new in (('e200000041111043', 'e200000041112043'), ('2200000040000000', '2200000050000000'), ('46000000', '7e000000'), ('46000000', '79000000'), ('b8911d8a', 'b8911d8b')):
    refused('not the format', data=bytes.fromhex(HEAD.hex().replace(old, new)))
print('OK check of the images: a right one passes, everything else is refused')
