#!/usr/bin/env python3
# Copyright (c) 2026 Rieger Gergő and the OpenStagebox contributors
"""The audio block with 32 inputs and 16 outputs (sim/tb_audio_wide.v): 8 transmit streams at once, every sample of every channel in its packet, streams of up to 32 channels
back to all 16 outputs, peaks, and nothing after a restart.

    test_audio_wide.py prepare|check <folder> <case>        cases: 48-32, 48-16, 48-8, 96-32, 96-16, 96-8: kHz, samples per packet"""
import struct
import sys
import zlib

US, OTHER = bytes.fromhex('025344380001'), bytes.fromhex('0a00000a0b0c')
SRC = bytes.fromhex('001cd1aabbcc')
TOKEN = 0x12345678
ALL = list(range(32))


def streams(case):
    """[(destination, stream number, samples per packet, channels)] in the order of the slots. -1: a silent channel. The first two come back to us."""
    khz, fpp = map(int, case.split('-'))
    if fpp == 8:                         # one stream of all inputs; at 96 kHz they do not fit on the line
        first = ALL[::-1] if khz == 48 else ALL[:12][::-1]
        return [(US, 7, 8, first), (US, 8, 8, [31, -1, 16]), (OTHER, 1, 16, []), (OTHER, 2, 32, ALL[:11] if khz == 48 else [5]), (OTHER, 3, 8, [])]
    n = 1408 // (4 * fpp)
    a, b, c = ALL[:n], ALL[n:2 * n], ALL[2 * n:]
    if khz == 96 and fpp == 32:
        c = c[:6]
    if khz == 96 and fpp == 16:
        b = b[:2]
    s = [(US, 7, fpp, a), (US, 8, fpp, b), (OTHER, 1, fpp, c or [-1]), (OTHER, 2, fpp, [])]
    return s + ([(OTHER, 3, 32, a[:11]), (OTHER, 4, 32, ALL[11:22]), (OTHER, 5, 32, []), (OTHER, 6, 32, [])] if khz == 48 else [(OTHER, 6, 32, [])])


def line(case):
    """Bytes on the wire in the time of 32 samples, everything counted, and what 100 Mb/s have in that time."""
    return sum((72 + max(12, 4 * fpp * len(ch))) * 32 // fpp for _, _, fpp, ch in streams(case)), 400000 // int(case.split('-')[0])


def outputs(case):
    """{(stream number, place in it): output}: the first 16 channels that come back, last output first."""
    flat = [(num, k) for dst, num, _, ch in streams(case) if dst == US for k, c in enumerate(ch) if c >= 0]
    flat = flat[-16:]                    # the high places of a stream of 32 channels
    return {x: 15 - i for i, x in enumerate(flat)}


def prepare(d, case):
    khz = int(case.split('-')[0])
    assert line(case)[0] < 0.97 * line(case)[1], 'more than the line can carry: fw/sg_config.c would not ask for it'
    regs, code = [(3, TOKEN), (2, 160 if khz == 96 else 80)], {8: 0, 16: 1, 32: 2}
    st, lg = streams(case), 0
    for t, (dst, num, fpp, ch) in enumerate(st):
        lg |= code[fpp] << 2 * t
        h = dst + SRC + bytes.fromhex('8908' '0105030001100100010000000000') + struct.pack('<I', TOKEN) + bytes(12) + struct.pack('<HH', fpp, num)
        regs += [(13, t << 14 | i << 8 | b) for i, b in enumerate(h)]
        lanes = [0x80 if c < 0 else c for c in ch] + [0x80] * (32 - len(ch))
        regs += [(64 + 8 * t + i, int.from_bytes(bytes(lanes[4 * i:4 * i + 4]), 'little')) for i in range(8)]
    for r in (0, 1):
        lg |= code[st[r][2]] << 16 + 2 * r
        regs.append((4 + r, 0x80000000 | st[r][1] << 24 | int.from_bytes(SRC[3:], 'little')))
    regs += [(18, lg)] + [(12, k << 4) for k in range(128)]
    for (num, k), o in outputs(case).items():
        regs.append((12, (o & 8) << 8 | (num - 7) << 9 | k << 4 | 8 | o & 7))
    regs += [(40 + t, 0x40 | len(s[3])) for t, s in enumerate(st)] + [(0, 1)]
    with open(d + '/setup.hex', 'w') as f:
        f.write(''.join('%02x%08x\n' % r for r in regs) + 'ffffffffff\n')


def signed(v):
    return v - (v >> 23 << 24)


def value(inp, date):
    """What input `inp` gives at `date`."""
    return inp << 19 | date & 0x7ffff


def check(d, case):
    khz, _ = map(int, case.split('-'))
    res, st = [], streams(case)
    lines = open(d + '/wide_tx.txt').read().split('\n')
    cut = lines.index('restart')
    frames = [(int(a), bytes.fromhex(b)) for a, b in (x.split() for x in lines[:cut])]
    res.append(('%d packets, check sequences right, none after the restart' % len(frames), len(frames) > 100 and not any(lines[cut + 1:]) and
                all(zlib.crc32(f[:-4]) == struct.unpack('<I', f[-4:])[0] for _, f in frames)))
    whose, wait = {}, 0
    for at, f in frames:
        date, fpp, num = struct.unpack_from('<IHH', f, 40)
        whose.setdefault((f[:6], num), []).append((date, f))
        wait = max(wait, at - (date + fpp - 1) & 0xffffffff)
    res.append(('the streams asked for and no other: %d; each packet leaves %d samples after its last one at most' % (len(whose), wait),
                set(whose) == {s[:2] for s in st} and wait < 32))
    for t, (dst, num, fpp, ch) in enumerate(st):
        got = whose.get((dst, num), [])
        dates = [x for x, _ in got]
        ok = len(got) > 14e-3 * khz * 1000 / fpp * 0.95 and all(b - a == fpp for a, b in zip(dates, dates[1:])) and all(x % fpp == 0 for x in dates)
        bad = None
        for date, f in got[1:]:
            size = 48 + 4 * fpp * len(ch) if ch else 60
            if len(f) != size + 4 or struct.unpack_from('<H', f, 44)[0] != fpp:
                bad = bad or (date, len(f))
                continue
            s = struct.unpack_from('<%df' % (fpp * len(ch)), f, 48)
            for i, v in enumerate(s):
                c, want = ch[i // fpp], 0 if ch[i // fpp] < 0 else signed(value(ch[i // fpp], date + i % fpp))
                if round(v * (1 << 23)) != want:
                    bad = bad or (date, c, i % fpp, v, want)
        res.append(('stream %d: %d channels, %d packets of %d samples, every sample in its place %s' % (t, len(ch), len(got), fpp, bad or ''), ok and not bad))
    rows = [[int(x) for x in r.split()] for r in open(d + '/wide_dac.txt')]
    lat, out = 160 if khz == 96 else 80, outputs(case)
    # From 200 samples after the first packets on, up to the restart: the last ones of `rows` are its silence
    live = rows[288 * khz // 48 + lat + 300:-(5 * khz + 40)]
    for (num, k), o in out.items():
        inp = next(s for s in st if s[:2] == (US, num))[3][k]
        lag = {(r[0] - r[1 + o]) & 0x7ffff for r in live if r[1 + o] >> 19 == inp}
        wrong = [r[0] for r in live if r[1 + o] >> 19 != inp]
        res.append(('output %2d plays input %2d, %s samples behind' % (o + 1, inp + 1, sorted(lag)), not wrong and len(lag) == 1 and lat <= min(lag) < lat + 4 and len(live) > 200))
    *peaks, last = open(d + '/wide_pk.txt').read().split('\n')[:-1]
    want = [abs(signed(value(i, 0))) for i in ALL] + [0] * 16
    for (num, k), o in out.items():
        want[32 + o] = want[next(s for s in st if s[:2] == (US, num))[3][k]]
    off = [i for i, (p, w) in enumerate(zip(peaks, want)) if abs(int(p) - w) > 1 << 14]
    res.append(('peaks of 32 inputs and 16 outputs %s' % [(i, peaks[i], want[i]) for i in off][:4], len(peaks) == 48 and not off))
    res.append(('nothing damaged, no gap: %s' % last, last == '0 0'))
    for name, ok in res:
        print('  %-90s %s' % (name, 'right' if ok else 'WRONG'))
    print('OK' if all(ok for _, ok in res) else 'FAILED')
    return 0 if all(ok for _, ok in res) else 1


if __name__ == '__main__':
    sys.exit(prepare(*sys.argv[2:]) if sys.argv[1] == 'prepare' else check(*sys.argv[2:]))
