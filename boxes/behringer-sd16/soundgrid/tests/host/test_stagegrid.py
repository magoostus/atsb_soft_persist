#!/usr/bin/env python3
# Copyright (c) 2026 Rieger Gergő and the OpenStagebox contributors
"""The StageGrid 4000 v2, identity of a box with 32 inputs (fw/sg_stagegrid.h): what LV1 is told, gain and 48 V of each input on their way to the message for the original controller,
and meters. The model is written from the facts in the header, not from the program.

    test_stagegrid.py <sgtest built for a box with 32 inputs>"""
import random
import struct
import sys

from test_sg import run_bench

MAC, C1 = bytes.fromhex('02533daabbcc'), bytes.fromhex('0a0000000001')
INPUTS = 32


def ask(svc, op, body=b''):
    return MAC + C1 + b'\x89\x08' + struct.pack('<HHBBHHBBHQ', 0x0501, 3, 1, 1, svc, 0x64 + svc, op, 2, 0, 1) + body


def prop(number, sub, data=b''):
    return ask(2, 0x16, struct.pack('<IHH', number, len(data), sub) + data)


def frame(head, cmd, data=b'', bad=0):
    odd = bytes([head & 255, cmd]) + data
    odd += bytes([sum(odd) + bad & 255])
    return bytes(x for i, o in enumerate(odd) for x in (2 if i else 3, o))


def play(frames, mode=2):
    """For each: the body of the answer (None: no answer), the preamp bytes after it, levels written."""
    got = run_bench(sys.argv[1], ['H 0 %d %s' % (i, f.hex()) for i, f in enumerate(frames)], ('STAGEGRID', MAC.hex()), {'SGTEST_METERS': '1', 'SGTEST_PREAMPS': '1', 'SGTEST_MODE': str(mode)})
    out = []
    for lines in got:
        f = [bytes.fromhex(x[2:]) for x in lines if x[0] == 'F']
        out.append((f[0][36:] if f else None, [x[2:] for x in lines if x[0] == 'P'][-1:], [tuple(map(int, x[2:].split())) for x in lines if x[0] == 'L']))
    return out


def told():
    version, caps, state, services, presence = [x[0] for x in play([ask(4, 1), ask(1, 0x10), ask(2, 0x12), ask(0, 2), ask(0, 6)])]
    assert version[4:12] == bytes([1, 13, 4, 1, 17, 25, 48, 0]) and struct.unpack_from('<9H', version, 12) == (0, 48, 19, 2, 0xabcd, 2, 19, 2, 1), version.hex()
    assert b'(dl32-soundgrid 2)\0' in version and len(version) % 4 == 0
    assert struct.unpack_from('<6H', caps, 8) == (8, 4, 8, 32, 8, 32) and struct.unpack_from('<H', caps, 34)[0] == 4, caps.hex()
    assert [struct.unpack_from('<IIHHHH', caps, 36 + 16 * i) for i in range(4)] == [(1, r, 0, 64, 0, 64) for r in (44100, 48000, 88200, 96000)]
    assert len(state) == 48 + 4 + 64 and struct.unpack_from('<17I', state, 48) == (8, 1, 1, 2, 0, 3, 0, 4, 0, 5, 0, 6, 0, 7, 0, 8, 0), state.hex()
    assert presence[8:23] == struct.pack('<I', 11) + b'Dspro_sg4k '
    assert struct.unpack_from('<H', play([ask(1, 0x10)], 3)[0][0], 34)[0] == 2, 'safe mode'
    print('  identity, capabilities, state: vendor 19, device 2, 64 x 64, 8 streams out, 4 in')


class Model:
    def __init__(self):
        self.step, self.on, self.level = [1] * INPUTS, [0] * INPUTS, {}

    def gain(self, ch, db):
        db = max(db, -3)
        self.step[ch] = max([0] + [n for n in range(20) if -2.5 + 2.5 * n <= db])
        self.level[ch] = round(8192 * 10 ** ((db + 2.5 - 2.5 * self.step[ch]) / 20))

    def message(self):
        return ' '.join('%02x' % (s | o << 7) for s, o in zip(self.step, self.on))


def commands():
    rnd, m, reqs = random.Random(9), Model(), []

    def send(cmd, pairs, head=None, bad=0, extra=b''):
        """`pairs`: (channel, value). What must come of it is what the head counts, of channels that exist, in a frame that is whole."""
        reqs.append((cmd, pairs, len(pairs) if head is None else head, bad, extra))
    for ch in range(INPUTS):
        send(1, [(ch, ch * 2 - 4)])
        send(2, [(ch, 1)])
    for ch in range(INPUTS):
        send(2, [(ch, 0)])
    send(1, [(ch, 60 - ch) for ch in range(32)]), send(2, [(ch, ch & 1) for ch in range(32)])
    send(1, [(0, 61)]), send(1, [(0, -5)]), send(1, [(32, 10)]), send(1, [(255, 10)]), send(2, [(32, 1)]), send(2, [(3, 2)]), send(2, [(4, 255)])
    send(2, [(5, 1), (6, 1)], head=1), send(2, [(7, 1)], head=9), send(2, [(8, 1)], bad=1), send(2, [(9, 1)], head=0), send(2, [], head=3), send(2, [(10, 1)], extra=b'\x0b')
    send(8, [(1, 1)]), send(9, [(2, 1)]), send(10, [(3, 1)]), send(0x48, [(3, 1)])
    for _ in range(400):
        c = rnd.choice([1, 2, 2])
        send(c, [(rnd.randrange(34), rnd.randrange(-6, 64) if c == 1 else rnd.randrange(3)) for _ in range(rnd.randrange(5))], head=rnd.choice([None, None, None, 1]), bad=rnd.random() < .1)
    data = [b''.join(bytes([c, v & 255]) for c, v in p) + x for _, p, _, _, x in reqs]
    sent = [frame(h, cmd, d, bad) for (cmd, _, h, bad, _), d in zip(reqs, data)]
    last, level = [m.message()], {}
    for (cmd, pairs, head, bad, _), f, (answer, pre, lev) in zip(reqs, sent, play([prop(59, 1, f) for f in sent])):
        assert answer == struct.pack('<IIHH', 0, 59, len(f), 1) + f, ('a frame comes back as it was', cmd, pairs, answer.hex())
        for ch, v in pairs[:head] if not bad else ():
            if ch < INPUTS and cmd == 1 and -4 <= v <= 60:
                m.gain(ch, v)
            if ch < INPUTS and cmd == 2:
                m.on[ch] = int(v == 1)
        last, _ = pre or last, level.update(lev)
        assert last == [m.message()] and {**dict.fromkeys(m.level, 8192), **level} == {**dict.fromkeys(level, 8192), **m.level}, (cmd, pairs, head, bad, last, m.message())
    print('  gain and 48 V: %d frames, each input alone, many at once, wrong ones without an effect' % len(reqs))


def rest():
    peak = lambda c: int(8388608.0 * 10 ** (-6.0 * (c + 1) / 20))
    asked = [(0, 40, 0, 28), (0, 32, 0, 16), (8, 8, 4, 4), (0, 0, 15, 2), (31, 2, 0, 0), (0, 2 ** 32 - 1, 0, 2 ** 32 - 1), (2 ** 32 - 1, 1, 2 ** 31, 1)]
    for a, (answer, _, _) in zip(asked, play([prop(60, 4, struct.pack('<4I', *a)) for a in asked])):
        first, n, out, k = a[0], min(a[1], 40), a[2], min(a[3], 28)
        want = [peak(c) if c < 32 else 0 for c in range(first, first + n)] + [peak(32 + c) if c < 16 else 0 for c in range(out, out + k)]
        got = struct.unpack('<%dI' % (len(answer[28:]) // 4), answer[28:])
        assert answer[12:28] == struct.pack('<4I', *a) and list(got) == want and struct.unpack_from('<IIHH', answer) == (0, 60, 16 + 4 * len(want), 4), (a, answer.hex())
    table = bytes(range(28))
    version, one, back, status = play([prop(59, 1, frame(0, 0x8a, bytes(4))), prop(60, 1), prop(60, 6, table), prop(0x53443136, 0)])
    assert version[0] == struct.pack('<IIHH', 0, 59, 14, 1) + frame(0, 0x8a, bytes([27, 0, 1, 1])), version[0].hex()
    assert one[0] == struct.pack('<IIHHI', 0, 60, 4, 1, 1) and back[0] == struct.pack('<IIHH', 0, 60, 28, 6) + table and len(status[0]) == 12 + 84
    print('  meters, versions, table of clock sources, status record')


if __name__ == '__main__':
    told(), commands(), rest()
    print('OK StageGrid 4000 v2')
