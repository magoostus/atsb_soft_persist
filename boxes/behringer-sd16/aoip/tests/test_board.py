#!/usr/bin/env python3
# Copyright (c) 2026 Rieger Gergő and the OpenStagebox contributors
"""A board that has no rate above 48 kHz yet: a controller sees two rates, an order for another one changes nothing, and the web page of both firmwares says it.
usage: test_board.py <control_server built with BOX_RATES=2> then twice: <folder of pack_page.py> <parts of the firmware>"""
import struct
import subprocess
import sys
import tempfile
from pathlib import Path

from test_control import Unit
from test_settings import rate_record, records, tell

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / 'shared/lineup'))
import lineup  # noqa: E402

unit = Unit(sys.argv[1])
unit.ms = 10
unit.datagram(5353, b"")
assert rate_record(unit) == (48000, 2, [44100, 48000])
for order, now in ((96000, 48000), (88200, 48000), (44100, 44100), (96000, 44100), (48000, 48000)):
    assert records(tell(unit, 0x81, struct.pack(">II", 1, order)), 0x80) and rate_record(unit)[0] == now, order
unit.process.stdin.close()
assert unit.process.wait() == 0

for folder, firmware in zip(sys.argv[2::2], sys.argv[3::2]):
    page = subprocess.run([sys.executable, '-B', '-c', 'import sys; sys.path.insert(0, sys.argv[1]); import pack_page; print(pack_page.page(sys.argv[2]))', folder, firmware],
                          capture_output=True, text=True, check=True).stdout
    told = lineup.page_at_48(page)
    assert 'highest here: 48' in told and 'highest here' not in page and 'address, 96 kHz' not in told
    with tempfile.TemporaryDirectory() as d:             # and the program asks for that page
        pack = [sys.executable, '-B', f'{folder}/pack_page.py', '--at-48', firmware, f'{d}/h', f'{d}/b']
        assert subprocess.run(pack, capture_output=True).returncode == 0
try:
    lineup.page_at_48('a page without a rate')
except ValueError:
    print('board with locks: 44.1 and 48 kHz offered and taken, no other; both pages say so')
else:
    raise AssertionError('a page that does not say it passes')
