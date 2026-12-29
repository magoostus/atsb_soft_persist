#!/usr/bin/env python3
# Copyright (c) 2026 Rieger Gergő and the OpenStagebox contributors
"""Packs the web page of the SD16 for one firmware: the whole HTTP answer, headers included, with the page compressed.

    pack_page.py [--box <name>] [--also <parts>] [--at-48] [--says-no-clock] <firmware> <header> <beside> [<words beside>]

There is one page, for every firmware that shows it: page.txt next to this file, which names its style and its script. What only one
firmware has is not in them. Where such a part belongs they say {{name}}, and <firmware> is the file of the firmware that is being
built, with its parts: each begins behind a line that is {{name}} and nothing else, what stands before the first one describes the
file. A firmware without a part gets nothing in its place, so no page carries what belongs to another firmware. A part that no
{{name}} asks for is a mistake.

The page is written for the SD16. For another box --box puts its name in the place of that one, and --also names a file with
more parts, those of the box. The numbers of its sockets, {{n_...}}, come from its description (boxes/shared/lineup), and what it does not have goes (without()).

--at-48: the page for a board without rates above 48 kHz (page_at_48() of boxes/shared/lineup/lineup.py).
--says-no-clock: the page for a board that has to say when its converters have no clock (page_says_no_clock(), there).

Lines are joined and their indentation goes: the page must not depend on it (no // comments in its script). <!-- --> and /* */
comments are left out. The bytes start in the middle of the first word, as fw/web.h asks. The first words go to the file <beside>,
for the bits beside the program memory (rtl/cpu/prog_rom.v), what is left into the C header. <words beside>: how many there are, if
not PAGE_BESIDE of fw/page_rom.h of the sd16 target.
"""
import argparse
import os
import re
import struct
import sys

from deflate import gzip

sys.dont_write_bytecode = True            # nothing of a build ends up in that folder
sys.path.append(os.path.join(os.path.dirname(os.path.abspath(__file__)), '../../shared/lineup'))
from lineup import page_at_48, page_numbers, page_says_no_clock, page_without_digital, page_without_switch, read  # noqa: E402

PAGE = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'page.txt')
BESIDE = 896                              # PAGE_BESIDE in fw/page_rom.h


def joined(text):
    """`text` as it is sent: without its comments, the indentation and the ends of its lines."""
    text = re.sub(r'<!--.*?-->|/\*.*?\*/', '', text, flags=re.S)
    return ''.join(line.strip() for line in text.splitlines())


def parts(firmware):
    """The parts of the file `firmware`, by name, each as it is sent."""
    found, name = {}, None
    with open(firmware, encoding='utf-8') as f:
        for line in f:
            head = re.fullmatch(r'\{\{(?!n_)(\w+)\}\}\n', line)
            if head:
                name = head[1]
                if name in found:
                    sys.exit('%s: the part %s is there twice' % (firmware, name))
                found[name] = ''
            elif name:
                found[name] += line
    return {name: joined(text) for name, text in found.items()}


def whole(name):
    """The text of the file `name`, with the files that it names as %name%, of the same folder, in their places."""
    with open(name, encoding='utf-8') as f:      # the names of the authors; the page itself is ASCII, pack() sees to it
        return re.sub(r'^%([\w.]+)%\n', lambda m: whole(os.path.join(os.path.dirname(name), m[1])), f.read(), flags=re.M)


def numbers(box):
    """The numbers of the sockets of `box`, by the names that the page has for them."""
    inputs, analogue, digital, _ = page_numbers(box)
    return {'n_in': inputs, 'n_in1': inputs - 1, 'n_aes': inputs + analogue, 'n_aes1': inputs + analogue - 1, 'n_out': analogue + digital, 'n_all': inputs + analogue + digital}


def without(text, box):
    """`text` without what `box` does not have: an OUT switch, digital outputs."""
    if 'NO_SWITCH' in read(box.lower()):
        text = page_without_switch(text)
    return text if has_digital(box) else page_without_digital(text, box)


def has_digital(box):
    """Whether the page of `box` counts digital outputs. That of an SD8 does: its gateware has them, and its own part passes over them."""
    return page_numbers(box)[2] > 0


def page(firmware, source=PAGE, box='SD16', also=None):
    """The page `source` for the firmware whose parts are in the file `firmware`, as it is sent. `also`: file with the parts of `box`."""
    own = parts(firmware)
    more = parts(also) if also else {}
    if own.keys() & more.keys():
        sys.exit('%s: a part of %s is there too' % (also, firmware))
    own |= more
    if not has_digital(box):              # what the firmware says of them; a part without a place is still a mistake
        own = {name: '' if name.startswith('aes_') else text for name, text in own.items()}
    used = set()

    def part(m):
        used.add(m[1])
        return own.get(m[1], '')
    text = re.sub(r'\{\{(?!n_)(\w+)\}\}', part, joined(whole(source)))
    if set(own) - used:
        sys.exit('%s: no {{%s}} in the page' % (firmware, '}}, {{'.join(sorted(set(own) - used))))
    for name, n in numbers(box).items():
        text = text.replace('{{%s}}' % name, str(n))
    return without(text.replace('SD16', read(box.lower())['NAME']), box) if box != 'SD16' else text


def pack(text):
    """The HTTP answer for the page `text`."""
    body = gzip(text.encode('ascii'))
    head = ('HTTP/1.1 200 OK\r\nContent-Type: text/html\r\nContent-Encoding: gzip\r\n'
            'X-Frame-Options: DENY\r\nCache-Control: no-store\r\nConnection: close\r\nContent-Length: %d\r\n\r\n' % len(body))
    return head.encode('ascii') + body


def main():
    a = argparse.ArgumentParser()
    a.add_argument('--box', default='SD16')
    a.add_argument('--also')
    a.add_argument('--at-48', action='store_true', help='the board has no rate above 48 kHz')
    a.add_argument('--says-no-clock', action='store_true', help='the page says when the converters have no clock')
    for name in ('firmware', 'header', 'beside'):
        a.add_argument(name)
    a.add_argument('words', nargs='?', type=int, default=BESIDE)
    a = a.parse_args()
    beside = 4 * a.words
    text = page(a.firmware, box=a.box, also=a.also)
    if a.says_no_clock:
        text = page_says_no_clock(text)
    answer = pack(page_at_48(text) if a.at_48 else text)
    data = bytes(2) + answer
    data += bytes(-len(data) % 4)
    with open(a.beside, 'wb') as f:
        f.write(data[:beside])
    rest = data[beside:] or bytes(4)
    words = ['0x%08x' % w for w in struct.unpack('<%dI' % (len(rest) // 4), rest)]
    with open(a.header, 'w') as f:
        f.write('/* Made from the web page of the SD16 and %s by pack_page.py. Do not edit. */\n#define PAGE_LEN %du\n' % (a.firmware, len(answer)))
        f.write('static const uint32_t page_rest[] = {\n%s };\n' % ',\n'.join(', '.join(words[i:i + 10]) for i in range(0, len(words), 10)))
    print('web page: %d bytes, %d of them beside the program' % (len(answer), min(len(answer), beside - 2)))


if __name__ == '__main__':
    main()
