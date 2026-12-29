#!/usr/bin/env python3
# Copyright (c) 2026 S32 AoIP port contributors
# Copyright (c) 2026 Rieger Gergő and the OpenStagebox contributors
"""The audio of the S32 from pin to pin on two networks (tb_s32_audio.v): every input in the packets of both ports, every output from the packets of both, one network missing for a
while and then the other. The outputs on the lines of both kinds of S32, two of 8 channels and eight of 2, and outputs 13 to 16 on AES/EBU too; then the program withdraws R_MCU_RUN, and
the PLL stands still: silence on all of them. usage: s32_audio_test.py prepare|check <folder> <rate>"""
import re
import struct
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[5]
sys.path[:0] = [str(ROOT / 'boxes/behringer-sd16/aoip/sim'), str(ROOT / 'boxes/behringer-sd16/aoip/base/sd16/tests/sim')]
import aes3  # noqa: E402
from frames import MAC, MAC_B, checksum, fcs_ok, play, udp  # noqa: E402

ST, PRE, MAC_LO, MAC_HI, CLKCTL, ADDA, RUN, RATE, RX_CHECK = 2, 28, 7, 8, 17, 21, 22, 15, 30
CTL, OFF, LATENCY, SEC_POS, SEC, LOOK, OUTPUT, RX_FLOW, TX_FLOW, TX_SLOT, TX_HEAD, RX_FLOW_B, TX_HEAD_B = range(32, 45)
SECOND, SAMPLES = 1000, 16
OPEN, END = 12000, 31000                                     # us: the audio opens before, the end
MUTE = END - 1500                                            # us: the outputs are muted, open again and lose their clock
MUTED, OPEN_AGAIN, NO_CLOCK = 1, 2, 3                        # marks in the files of the outputs
OUT_A, OUT_B = (17000, 20000), (22000, 25000)                # us: nothing comes at port A, at port B


def tables(rate):
    """The transmit flows: all 32 inputs at 48 kHz, above 48 as many as the line takes, some of each converter."""
    channels = list(range(1, 33)) if rate <= 48000 else [1, 2, 7, 8, 9, 16, 17, 18, 23, 24, 25, 26, 29, 30, 31, 32]
    return [channels[i:i + 8] for i in range(0, len(channels), 8)]


def head(flow, port, n):
    """Bytes 0 to 42 of a packet of ours with `n` bytes of samples."""
    source, target = (bytes([192, 168, 7, 20]), bytes([192, 168, 7, 30 + flow])) if port == 0 else (bytes([172, 31, 7, 20]), bytes([172, 31, 7, 30 + flow]))
    ip = struct.pack('>BBHHHBBH4s4s', 0x45, 0xb8, 37 + n, 0, 0x4000, 32, 17, 0, source, target)
    ip = ip[:10] + struct.pack('>H', checksum(ip)) + ip[12:]
    return bytes([2, port, 0, 0, 1, flow]) + (MAC_B if port else MAC) + b'\x08\0' + ip + struct.pack('>HHHH', 14848 + flow, 14336 + flow, 17 + n, 0) + b'\x02'


def word(out, date):
    """What output `out` (from 0) plays at sample `date`: never near full scale, never 0."""
    return (out + 1) << 18 | date & 0x3ffff


def prepare(d, rate):
    d = Path(d)
    d.mkdir(parents=True, exist_ok=True)
    c, offset = [], SECOND * rate
    write = lambda r, v: c.append((0, r, v & 0xffffffff))    # noqa: E731
    write(PRE, 0x50524531), write(MAC_LO, int.from_bytes(MAC[:4], 'little')), write(MAC_HI, int.from_bytes(MAC[4:], 'little'))
    write(ST, rate), write(CLKCTL, 0x1d if rate > 48000 else 0x19)
    for f, inputs in enumerate(tables(rate)):
        write(TX_FLOW, f << 8)
        for s, i in enumerate(inputs):
            write(TX_SLOT, f << 8 | s << 5 | 1 << 11 | i - 1)
        for port, reg in (0, TX_HEAD), (1, TX_HEAD_B):
            for i, b in enumerate(head(f, port, 24 * SAMPLES)):
                if port == 0 or i < 6 or 24 <= i < 34 or i in (36, 37):
                    write(reg, f << 14 | i << 8 | b)
    for reg in RX_FLOW, RX_FLOW_B:
        write(reg, 0 << 24 | 8 << 16), write(reg, 1 << 24 | 8 << 16)
    for o in range(16):
        write(OUTPUT, o << 8 | 128 | (o // 8) << 4 | o % 8)
    write(LATENCY, (3 if rate <= 48000 else 2) * rate // 1000)      # the most that the program sets (LATENCY_MOST_DBL): the register takes 240 samples
    write(RUN, 1), write(ADDA, 1)
    c.append((3, 0, OPEN - 3000)), c.append((7, 0, 0))
    write(OFF, offset), write(SEC_POS, SECOND * rate), write(SEC, SECOND), write(CTL, 7)
    for f, inputs in enumerate(tables(rate)):
        write(TX_FLOW, f << 8 | 0x20 | 0x10 | len(inputs))
    c.append((3, 0, MUTE))
    for r in CTL, OFF, LATENCY, SEC_POS, RX_FLOW:
        c.append((1, r, 0))
    c.append((6, 0, MUTED)), write(RUN, 0), c.append((2, 0, 400))
    c.append((6, 0, OPEN_AGAIN)), write(RUN, 1), c.append((2, 0, 400))
    clock = 0x1d if rate > 48000 else 0x19
    c.append((6, 0, NO_CLOCK)), write(CLKCTL, clock & ~8), c.append((2, 0, 150)), write(CLKCTL, clock), c.append((2, 0, 150))     # into reset while it plays, and out of it
    c.append((5, 0, 0)), c.append((2, 0, 300))
    c.append((4, 0, 0))
    (d / 'cmd.txt').write_text(''.join('%d %d %x\n' % x for x in c))
    # The sample counter begins with the simulation. A packet leaves its sender 0.1 ms after its last sample, on network B 40 us later.
    lines = [[], []]
    for first in range(OPEN * rate // 10 ** 6 // SAMPLES * SAMPLES, END * rate // 10 ** 6, SAMPLES):
        sent = (first + SAMPLES) * 10 ** 6 / rate + 100
        for port, (away, back) in (0, OUT_A), (1, OUT_B):
            if away <= sent < back:
                continue
            for flow in 0, 1:
                samples = b''.join(word(8 * flow + slot, first + k + offset).to_bytes(3, 'big') for k in range(SAMPLES) for slot in range(8))
                frame = udp(14336 + flow, struct.pack('>BII', 2, *divmod(first + offset, rate)) + samples, sport=6000, to=MAC_B if port else MAC)
                lines[port].append((int((sent + 40 * (port + flow)) * 100), frame, 0))
    play(str(d / 'frames.hex'), lines[0]), play(str(d / 'frames_b.hex'), lines[1])


def check_sent(d, rate):
    """Both ports send the same packets at the same instant, with their own heads; each input is at its place and none of its samples is missing."""
    flows, seen = tables(rate), {}
    ports = [[line.split() for line in (Path(d) / name).read_text().splitlines()] for name in ('sent.txt', 'sent_b.txt')]
    ports = [[x for x in port if int(x[1]) < (MUTE + 700) * 1000] for port in ports]    # ns: behind it the clock of the converters is gone
    assert len(ports[0]) == len(ports[1]) > 100, (len(ports[0]), len(ports[1]))
    for (_, at, a), (_, at_b, b) in zip(*ports):
        a, b = bytes.fromhex(a), bytes.fromhex(b)
        assert at == at_b and fcs_ok(a) and fcs_ok(b) and a[43:-4] == b[43:-4]
        f = a[33] - 30
        assert a[:43] == head(f, 0, 24 * SAMPLES) and b[:43] == head(f, 1, 24 * SAMPLES), (a[:43].hex(), b[:43].hex())
        sec, smp = struct.unpack('>II', a[43:51])
        for k in range(SAMPLES):
            for s, i in enumerate(flows[f]):
                p = 51 + 3 * (8 * k + s)
                v = int.from_bytes(a[p:p + 3], 'big')
                assert v >> 18 == i - 1, f'input {i} in flow {f}, slot {s}: that is input {(v >> 18) + 1}'
                seen.setdefault(i, []).append((sec * rate + smp + k, v & 0x3ffff))
    for i, samples in seen.items():
        steps = {(b[0] - a[0], b[1] - a[1]) for a, b in zip(samples, samples[1:])}
        assert steps == {(1, 1)}, (i, steps)
    assert len({(d0 - v0) for ((d0, v0), *_) in seen.values()}) == 1, 'the inputs are not of one instant'
    return len(ports[0]), len(seen)


def sections(path):
    """The lines of a file of the outputs, from one mark to the next."""
    parts = [[]]
    for line in Path(path).read_text().splitlines():
        parts.append([]) if line.startswith('#') else parts[-1].append(line)
    assert len(parts) == 4, (path, len(parts))
    return parts


def check_played(path, rate):
    """One kind of output lines: each output at its place, all 16 of one sample, none missing from the first one on; silent before, and again two frames after the program has said so."""
    parts = [[[int(x, 16) for x in line.split()] for line in part] for part in sections(path)]
    dates = []
    for frame in parts[0]:
        assert len(frame) == 16 and not any(w & 255 for w in frame), 'the 8 bits behind a sample'
        values = [w >> 8 for w in frame]
        whole = all(v >> 18 == o + 1 for o, v in enumerate(values)) and len({v & 0x3ffff for v in values}) == 1
        dates.append(values[0] & 0x3ffff if whole else None)
    first = next(i for i, x in enumerate(dates) if x is not None and all(y is not None for y in dates[i:i + 50]))
    played = dates[first:]
    assert None not in played and all(b - a == 1 for a, b in zip(played, played[1:])), ('a sample missing or wrong', [first + i for i, x in enumerate(played) if x is None][:5])
    assert len(played) > (MUTE - OPEN - 6500) * rate // 10 ** 6 and first > 0 and not any(any(frame) for frame in parts[0][:200]), (len(played), first)
    muted, again = parts[MUTED], parts[OPEN_AGAIN]
    assert len(muted) > 350 * rate // 10 ** 6 and not any(any(frame) for frame in muted[2:]), 'not silent without R_MCU_RUN'
    assert all(all(frame) for frame in again[-10:]), 'does not play again'
    return played


def check_aes(d, rate):
    """Both AES/EBU pairs: outputs 13 to 16 without a gap, with a status that says the rate; both wires low while the program does not run."""
    parts = sections(d / 'aes.txt')
    (d / 'aes_played.txt').write_text('\n'.join(parts[0]) + '\n')
    pairs, mirrored = aes3.wires(d / 'aes_played.txt')
    assert mirrored and parts[MUTED][-1].split()[1:] == list('0000') and int(parts[MUTED][-1].split()[0]) < (MUTE + 100) * 10 ** 6 and len(parts[OPEN_AGAIN]) > 1000
    for pair, edges in enumerate(pairs):
        frames = aes3.frames([t for t in edges if t > (OPEN + 6000) * 10 ** 6])     # with sound: the receiver finds the length of a half bit from the first pulses, and silence has few single ones
        assert {aes3.says(status) for _, status in aes3.blocks(frames)} == {rate}
        samples = [(a.pcm, b.pcm) for _, _, a, b in frames]
        dates = [a & 0x3ffff for a, _ in samples]
        assert all((a >> 18, b >> 18, b & 0x3ffff) == (13 + 2 * pair, 14 + 2 * pair, a & 0x3ffff) for a, b in samples) and all(b - a == 1 for a, b in zip(dates, dates[1:]))
        assert len(dates) > (MUTE - OPEN - 6500) * rate // 10 ** 6


def check(d, rate):
    packets, inputs = check_sent(d, rate)
    log = (Path(d) / 'vvp.log').read_text()
    assert 'collisions in the output rings: 0' in log, log[-300:]
    assert 'lines of the outputs at the end: 00 00000000 0000 0, held high 1111, faults of the stereo frames: 0' in log, log[-300:]
    # The PLL stopped with lines of both kinds high, they stayed so inside for the rest, some 230 us at 100 MHz, and nothing of it came out.
    held = re.search(r'high while the converters were in reset: 0, held back: (\d+)', log)
    assert held and int(held[1]) > 20000, log[-400:]
    played = check_played(Path(d) / 'dac.txt', rate)
    assert len(check_played(Path(d) / 'stereo.txt', rate)) in range(len(played) - 2, len(played) + 3)
    check_aes(Path(d), rate)
    read = dict(line.split() for line in (Path(d) / 'read.txt').read_text().splitlines())
    counts = {k: int(read[str(k)], 16) for k in (CTL, OFF, LATENCY, SEC_POS, RX_FLOW)}
    assert not counts[OFF] and not counts[LATENCY] and counts[SEC_POS] & 0xffff == 0 and counts[RX_FLOW] >> 16 == 0, counts
    spare = counts[SEC_POS] >> 16 & 255, counts[SEC_POS] >> 24
    assert min(spare) > 20 and max(spare) < 255, spare
    print(f'OK S32 audio at the pins, {rate} Hz: {packets} packets of {inputs} inputs the same on both ports, 16 outputs on both kinds of lines and 4 of them on AES/EBU without a gap for {len(played)} samples while network A was out '
          f'for {(OUT_A[1] - OUT_A[0]) // 1000} ms and then B; kept {counts[CTL] >> 16} of A and {counts[RX_FLOW] & 0xffff} of B, to spare {spare[0]} and {spare[1]} samples; silent without R_MCU_RUN and without a clock')


if __name__ == '__main__':
    what, folder, hz = sys.argv[1:]
    {'prepare': prepare, 'check': check}[what](folder, int(hz))
