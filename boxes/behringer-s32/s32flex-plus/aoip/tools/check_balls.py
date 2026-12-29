#!/usr/bin/env python3
# Copyright (c) 2026 S32 AoIP port contributors
# License: PolyForm Noncommercial 1.0.0.
"""Which balls the finished gateware drives, from the settings that the image is packed from: none that the original image only reads or does not use, so neither kind of S32 has two drivers against each other. The
one official image (3.1) for both kinds is that of the DL32 with this FPGA, byte for byte (docs/original-updates.md), whose list is in boxes/shared/lattice/boards/dl32.original.txt.
Then the eight stereo lines at the balls where they were found, and the four pins at a fixed high level. Needs the
database of Trellis beside ecpunpack. (Read back from the image the tool does not know a driver without a strength of its own, which the pins of the SoundGrid gateware have.)

usage: check_balls.py <top.config> <top.json>"""
import json
import re
import sys
from pathlib import Path

LATTICE = Path(__file__).resolve().parents[4] / 'shared/lattice'
sys.path.insert(0, str(LATTICE / 'check'))
from ecp5_image import balls, package, tiles  # noqa: E402

# Said a second time, on purpose: from the report of the owner of such a unit, public issue 3 of ATSB. Outputs 1 and 2 first.
STEREO = {'DA2_MCLK': 'U18', 'DA2_BCLK': 'U20', 'DA2_LRCK': 'U19', **{f'DA2_SD[{i}]': b for i, b in enumerate('T19 T20 R20 R18 P20 P19 N19 N20'.split())}}
HIGH = {'D2', 'E2', 'F2', 'E19'}


def main():
    settings, design = (Path(x).read_text() for x in sys.argv[1:])
    used = {ball: kind for ball, (kind, _) in balls(tiles(settings)[0], package()).items()}
    top = json.loads(design)['modules']['top']['ports']
    pads = {way: sum(len(p['bits']) for p in top.values() if p['direction'] == way) for way in ('output', 'inout')}
    driven = {ball for ball, kind in used.items() if kind in ('output', 'bidir')}
    assert len(driven) == sum(pads.values()), (len(driven), pads)      # every pad of the gateware has been seen
    original = {ball for line in (LATTICE / 'boards/dl32.original.txt').read_text().splitlines() if line.startswith(('output ', 'bidir ')) for ball in line.split()[1:]}
    assert driven <= original, f'driven, and the original does not: {sorted(driven - original)}'
    placed = dict(re.findall(r'^LOCATE COMP "([^"]+)" SITE "(\w+)"', (Path(__file__).resolve().parent.parent / 'second_kind.lpf.txt').read_text(), re.M))
    assert {n: b for n, b in placed.items() if n.startswith('DA2_')} == STEREO and set(STEREO.values()) | HIGH <= driven
    assert {b for n, b in placed.items() if n.startswith('HELD_HIGH')} == HIGH
    assert top['HELD_HIGH']['bits'] == ['1'] * 4, 'not at a fixed high level'
    print(f'balls: {len(driven)} driven, all of them outputs in the original image too; the eight stereo lines at their place, {" ".join(sorted(HIGH))} high')


if __name__ == '__main__':
    main()
