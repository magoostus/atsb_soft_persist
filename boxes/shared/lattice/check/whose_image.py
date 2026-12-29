# Copyright (c) 2026 Rieger Gergő and the OpenStagebox contributors
"""For which box is this image? All boxes of the lineup have the same FPGA, and the SD8 and SD16 the same USB numbers too, so neither the chip nor the controller stops a wrong one:
only what the image says of itself does. Two things must say the same, and no other box may be named:
  - the mark in the text at the start of the file, where the original images have their design name: ATSB midas-dl8 revision B aoip unit 1. The FPGA passes over that text;
  - the program inside, read out of the block RAMs of the finished image: the name that it gives itself on the network.

    whose_image.py <image>                                   what it says
    whose_image.py <image> <box> <aoip|soundgrid|first-test> <unit>   refused if it is not that one. ../Makefile, before an image gets its name
    whose_image.py <image> <manifest>.json                   refused if the manifest is for another box, revision or kind of firmware"""
import json
import re
import sys
from pathlib import Path

from ecp5_image import unpack

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'lineup'))
import lineup  # noqa: E402

BOXES = [b for b in lineup.BOXES if lineup.read(b).get('REVISION', 'B') == 'B']          # those that exist with this FPGA
MARK = re.compile(r'^\.comment ATSB (\S+) revision (\w) (aoip|soundgrid|first-test) unit (\d+)$', re.M)


def mark(box, kind, unit):
    return f'ATSB {lineup.read(box)["FOLDER"]} revision B {kind} unit {unit}'


def programs(text):
    """The program memories in the text of an image, as bytes: 32 bits of a word and 4 of the web page lie in four block RAMs of 9 bits, which the tools number downwards.
    Where the first four begin is not known, so there are four readings; only one of them makes sense."""
    blocks = {int(n): [int(w, 16) for w in words.split()] for n, words in re.findall(r'^\.bram_init (\d+)\n((?:[0-9a-f ]+\n)+)', text, re.M)}
    order = sorted(blocks, reverse=True)
    for first in range(4):
        out = b''
        for i in range(first, len(order) - 3, 4):
            columns = [blocks[n] for n in order[i:i + 4]]
            out += b''.join((sum(w << 9 * k for k, w in enumerate(row)) & 0xffffffff).to_bytes(4, 'little') for row in zip(*columns))
        yield out


def names(text):
    """{(box, kind)} of every box of the lineup that the program inside names as itself: "DL8-", with the end of its address behind it (AoIP), "dl8-soundgrid", or "DL8-B-TEST" for the test
    image without audio, which is no name of an AoIP program: that one has no letters behind the box."""
    found = set()
    for program in programs(text):
        for box in BOXES:
            for kind, name in (('aoip', lineup.read(box)['NAME'] + '-(?!B-TEST)'), ('soundgrid', lineup.read(box)['SHORT_NAME'] + '-soundgrid'),
                               ('first-test', lineup.read(box)['NAME'] + '-B-TEST')):
                if re.search(rb'(?<![A-Za-z0-9])' + name.encode(), program):
                    found.add((box, kind))
    return found


def check(text, box, kind, unit):
    """Everything that speaks against this image being that of `box`."""
    wrong, marks, inside = [], [' '.join(('ATSB', f, 'revision', r, k, 'unit', u)) for f, r, k, u in MARK.findall(text)], names(text)
    if marks != [mark(box, kind, unit)]:
        wrong.append(f'the mark in the file says {marks}, not {mark(box, kind, unit)}')
    if inside != {(box, kind)}:
        wrong.append(f'the program inside calls itself {sorted(inside)}, not {(box, kind)}')
    return wrong


def check_manifest(text, manifest):
    """The same for a manifest: device, revisions, and the name of box and firmware in its id and its file."""
    found = MARK.findall(text)
    if len(found) != 1:
        return [f'{len(found)} marks in the file']
    folder, revision, kind, unit = found[0]
    box = next((b for b in BOXES if lineup.read(b)['FOLDER'] == folder), None)
    wrong = check(text, box, kind, unit) if box else [f'no box has the folder {folder}']
    for field, want, right in (('device', folder, manifest.get('device') == folder), ('revisions', [revision], manifest.get('revisions') == [revision]),
                               ('id', f'{folder}-b-{kind}-...', re.match(rf'{folder}-(b-)?{kind}-', str(manifest.get('id')))), ('path', f'{folder}-...{kind}...', re.match(rf'{folder}-(\w-)?{kind}\b', str(manifest.get('path'))))):
        if not right:
            wrong.append(f'the manifest says {field} {manifest.get(field)}, the image is for {want}')
    return wrong


def main():
    text = unpack(sys.argv[1])[0]
    if len(sys.argv) == 2:
        print(*[m.group()[9:] for m in MARK.finditer(text)] or ['no mark'], '| the program inside:', *(' '.join(n) for n in sorted(names(text))))
        return 0
    wrong = check_manifest(text, json.loads(Path(sys.argv[2]).read_text('utf-8'))) if len(sys.argv) == 3 else check(text, *sys.argv[2:5])
    if wrong:
        print('REFUSED', *wrong, sep='\n  ')
        return 1
    print('whose image:', *[m.group()[9:] for m in MARK.finditer(text)])
    return 0


if __name__ == '__main__':
    sys.exit(main())
