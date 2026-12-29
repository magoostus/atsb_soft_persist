#!/usr/bin/env python3
# Copyright (c) 2026 Rieger Gergő and the OpenStagebox contributors
"""What a set_config makes of the registers of the wide audio block (fw/sg_config.c, fw/audio_regs.h), and which streams of a box with 32 inputs are taken: 32 inputs are more than the
line carries at 96 kHz, and twice 32 more than it does at 48 kHz. Every choice is compared with the same rule written here, on configurations of LV1 and on random ones.

    test_audioprog_wide.py <audioprog built for a box with 32 inputs>"""
import random
import struct
import sys

from test_audioprog_streams import MASTER, SERV, TOKEN, body, run, rx, tx

EXE = sys.argv[1]
PC, REC = bytes.fromhex('0a00000a0b0d'), bytes.fromhex('0a00000a0b0e')
CODE = {8: 0, 16: 1, 32: 2}


class Block:
    """What the registers say to the gateware."""

    def __init__(self, regs):
        self.reg, self.head, self.map = {}, [bytearray(48) for _ in range(8)], [0] * 128
        for n, v in regs:
            if n == 13:
                self.head[v >> 14 & 7][v >> 8 & 63] = v & 255
            elif n == 12:
                self.map[v >> 4 & 127] = v
            else:
                self.reg[n] = v

    def sent(self):
        """[(destination, stream, samples per packet, inputs or None)] in the order of the slots."""
        out = []
        for t in range(8):
            v = self.reg.get(40 + t, 0)
            if v & 0x40:
                lanes = b''.join(struct.pack('<I', self.reg.get(64 + 8 * t + i, 0)) for i in range(8))[:v & 63]
                fpp, stream = struct.unpack_from('<HH', self.head[t], 44)
                assert self.reg[18] >> 2 * t & 3 == CODE[fpp] and self.head[t][6:14] == bytes.fromhex('0253443800018908') and struct.unpack_from('<I', self.head[t], 28)[0] == TOKEN
                out.append((bytes(self.head[t][:6]), stream, fpp, [None if x & 0x80 else x for x in lanes]))
        return out

    def outputs(self):
        """{output: (received stream, place in it)}"""
        return {(v & 7) | (v >> 11 & 1) << 3: (k >> 5, k & 31) for k, v in enumerate(self.map) if v & 8}


def size(n, fpp):
    return (72 + (4 * n * fpp or 12)) * 32 // fpp


def rule(txs, rate, server):
    """Those of `txs`, (destination, stream, samples, inputs, flags), that must be taken, in the order of the slots."""
    line, streams = 4000 * (2 if rate < 50000 else 1), 8
    good = [t for t in txs if t[2] in CODE and 48 + 4 * len(t[3]) * t[2] <= 1514 and len(t[3]) <= 32]
    room, left = line - sum(size(0, t[2]) for t in good if not t[3]), []
    mine = []
    for t in good:
        if t[3] and t[0] == server and size(len(t[3]), t[2]) <= room:
            room -= size(len(t[3]), t[2])
            mine.append(t)
    free = streams - len(mine) - sum(not t[3] for t in good)
    first, others = [], []
    for t in good:
        if len(first) + len(others) == streams:
            break
        if not t[3] or t in mine:
            first.append(t)
        elif t[0] != server and free > 0 and size(len(t[3]), t[2]) <= room:
            free, room = free - 1, room - size(len(t[3]), t[2])
            others.append(t)
    return first + others[::-1]


def check(name, txs, rate, server=SERV, rxs=(), want=None):
    regs, n, _ = run(EXE, body([tx(d, i, s, ch, f, fl) for i, (d, s, f, ch, fl) in enumerate(txs)], list(rxs)), rate=rate)
    got = Block(regs).sent()
    expect = [(d, s, f, [c if c < 32 else None for c in ch]) for d, s, f, ch, _ in rule(txs, rate, server)]
    assert got == expect and n == len(got), (name, got, expect)
    if want is not None:
        assert [(d, len(ch)) for d, _, _, ch in got] == want, (name, [(d.hex(), len(ch)) for d, _, _, ch in got])
        print('  %-70s %s' % (name, ', '.join('%s %d' % ({SERV: 'LV1', REC: 'recorder', PC: 'computer'}[d], len(ch)) for d, _, _, ch in got)))


def lv1(dst, first, fpp, most, inputs=32, flags=0x40):
    """The inputs in streams of `most` channels, as LV1 cuts them."""
    return [(dst, first + k, fpp, list(range(inputs))[i:i + most], flags) for k, i in enumerate(range(0, inputs, most))]


clock = [(REC, 9, 32, [], 0)]
check('48 kHz, 32 inputs to LV1', lv1(SERV, 1, 32, 11), 48000, want=[(SERV, 11), (SERV, 11), (SERV, 10)])
check('48 kHz, 32 inputs to LV1 and to a recorder', lv1(REC, 5, 32, 11, flags=0x380) + lv1(SERV, 1, 32, 11) + clock, 48000,
      want=[(SERV, 11), (SERV, 11), (SERV, 10), (REC, 0), (REC, 11), (REC, 11)])
check('48 kHz, the same with 8 samples a packet to LV1', lv1(REC, 5, 32, 11, flags=0x380) + lv1(SERV, 1, 8, 11) + clock, 48000, want=[(SERV, 11), (SERV, 11), (SERV, 10), (REC, 0), (REC, 10), (REC, 11)])
check('48 kHz, one stream of 32 inputs with 8 samples', lv1(SERV, 1, 8, 32) + clock, 48000, want=[(SERV, 32), (REC, 0)])
check('96 kHz, 32 inputs to LV1: the third stream does not fit', lv1(SERV, 1, 32, 11) + clock, 96000, want=[(SERV, 11), (SERV, 11), (REC, 0)])
check('96 kHz, 24 inputs to LV1 in streams of 8', lv1(SERV, 1, 32, 8, 24), 96000, want=[(SERV, 8)] * 3)
check('96 kHz, 16 inputs to LV1 and a recorder', lv1(REC, 5, 32, 11, 16, 0x380) + lv1(SERV, 1, 32, 11, 16) + clock, 96000, want=[(SERV, 11), (SERV, 5), (REC, 0), (REC, 11)])
check('96 kHz, one stream of 32 inputs with 8 samples: too much', lv1(SERV, 1, 8, 32) + clock, 96000, want=[(REC, 0)])
rnd = random.Random(4)
for _ in range(1500):
    txs = [(rnd.choice([SERV, REC, PC]), 1 + i, rnd.choice([8, 16, 32, 32, 24]), [rnd.randrange(40) for _ in range(rnd.choice([0, 1, 5, 8, 10, 11, 11, 16, 22, 32, 33]))], 0x380)
           for i in range(rnd.randrange(1, 9))]
    # The server is the one whose streams are not marked as going to a computer
    txs = [t[:4] + ((0x40,) if t[0] == SERV else (0x380,)) for t in txs]
    if any(t[0] == SERV and t[3] for t in txs):
        check('random', txs, rnd.choice([44100, 48000, 88200, 96000]))
print('  1500 configurations at random, as the rule written here')
regs, _, n = run(EXE, body([], [rx(SERV, 7, [(0xF00 + i, 15 - i) for i in range(11)], 32), rx(SERV, 8, [(0xF00 + i, 4 - i if i < 5 else 20 + i) for i in range(9)], 32), rx(MASTER, 3, [(i, 60) for i in range(3)], 8)]))
b = Block(regs)
assert n == 3 and b.outputs() == {**{15 - i: (0, i) for i in range(11)}, **{4 - i: (1, i) for i in range(5)}}, b.outputs()
assert b.reg[18] >> 16 == 2 | 2 << 2 | 0 << 4 and b.reg[4] == 0x870C0B0A and b.reg[5] == 0x880C0B0A and b.reg[2] == 80 and b.reg[0] == 1
print('  16 outputs from two streams, announced outputs above 16 go nowhere')
print('OK wide audio block')
