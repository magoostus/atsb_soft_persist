#!/usr/bin/env python3
# Copyright (c) 2026 Rieger Gergő and the OpenStagebox contributors
"""pack_page.py: the parts of a firmware get to their places, nothing of another firmware does, and a part without a place is refused.
usage: test_pack_page.py"""
import sys
import tempfile
from pathlib import Path

sys.dont_write_bytecode = True
import pack_page  # noqa: E402


def packed(firmware, page='<p>\n  common {{a}} line<!-- {{a}} in a comment is none -->\n%more.txt%\n</p>\n', more='/* gone */\nx={{b}};\n{{c}}\n'):
    with tempfile.TemporaryDirectory() as d:
        for name, text in (('page.txt', page), ('more.txt', more), ('fw.txt', firmware)):
            (Path(d) / name).write_text(text)
        return pack_page.page(str(Path(d) / 'fw.txt'), str(Path(d) / 'page.txt'))


def refused(firmware):
    try:
        packed(firmware)
    except SystemExit as e:
        return str(e)


assert packed('') == '<p>common  linex=;</p>', 'a firmware without parts: the common page alone'
assert packed('the description\n{{a}}\nits own\n{{b}}\n/* why */\n 1+\n 2\n') == '<p>common its own linex=1+2;</p>', 'in a line, and of several lines'
assert packed('{{c}}\nlast();\n') == '<p>common  linex=;last();</p>'
assert 'no {{d}} in the page' in refused('{{a}}\n1\n{{d}}\n2\n'), 'a part that nothing asks for'
assert 'twice' in refused('{{a}}\n1\n{{a}}\n2\n')
SOUNDGRID = str(Path(__file__).resolve().parent.parent / 'soundgrid/fw/web/soundgrid.txt')
for box, digital in (('SD16', True), ('SD8', True), ('DL8', False), ('DL16', False), ('DL32', False)):
    also = str(Path(__file__).resolve().parents[2] / 'behringer-sd8/soundgrid/web.txt') if box == 'SD8' else None
    assert ('AES' in pack_page.page(SOUNDGRID, box=box, also=also)) == digital, box + ': digital outputs on the page of a box without them, or none where they are'
text = pack_page.page(SOUNDGRID)
assert 'no converter clock' not in text and "m.pll?m.pll+' Hz':'no converter clock, no sound'" in pack_page.page_says_no_clock(text), 'the row of the PLL'
print('OK pack_page: parts of a firmware, no digital outputs where a box has none')
