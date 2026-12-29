#!/usr/bin/env python3
# Copyright (c) 2026 S32 AoIP port contributors
"""Prepares and checks the simulation of the whole gateware at its pins (tb_s32.v). usage: s32_top_test.py prepare|check <folder> <PORT_B>, or chain-prepare|chain-check <folder>: one network on both
sockets"""
import sys
import zlib
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT.parents[2] / 'behringer-sd16/aoip/sim'))
from frames import BROADCAST, MAC, MAC_B, OTHER, arp, fcs_ok, play, sent_by, udp  # noqa: E402


def prepare(d):
    d = Path(d)
    d.mkdir(parents=True, exist_ok=True)
    # UDP frame at 10 ms (1,000,000 cycles of 10 ns), 60 bytes + 4 FCS = 64.
    frame = udp(4440, bytes(range(60 - 42)))  # 8-byte UDP header + 18-byte payload = 60 bytes
    assert len(frame) == 60
    play(str(d / 'frames.hex'), [(1_000_000, frame, 0)])
    # The same to port B a little later, and one that comes from ourselves through the other port.
    other = udp(4440, bytes(range(60 - 42)), to=MAC_B)
    play(str(d / 'frames_b.hex'), [(1_004_000, other, 0), (1_005_000, sent_by(MAC, other), 0)])
    # eth_rxq stores frame bytes without the FCS, in little-endian words.
    words = []
    for i in range(0, len(frame), 4):
        w = frame[i] | frame[i + 1] << 8 | frame[i + 2] << 16 | frame[i + 3] << 24
        words.append(f'{(w & 0xffffffff):08x}')
    (d / 'frame_words.hex').write_text('\n'.join(words) + '\n')


def check(d, port_b):
    log = (Path(d) / 'vvp.log').read_text()
    print(log, end='')
    if 'FAIL' in log or 'PASS: S32 top safe/reset/SPI/clock/RX/TX/abort checks' not in log:
        raise SystemExit('top-level simulation did not pass')

    def expected(words, length):
        raw = b''.join(w.to_bytes(4, 'little') for w in words)[:length]
        raw += b'\0' * max(0, 60 - len(raw))
        crc = zlib.crc32(raw) & 0xffffffff
        return raw + crc.to_bytes(4, 'little')

    def sent(name):
        return [bytes.fromhex(line.split()[2]) for line in (Path(d) / name).read_text().splitlines()]

    want = [
        expected([(0x55aa55aa ^ i) & 0xffffffff for i in range(16)], 60),
        expected([(0x11223344 ^ i) & 0xffffffff for i in range(10)], 37),
        expected([(0x13579bdf ^ i) & 0xffffffff for i in range(32)], 128),
        expected([0xdeadbeef], 4),
    ]
    want_b = [expected([(0x0badcafe ^ i) & 0xffffffff for i in range(16)], 60)] if port_b else []
    for name, frames in ('sent.txt', want), ('sent_b.txt', want_b):
        if sent(name) != frames:
            raise SystemExit(f'{name}: got {[f.hex() for f in sent(name)]}, want {[f.hex() for f in frames]}')
    print(f'OK S32 top-level safe state, registers, clocks, RX, TX frames/FCS, SPI aborts, port B {"sends and receives" if port_b else "silent"}')


AT_B = bytes.fromhex('001dc1111111')


def chain_frames():
    """(at A, at B). While the sockets are apart: one for everybody at each, of which that at A alone reaches the unit, and none goes through. Joined: each a frame for us and one for everybody, then
    one that goes through to the other socket and not to us. At last a frame of ours comes in at B."""
    through = udp(4440, bytes(18), to=AT_B)
    return ([(1_050_000, arp(), 0), (1_200_000, udp(4440, bytes(range(18))), 0), (1_260_000, arp(), 0), (1_330_000, through, 0)],
            [(1_080_000, sent_by(AT_B, arp()), 0), (1_230_000, sent_by(AT_B, udp(4440, bytes(range(18)))), 0), (1_290_000, sent_by(AT_B, arp()), 0),
             (1_335_000, sent_by(AT_B, OTHER + through[6:]), 0), (1_640_000, sent_by(MAC, arp()), 0)])


def chain_prepare(d):
    d = Path(d)
    d.mkdir(parents=True, exist_ok=True)
    (d / 'frame_words.hex').write_text('0\n')
    for name, frames in zip(('frames.hex', 'frames_b.hex'), chain_frames()):
        play(str(d / name), frames)


def chain_check(d):
    d = Path(d)
    log = (d / 'vvp.log').read_text()
    if 'FAIL' in log or 'PASS: S32 chain' not in log:
        raise SystemExit(log + 'the chain did not pass')
    a, b = chain_frames()
    ours = [a[0][1], a[1][1], b[1][1], a[2][1], b[2][1]]
    got = [line.split()[1:] for line in log.splitlines() if line.startswith('GOT')]
    want = [[f'{int.from_bytes(f[i:i + 4], "little"):08x}' for i in (0, 4, 8, 56)] for f in ours]
    assert got == want, (got, want)

    def sent(name):
        out = [bytes.fromhex(line.split()[2]) for line in (d / name).read_text().splitlines()]
        assert all(fcs_ok(f) for f in out), 'check sequence'
        return [f[:-4] for f in out]

    def of_ours(to):
        return to + MAC + b''.join((0x77770000 ^ i).to_bytes(4, 'little') for i in range(3, 15))
    for name, want in (('sent.txt', [b[2][1], b[3][1], of_ours(OTHER), of_ours(BROADCAST), of_ours(BROADCAST)]),
                       ('sent_b.txt', [of_ours(BROADCAST), a[2][1], a[3][1], of_ours(AT_B), of_ours(BROADCAST)])):
        assert sent(name) == want, (name, [f.hex() for f in sent(name)], [f.hex() for f in want])
    print('OK S32 one network: apart until it was asked for; then frames for us from both sockets, groups and those of others through, ours to where they belong; apart when the program or a ring says so')


if __name__ == '__main__' and sys.argv[1].startswith('chain'):
    chain_prepare(sys.argv[2]) if sys.argv[1] == 'chain-prepare' else chain_check(sys.argv[2])
elif __name__ == '__main__':
    what, folder, *port = sys.argv[1:]
    prepare(folder) if what == 'prepare' else check(folder, port == ['1'])
