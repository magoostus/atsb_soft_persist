# Copyright (c) 2026 Rieger Gergő and the OpenStagebox contributors
"""The descriptions of the boxes: each says everything, make, Python and the compiler read the same out of it, and what does not exist is refused."""
import json
import subprocess
from pathlib import Path

import lineup

HERE = Path(__file__).resolve().parent
NAMES = ('FOLDER', 'NAME', 'SHORT_NAME', 'INPUTS', 'OUTPUTS', 'ANALOGUE', 'DIGITAL', 'PREAMPS', 'CHAIN', 'STEREO_LINES', 'PORT')
MAKE = 'include %s/box.mk.txt\nall:\n\t@echo "$(call box,FOLDER) $(call box,NAME) $(BOX_INPUTS) $(BOX_CHAIN) $(BOX_STEREO_LINES)"\n' % HERE

for box in lineup.BOXES:
    d = lineup.read(box)
    assert not set(NAMES) - set(d), (box, set(NAMES) - set(d))
    assert d['SHORT_NAME'] == box == d['NAME'].lower() + d.get('REVISION', '').lower() and len(d['NAME']) <= 8, box
    assert d['OUTPUTS'] == d['ANALOGUE'] + d['DIGITAL'] and d['PREAMPS'] in ('chain', 'controller', 'line', 'own'), box
    assert (d['PREAMPS'] == 'chain') == (d['CHAIN'] == 9 * d['INPUTS']) and 2 * d['STEREO_LINES'] in (0, d['ANALOGUE']), box
    lines = d['STEREO_LINES']
    assert sorted(int(c, 16) for c in d.get('STEREO_ORDER', '')) in ([], list(range(2 * lines))), (box, 'each output on one half of one line')
    assert len(d.get('BUS_VERSION', '0' * 8)) == 8 and int(d.get('BUS_VERSION', '0'), 16) >= 0, box
    assert (HERE.parents[1] / d['FOLDER'] / 'box.json').is_file() and json.loads((HERE.parents[1] / d['FOLDER'] / 'box.json').read_text())['model'] == d['NAME'], box
    assert all((HERE.parents[1] / d[page]).is_file() for page in ('PAGE_AOIP', 'PAGE_SOUNDGRID') if page in d), box
    says = subprocess.run(['make', '-s', '-f', '-', f'BOX={box}'], input=MAKE, capture_output=True, text=True, check=True).stdout.split()
    assert says == [str(d[n]) for n in ('FOLDER', 'NAME', 'INPUTS', 'CHAIN', 'STEREO_LINES')], says
    for firmware, names in (('aoip', 'BOX_PER_INPUT BOX_PER_OUTPUT BOX_LIST_DIGITAL'), ('soundgrid', 'BOX_SHORT_NAME')):
        test = f'#include "{HERE}/../../behringer-sd16/{firmware}/fw/box.h"\nconst char name[] = BOX_NAME {names};\n' \
               f'_Static_assert(BOX_INPUTS == {d["INPUTS"]} && BOX_OUTPUTS == {d["OUTPUTS"]} && BOX_RATES == 4 && !BOX_PREAMPS_OFF, "");\n'
        subprocess.run(['cc', '-std=c11', '-Wall', '-Werror', '-fsyntax-only', f'-DBOX={box}', '-x', 'c', '-'], input=test, text=True, check=True)
for wrong in ('', 'sd9', 'sd8 sd16', 'SD8'):
    assert subprocess.run(['make', '-s', '-f', '-', f'BOX={wrong}'], input=MAKE, capture_output=True, text=True).returncode, wrong
print(f'OK descriptions of {len(lineup.BOXES)} boxes: {" ".join(lineup.BOXES)}')
