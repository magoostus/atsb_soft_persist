# Copyright (c) 2026 Rieger Gergő and the OpenStagebox contributors
"""Reads a finished image of an LFE5U-25F in the CABGA381 package: its commands, and what it makes of every ball. Needs ecpunpack and ecppack of Project Trellis, and their database.

As a program: ecp5_image.py <image>   lists the balls that the image uses, in the form of ../boards/<board>.original.txt. For the official image of a box, which stays outside of this repository."""
import json
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

DEVICE = 'ECP5/LFE5U-25F'


def database():
    """The database of Trellis beside the tools that are used."""
    tool = shutil.which('ecpunpack')
    if not tool:
        sys.exit('ecpunpack is not here: install the open tools for the ECP5 first')
    for home in (Path(tool).parent.parent, Path(tool).resolve().parent.parent):
        if (home / 'share/trellis/database' / DEVICE).is_dir():
            return home / 'share/trellis/database' / DEVICE
    sys.exit(f'no database of Trellis beside {tool}')


def unpack(image):
    """The settings of an image as text. The image packed again from them must be the same, byte for byte behind its comments: so there is nothing in it but settings."""
    with tempfile.TemporaryDirectory() as d:
        text, again = Path(d) / 'config', Path(d) / 'again.bit'
        subprocess.run(['ecpunpack', str(image), '--textcfg', str(text)], check=True, capture_output=True)
        subprocess.run(['ecppack', '--compress', str(text), str(again)], check=True, capture_output=True)
        return text.read_text(), stream(again.read_bytes()) == stream(Path(image).read_bytes())


def stream(data):
    """An image from its preamble on."""
    return data[data.index(b'\xff\xff\xbd\xb3'):]


def commands(data):
    """[(code, value)] of an image up to its frames. What comes behind them is compared by unpack()."""
    at, found = data.index(b'\xff\xff\xbd\xb3') + 4, []
    sizes = {0x3b: 0, 0xe2: 4, 0x22: 4, 0x46: 0, 0x02: 8}                # reset of the check sum, IDCODE, control register, start address, key of the compression
    while True:
        code = data[at]
        if code == 0xff:                 # nothing
            at += 1
            continue
        if code in (0x82, 0xb8):         # the frames, plain or compressed
            return found + [(code, int.from_bytes(data[at + 2:at + 4], 'big'))]
        if code not in sizes:
            return found + [(code, None)]
        found.append((code, int.from_bytes(data[at + 4:at + 4 + sizes[code]], 'big')))
        at += 4 + sizes[code]


def tiles(text):
    """{(row, column): [setting]} of the text of an image, and the settings of the tiles that rule configuration and flash ports."""
    found, special, at, name = {}, [], None, ''
    for line in text.splitlines():
        if line.startswith('.'):
            m = re.match(r'\.tile \w+_R(\d+)C(\d+):(\S+)', line)
            at, name = ((int(m[1]), int(m[2])), m[3]) if m else (None, '')
        elif at and line.startswith(('enum:', 'word:', 'unknown:')):
            setting = line.split(':', 1)[1].split()
            found.setdefault(at, []).append(setting)
            if name.startswith('EFB') and not setting[0].startswith(('PIO', 'IOLOGIC')):
                special.append(' '.join([name, *setting]))
    return found, special


def tile_of(place):
    """Where the database keeps the settings of a pad."""
    row, column = place['row'], place['col']
    return (row, column + (place['pio'] == 'B')) if row in (0, 50) else (row + 1, column)


def balls(found, places):
    """{ball: (direction, pull)} for every ball that is set at all. `places`: the ball map of the package."""
    used = {}
    for ball, p in places.items():
        pad = 'PIO' + p['pio']
        settings = {s[0].split('.')[1]: s[1] for s in found.get(tile_of(p), ()) if s[0].startswith(pad + '.') and len(s) == 2}
        kind = settings.get('BASE_TYPE', 'NONE').split('_')[0].lower()
        # The database knows a ball that goes both ways by the bits of 8 mA. With another strength it takes it for an input, but an input has no driver and so no strength.
        if kind == 'input' and 'DRIVE' in settings:
            kind = 'bidir'
        if kind != 'none' or 'PULLMODE' in settings:
            used[ball] = (kind, settings.get('PULLMODE', 'DOWN'))
    return used


def drives(found, places):
    """{ball: mA} for every ball whose driver has a strength of its own."""
    return {ball: int(s[1]) for ball, p in places.items() for s in found.get(tile_of(p), ()) if s[0] == f'PIO{p["pio"]}.DRIVE'}


def package():
    """The ball map of the package."""
    return json.loads((database() / 'iodb.json').read_text())['packages']['CABGA381']


if __name__ == '__main__':
    settings = tiles(unpack(sys.argv[1])[0])[0]
    image, strength = balls(settings, package()), drives(settings, package())
    for kind in sorted({k for k, _ in image.values()}):
        print(kind, *sorted(b for b, (k, _) in image.items() if k == kind))
    for ma in sorted(set(strength.values()) - {8}):
        print('drive', ma, *sorted(b for b, m in strength.items() if m == ma))
    print('pull resistors on balls that are used:', *sorted({p for _, p in image.values()}))
