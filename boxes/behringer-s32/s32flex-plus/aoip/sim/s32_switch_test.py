# Copyright (c) 2026 S32 AoIP port contributors
# License: PolyForm Noncommercial 1.0.0.
"""Frames for sim/tb_switch.v and what must come of them: `prepare <dir> <seed>`, `check <dir>`. By Eq-Libre."""
import json
import random
import struct
import sys
import zlib
from collections import Counter
from pathlib import Path

US = bytes.fromhex('025348782267')
GROUPS = [bytes.fromhex('01005e000181'), b'\xff' * 6, bytes.fromhex('01005e0000fb'), bytes.fromhex('0180c2000000')]
NEIGHBOUR = [bytes.fromhex('0180c2000001'), bytes.fromhex('0180c200000e')]       # pause and LLDP: for whoever is at the other end of the cable, no switch passes them on


def unit(k):
    return bytes([0, 0x1d, 0xc1, 0, k >> 4, k * 37 & 255])


def prepare(d, seed):
    """Units 0 to 5 behind A, 6 to 11 behind B. First everybody says something, then traffic that fills up to 9 tenths of every way; damaged and short frames among it; a unit that moves."""
    r = random.Random(seed)
    side = lambda k: 'a' if k < 6 else 'b'
    play, want, no = {'a': [], 'b': [], 'u': []}, {'a': [], 'b': [], 'u': []}, 0
    t = {'a': 5000, 'b': 5000, 'u': 60000}

    def give(at, to, frm, size, fault=0, where=()):
        nonlocal no
        no += 1
        f = to + frm + b'\x08\0' + struct.pack('>I', no) + r.randbytes(size - 18)
        play[at].append((t[at], f, fault))
        for w in where:
            want[w].append(f.hex())
        t[at] += 2 * 4 * (size + 24)
    for k in range(12):
        give(side(k), GROUPS[1], unit(k), 60, 0, [w for w in 'abu' if w != side(k)])
    for at in 'abu':
        t[at] = 100000
    # What goes to each way: a frame of a port goes to at most two others, so 45 % of the line from each port.
    for n in range(900):
        at = 'abu'[n % 3]
        size = r.choice([60, 60, 61, 62, 63, 124, 267, 267, 267, 1514 if n % 5 == 0 else 300])
        frm = US if at == 'u' else unit(r.randrange(6) + (6 if at == 'b' else 0))
        kind, fault = r.randrange(10), 0
        if kind < 3:
            to, where = r.choice(GROUPS), [w for w in 'abu' if w != at]
        elif kind < 5 and at != 'u':
            to, where = US, ['u']
        elif kind < 8:
            k = r.randrange(12)
            to, where = unit(k), [side(k)] if side(k) != at else []
        elif kind < 9:
            to, where = r.choice(NEIGHBOUR), []
        else:
            to, where = bytes([2, 9, 9, 9, 9, 9]), [w for w in 'ab' if w != at]
        if r.randrange(12) == 0:
            fault, where = r.choice([(1, []), (4, []), (2, where)])
        give(at, to, frm, size, fault, where)
        t[at] += int(2 * 4 * (size + 24) * 1.25)
    end = max(t.values()) + 200000
    for at in 'abu':
        t[at] = end
    # A unit moves from A to B and says so: found there from then on.
    give('b', GROUPS[0], unit(1), 60, 0, 'au')
    t['u'] += 40000
    give('u', unit(1), US, 200, 0, 'b')
    d.mkdir(parents=True, exist_ok=True)
    for at, l in play.items():
        (d / f'{at}.hex').write_text('\n'.join((struct.pack('>IHB', when, len(f), fault) + f).hex(' ') for when, f, fault in l) + '\n00 00 00 00 00 00 00\n')
    (d / 'want.json').write_text(json.dumps(want))


def check(d):
    want = json.loads((d / 'want.json').read_text())
    log = (d / 'vvp.log').read_text()
    assert 'lost 0' in log and log.count('joined 1 ring 0 storm 0') == 1 and 'ring 1' not in log and 'storm 1' not in log, log[-400:]
    for at in 'abu':
        got = []
        for line in (d / f'to_{at}.txt').read_text().split('\n')[:-1]:
            gap, _, f = line.split()
            f = bytes.fromhex(f)
            assert int(gap) >= 48, f'gap {gap}'
            assert struct.pack('<I', zlib.crc32(f[:-4])) == f[-4:], 'check sequence'
            got.append(f[:-4].hex())
        missing, more = Counter(want[at]) - Counter(got), Counter(got) - Counter(want[at])
        assert not missing and not more, (at, len(want[at]), len(got), [m[:40] for m in missing][:5], [m[:40] for m in more][:5])
        for frm in {f[12:24] for f in got}:              # the frames of one sender keep their order
            nos = [int(f[28:36], 16) for f in got if f[12:24] == frm]
            assert nos == sorted(nos), (at, frm)
    print('switch:', ', '.join(f'{len(want[at])} frames to {n}' for at, n in zip('abu', ('A', 'B', 'the unit'))) + '; none lost, damaged ones and those of the neighbour stopped')


if __name__ == '__main__':
    folder = Path(sys.argv[2])
    prepare(folder, int(sys.argv[3])) if sys.argv[1] == 'prepare' else check(folder)
