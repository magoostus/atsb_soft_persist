#!/usr/bin/env python3
# Copyright (c) 2026 Rieger Gergő and the OpenStagebox contributors
"""Reads the description of a box, <box>.h beside this file, for the scripts of a build; box.mk.txt does the same for make, box.h of a firmware for its program.
As a program: lineup.py <box> <name>   says one value."""
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
BOXES = sorted(p.stem for p in HERE.glob('*.h'))          # a description of one revision alone says so: BOX_REVISION


def read(box):
    """{name without BOX_: value} of a box, numbers as int. KeyError: no such box."""
    if box not in BOXES:
        raise KeyError(box)
    found = {}
    for name, text, number in re.findall(r'^#define BOX_(\w+)[ \t]*(?:"([^"]*)"|(\d+)\b)?', (HERE / f'{box}.h').read_text('utf-8'), re.M):
        found[name] = int(number) if number else text
    return found


def page_numbers(name):
    """How the script of the web page counts the sockets of the box `name` of BOXES, as its gateware does: inputs, analogue outputs, digital ones; and who made the port."""
    box = read(name.lower())
    return max(box['INPUTS'], 16), max(box['ANALOGUE'], 8), box.get('PAGE_DIGITAL', box['DIGITAL']), box['PORT']


def page_at_48(text):
    """The web page `text` for a board that has no rate above 48 kHz (BOX_RATES 2, docs/lineup.md): it says so beside the rate and does not promise 96 kHz."""
    rate = "S.rate/1e3+' kHz'"
    if text.count(rate) != 1:
        raise ValueError('the page has changed: where is the sample rate?')
    return text.replace(rate, "S.rate/1e3+' kHz (highest here: 48)'").replace('address, 96 kHz', 'address, 48 kHz')


def page_says_no_clock(text):
    """The web page `text` for a board on which the clock of the converters has been seen by few or by nobody (BOX_SAYS_NO_CLOCK, docs/lineup.md): without that clock the row of the PLL says what it means,
    because the network and a controller at the other end look healthy all the same."""
    row = "'PLL',m.pll+' Hz'"
    if text.count(row) != 1:
        raise ValueError('the page has changed: where is the PLL?')
    return text.replace(row, "'PLL',m.pll?m.pll+' Hz':'no converter clock, no sound'")


def page_without_digital(text, box):
    """The web page `text`, its numbers filled in, for the box called `box`, whose page counts no digital outputs: without what the script and the style say of them."""
    inputs, analogue, _, _ = page_numbers(box)
    last = inputs + analogue - 1
    parts = (f"k=n<{last + 1}?16:7", 'k=16'), (f"(i?'i':n<{last + 1}?'o':'a')", "(i?'i':'o')"), (f"+(N>{last}?', fixed 0 dB':'')", ''), (f'.hidden=i||N>{last}', '.hidden=i'), \
        ('.o,.a{', '.o{'), ('a,.a span,', 'a,'), ('a,.g .a span{', 'a{')
    for old, new in parts:
        if text.count(old) != 1:
            raise ValueError(f'the page has changed: where is {old}?')
        text = text.replace(old, new)
    return text


def page_without_switch(text):
    """The web page `text` for a box without an OUT switch (BOX_NO_SWITCH): without what speaks of it, the row that every firmware has and those of one of them."""
    row = "'Switch',['1-8','9-16','17-24'][m.switch],"
    own = ("'Switch gives',['automatic address, 48 kHz','automatic address, 96 kHz','fixed address, 96 kHz'][m.switch],", '. OUT on 9-16 always gives 192.168.10.100')
    if text.count(row) != 1 or sorted(map(text.count, own)) != [0, 1]:
        raise ValueError('the page has changed: where is the OUT switch?')
    for part in (row, *own):
        text = text.replace(part, '')
    return text


if __name__ == '__main__':
    print(read(sys.argv[1])[sys.argv[2]])
