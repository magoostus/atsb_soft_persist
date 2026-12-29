# Copyright (c) 2026 Norman Alié and the OpenStagebox contributors
# SD16 port: Rieger Gergő
"""For test_audioprog.py and test_audioprog_wide.py: a set_config in the format recorded with LV1, and what audioprog.c makes of it."""
import struct
import subprocess

TOKEN = 0xEE245D03
MASTER = bytes.fromhex('001cd1aa0001')
SERV = bytes.fromhex('0a00000a0b0c')


def tx(dst, idx, stream, chans, fpp=16, flags=0x40):
    e = dst + struct.pack('<HHHHHHH', idx, stream, 0, fpp, flags, 0, len(chans)) + struct.pack('<%dH' % len(chans), *chans)
    return e + bytes(-len(e) % 4)


def rx(src, stream, pairs, fpp=16, flags=0):
    return src + struct.pack('<HHHHH', stream, 0, fpp, flags, len(pairs)) + b''.join(struct.pack('<HH', a, b) for a, b in pairs)


def body(txs, rxs):
    head = struct.pack('<II', 1, TOKEN) + bytes(32) + struct.pack('<HH', len(txs), len(rxs))
    return head + b''.join(txs) + b''.join(rxs)


def run(exe, b, rate=48000, slave=0, mode=2):
    out = subprocess.run([exe, str(rate), str(slave), str(mode)], input=b, capture_output=True, check=True).stdout.decode().split('\n')
    regs = [(int(a), int(v, 16)) for a, v in (l.split() for l in out if l and not l.startswith('R'))]
    r = [l for l in out if l.startswith('R')][0].split()
    return regs, int(r[1]), int(r[2])
