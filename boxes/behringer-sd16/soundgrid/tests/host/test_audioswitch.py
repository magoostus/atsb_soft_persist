#!/usr/bin/env python3
# Copyright (c) 2026 Norman Alié and the OpenStagebox contributors
# SD16 port: Rieger Gergő
"""Configuration switch of the audio block (github.com/normanalie/OpenStagebox/issues/5), on the host: fw/audio.c with the real
control plane, through tests/host/audioswitch.c, which records every audio register write with
its sample time.

A new stream.set_config must not disturb the configuration that is running. The audio block
keeps sending and receiving it until the switch date, then the new configuration is written
between the last packet of the old one and the first packet of the new one:

 - no turn-off and no table write between set_config and the switch date, but for what is received, which has two sets of tables in
   the block (register 30): the next one is written into the closed set, and opened with its token before the date. The set that
   plays is never written while it is open, stays open until its last packets cannot be in time any more, and is closed then;
 - every write of what is sent after the last packets of the old configuration (dated date - fpp)
   have left: they leave at date - 1 and take a few samples on the wire (4.5 for two streams of
   8 channels and 16 samples); and at least 2 samples before the next packet of either
   configuration leaves, at date + fpp - 1, fpp the smallest of the streams on, old or new
   (packet sizes are per stream, LV1 picks them from the server buffer, the PC driver stays at
   32). When that gap is too short for the writes (8 samples per packet with two streams), the
   emission is cut first instead;
 - after the switch, the same tables as when the new configuration is programmed from nothing;
 - the date is the one the device knows: activate_config as clock master; as slave, the one the
   master publishes in its beacon (word 8 = token about to start, word 9 = its date on the master
   counter, 1 = no date yet), as the Waves driver and the SGS server read it. A date already passed
   when the beacon arrives, or a beacon whose running token (word 7) is already the new one: switch
   at once. No beacon, or word 8 without a date: the old configuration keeps running;
 - the clock stream (github.com/normanalie/OpenStagebox/issues/17): as clock master with nothing patched, LV1 asks for one transmit stream to
   the server with no channel. It is a stream like any other: switched on at the activation date, kept
   through a switch that adds or removes real audio, changes its packet size or its destination, and not
   disturbed by a request that comes in another order or twice.

    test_audioswitch.py <audioswitch executable> [wide]        wide: built for a box with 32 inputs (fw/audio_regs.h)
"""
import math
import struct
import subprocess
import sys

US = bytes.fromhex('025338000001')
C1 = bytes.fromhex('0a0000000001')
M = bytes.fromhex('001cd1aa0001')
SERV = bytes.fromhex('0a00000a0b0c')
PC = bytes.fromhex('0a00000a0b0d')
SERV2 = bytes.fromhex('0a00000a0b0e')
BCAST = b'\xff' * 6
SG = b'\x89\x08'
TA, TB = 0x11110001, 0x22220002
MOFF = 0x40000000                          # slave: master counter = local counter + MOFF
TC, TD, TE = 0x33330003, 0x44440004, 0x55550005
TK, TL, TM, TN, TO, TP = 0x66660006, 0x77770007, 0x88880008, 0x99990009, 0xaaaa000a, 0xbbbb000b
TQ, TR = 0xcccc000c, 0xdddd000d
WIDE = sys.argv[3:] == ['wide']              # after the two programs, with the short and with the long time
# Registers: the first transmit stream, its bit "on", how many there are; where the stream begins in register 13; places of the map and its shift; packet sizes of received streams
TX, ON, SLOTS, MAP, RX_SIZE = (40, 0x40, 8, 128, 16) if WIDE else (8, 0x20, 4, 64, 8)
TABLES = {0, 3, 4, 5, 6, 7, 12, 13, 18, *range(40, 48), *range(64, 128)} if WIDE else {0, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15, 16, 17, 18, 19, 20, 21, 22, 23, 24, 25, 26}
SET = {3, 4, 5, 6, 7, 12}                   # registers of a receive set; with them the upper bits of 18, below those of the transmit streams
SW_WRITE = 5                               # fw/audio.c: samples kept for the writes


def hdr(sp, dp, op, mc, cookie, minor=1, ctx=3):
    return struct.pack('<HHBBHHBBH', 0x0501, ctx, 1, minor, sp, dp, op, mc, 0) + struct.pack('<Q', cookie)


def req(svc, op, body=b'', cookie=0):
    return US + C1 + SG + hdr(svc, 0x64 + svc, op, 0x02, cookie) + body


def tx(dst, idx, stream, chans, fpp=16):
    e = dst + struct.pack('<HHHHHHH', idx, stream, 0, fpp, 0x40, 0, len(chans)) + struct.pack('<%dH' % len(chans), *chans)
    return e + bytes(-len(e) % 4)


def rx(src, stream, pairs, fpp=16, asked=0x20):
    return src + struct.pack('<HHHHH', stream, 0, fpp, asked, len(pairs)) + b''.join(struct.pack('<HH', a, b) for a, b in pairs)


def set_config(token, txs, rxs, cookie):
    body = struct.pack('<II', 1, token) + bytes(32) + struct.pack('<HH', len(txs), len(rxs)) + b''.join(txs) + b''.join(rxs)
    return req(1, 0x1e, body, cookie)


# Two configurations as LV1 sends them when the server buffer changes: same links, new token,
# and here also other channels and streams, so that headers, channel lists and map all change.
CFG = {
    TA: ([tx(SERV, 0, 1, [0, 1, 2, 3, 4, 5, 6, 7]), tx(PC, 1, 3, [0, 1])], [rx(SERV, 2, [(0xF00, 0), (0xF01, 1)])]),
    TB: ([tx(SERV, 0, 4, [0, 1, 2, 3]), tx(PC, 1, 6, [2, 3])], [rx(SERV, 5, [(0xF00, 2), (0xF01, 3), (0xF02, 7)])]),
    # server buffer 224: 32 samples per packet
    TC: ([tx(SERV, 0, 4, [0, 1, 2, 3], 32), tx(PC, 1, 6, [2, 3], 32)], [rx(SERV, 5, [(0xF00, 2), (0xF01, 3)], 32)]),
    # server buffer 40: 8 samples per packet, the PC driver stays at 32
    TD: ([tx(SERV, 0, 4, [0, 1, 2, 3], 8), tx(PC, 1, 6, [2, 3], 32)], [rx(SERV, 5, [(0xF00, 2), (0xF01, 3)], 8)]),
    # server buffer 80 with the PC driver: 16 and 32
    TE: ([tx(SERV, 0, 4, [0, 1, 2, 3], 16), tx(PC, 1, 6, [2, 3], 32)], [rx(SERV, 5, [(0xF00, 2)], 16)]),
    # clock master, nothing patched: the clock stream alone; then 16 inputs patched to the server
    TK: ([tx(SERV, 0, 1, [])], []),
    TL: ([tx(SERV, 0, 4, list(range(16)))], [rx(SERV, 2, [(0xF00, 0), (0xF01, 1)])]),
    # the clock stream with server buffers 40 and 224, beside a stream with channels, to another server
    TM: ([tx(SERV, 0, 1, [], 8)], []),
    TN: ([tx(SERV, 0, 1, [], 32)], []),
    TO: ([tx(SERV, 0, 4, list(range(16))), tx(SERV, 1, 1, [])], []),
    TP: ([tx(SERV2, 0, 1, [])], []),
    # the same patch, the server asks the outputs to wait 100 or 64 samples
    TQ: ([tx(SERV, 0, 4, [0, 1, 2, 3])], [rx(SERV, 5, [(0xF00, 2)], asked=100)]),
    TR: ([tx(SERV, 0, 4, [0, 1, 2, 3])], [rx(SERV, 5, [(0xF00, 2)], asked=64)]),
}


def tx_streams(token):
    """(channels, samples per packet) of each transmit stream of a configuration."""
    out = []
    for e in CFG[token][0]:
        fpp, n = struct.unpack_from('<H', e, 12)[0], struct.unpack_from('<H', e, 18)[0]
        out.append((n, fpp))
    return out


def slots(token):
    """The slot of the block of each transmit stream, at 48 kHz. The wide block serves the LV1 server first at every rate, so other receivers have the last slots there."""
    low, high, out = iter(range(SLOTS)), iter(range(SLOTS - 1, -1, -1)), []
    for e in CFG[token][0]:
        out.append(next(high if WIDE and e[:6] == PC else low))
    return out


def window(old, new):
    """(first, last) sample, from the date, where the switch may be written; None if the gap is too
    short and the emission must be cut first. The last old packets leave at date - 1 together."""
    gap = min(f for _, f in tx_streams(old) + tx_streams(new))
    lo, hi = window_lo(old), gap - 1 - 2
    return (lo, hi) if math.ceil(lo + 1) + SW_WRITE <= gap - 1 else None


def beacon(st, token, nxt=0, at=1):
    """Master beacon: running token (word 7), next token (word 8) and its date (word 9)."""
    return BCAST + M + SG + hdr(9, 9, 0x01, 0x09, 0, minor=4, ctx=0) + \
        struct.pack('<12I', st & 0xffffffff, 0, 0, 0, 48000, 0, 0, token, nxt, at & 0xffffffff, 0, 1)


def align512(x):
    return (x + 511) & ~511


class Bench:
    def __init__(self, exe):
        self.exe, self.cmds = exe, []

    def frame(self, t, f):
        self.cmds.append('H %d %s' % (t, f.hex()))

    def outputs(self, playing):
        self.cmds.append('O %d' % playing)

    def loop(self, t0, t1, step=7):
        self.cmds += ['L %d' % t for t in range(t0, t1, step)]

    def run(self):
        out = subprocess.run([self.exe, 'IONIC', US.hex()], input='\n'.join(self.cmds) + '\n',
                             capture_output=True, text=True, check=True).stdout
        writes, frames, turn = [], [], 0
        for line in out.splitlines():
            if line.startswith('W '):
                _, t, n, v = line.split()
                writes.append((int(t), int(n), int(v, 16), turn))
            elif line.startswith('F '):
                frames.append(bytes.fromhex(line[2:]))
            elif line == '.':
                turn += 1
        return writes, frames


def activation(frames, token):
    """Date in the reply to activate_config (clock master)."""
    for f in frames:
        p = f[14:]
        if f[6:12] == US and p[10] == 0x1c and p[11] & 0x80 and len(p) >= 30:
            return struct.unpack_from('<I', p, 26)[0]
    raise AssertionError('no reply to activate_config %08x' % token)


def image(writes, until=None):
    """Registers, headers and map that the audio block holds after the writes."""
    reg, hdrs, sets, chosen, last = {}, [bytearray(48) for _ in range(SLOTS)], [({}, [0] * MAP), ({}, [0] * MAP)], 0, 0
    for t, n, v, _ in writes:
        if until is not None and t >= until:
            break
        if n == 13:
            hdrs[v >> 14 & SLOTS - 1][v >> 8 & 63] = v & 0xff
        elif n == 12:
            sets[chosen][1][v >> 4 & MAP - 1] = v & 15
        elif n in SET:
            sets[chosen][0][n] = v
            last = chosen if n == 3 else last
        elif n == 30:
            chosen = v & 1
        else:
            reg[n] = v
    reg.update(sets[last][0])                # the receive set that was opened last
    mp = sets[last][1]
    active = [s for s in range(SLOTS) if reg.get(TX + s, 0) & ON]
    if WIDE:                                 # the channels of a stream that is off, and those behind its last one, are read by nobody
        reg = {n: v for n, v in reg.items() if n < 64 or n - 64 >> 3 in active and 4 * (n - 64 & 7) < reg[TX + (n - 64 >> 3)] & 63}
    return {'reg': {n: v for n, v in reg.items() if n not in (1,)}, 'hdr': [bytes(hdrs[s]) for s in active],
            'map': [m if m & 8 else 0 for m in mp]}


def outgoing(writes):
    """The writes without those of a receive set: registers 3 to 7 and 12, and 18 when it leaves the sizes of what is sent as they are."""
    out, held = [], 0
    for w in writes:
        if w[1] == 18:
            same, held = (w[2] ^ held) & (1 << RX_SIZE) - 1 == 0, w[2]
            if same:
                continue
        if w[1] not in SET and w[1] != 30:
            out.append(w)
    return out


def receive_sets(name, writes, date, new, late):
    """The two receive sets through a switch: no write into an open one, the new one open by the date, the old one until its packets are too late to be heard."""
    chosen, is_open, sizes, bad, opened, closed, wait = 0, [None, None], [0, 0], [], None, None, 0
    for w in writes:
        t, n, v, _ = w
        if n == 30:
            chosen = v & 1
            if is_open[chosen] is not None and t >= date:
                closed = closed or (t, is_open[chosen], wait)
            is_open[chosen] = None
        elif n in SET or n == 18:
            if is_open[chosen] is not None and (n != 18 or v >> RX_SIZE != sizes[chosen]):
                bad.append(w)
            if n == 18:
                sizes[chosen] = v >> RX_SIZE
            if n == 3:
                is_open[chosen] = v
                opened = t if v == new and opened is None else opened
        elif n == 2:
            wait = v                         # the wait in force: a longer one that the new configuration asks for comes later
    first, last = late or (date, date)
    ends = [v for v in is_open if v is not None]
    return [('%s: a receive set is written only while it is closed' % name, not bad, bad[:3]),
            ('%s: the new one is open by the date, the old one until its packets are too late, then closed' % name,
             opened is not None and opened <= last and closed and closed[1] != new and closed[0] >= first + closed[2] and ends == [new],
             (opened and opened - date, closed and (closed[0] - date, hex(closed[1]), closed[2]), ends))]


def reference(exe, token):
    """Image after programming `token` from nothing (clock master)."""
    b = Bench(exe)
    b.frame(100, req(2, 0x11, struct.pack('<6sBBII', US, 1, 2, 48000, 1), 1))
    txs, rxs = CFG[token]
    b.frame(200, set_config(token, txs, rxs, 2))
    b.frame(300, req(1, 0x1c, struct.pack('<IH', token, 0), 3))
    b.loop(400, 400 + 16000)
    w, f = b.run()
    return image(w)


def check_switch(name, writes, t_cfg, date, ref, late=None, old=TA, new=TB):
    """Checks for a switch from `old` to `new` (tables `ref`), announced at t_cfg, due at `date`.
    late: (earliest, latest) when the device learns the date after it has passed."""
    out = []
    # The header of a stream that the old configuration does not send may be written ahead: nothing reads it.
    idle = set(range(SLOTS)) - set(slots(old))
    before = [w for w in outgoing(writes) if t_cfg <= w[0] < date and w[1] in TABLES and not (w[1] == 13 and w[2] >> 14 in idle)]
    out.append(('%s: nothing of what is sent written between set_config and the switch date' % name, not before,
                before[:3]))
    sw = [w for w in (writes if late else outgoing(writes)) if w[0] >= date and w[1] in TABLES]
    out += receive_sets(name, writes, date, new, late)
    if late:
        lo, hi = late
        ok = sw and lo <= sw[0][0] and sw[-1][0] <= hi
        out.append(('%s: switch written once the date is known, never before it' % name, ok,
                    sw and (sw[0][0] - date, sw[-1][0] - date)))
    else:
        win = window(old, new)
        was_on = [TX + t for t in slots(old)]
        off = [w for w in sw if (w[1] == 0 and not w[2] & 1) or (w[1] in was_on and not w[2] & ON)]
        if win:
            lo, hi = date + win[0], date + win[1]
            ok = sw and lo <= sw[0][0] and sw[-1][0] <= hi
            out.append(('%s: switch written between the last old packet and the first new one' % name, ok,
                        sw and (sw[0][0] - date, sw[-1][0] - date)))
            out.append(('%s: no turn-off at the switch' % name, not off, off[:3]))
        else:
            lo = date + window_lo(old)
            ok = sw and lo <= sw[0][0] and off and off[0] == sw[0] and [w for w in sw if w[1] == 13][0][0] >= off[-1][0] + 4
            out.append(('%s: gap too short, emission cut once the old packets have left, then written' % name, ok,
                        sw and (sw[0][0] - date, off[:2])))
    out.append(('%s: tables of the new configuration, as programmed from nothing' % name,
                image(writes) == ref, ''))
    lg = {8: 0, 16: 1, 32: 2}
    sizes = sum(lg[f] << 2 * i for i, (_, f) in zip(slots(new), tx_streams(new)))
    sizes += sum(lg[struct.unpack_from('<H', e, 10)[0]] << RX_SIZE + 2 * i for i, e in enumerate(CFG[new][1]))
    got = image(writes)['reg'].get(18)
    out.append(('%s: packet sizes of every stream in register 18' % name, got == sizes,
                (got is not None and hex(got), hex(sizes))))
    return out


def window_lo(old):
    """A packet with no channel is padded to the 60 bytes of the shortest Ethernet frame."""
    return -1 + sum(8 + 48 + (4 * n * f or 12) + 4 + 12 for n, f in tx_streams(old)) * 8 / 100e6 * 48000


ANNOUNCE_US = req(2, 0x11, struct.pack('<6sBBII', US, 1, 2, 48000, 1), 1)


def scenario_master(exe, ref, old=TA, new=TB, name=None, seen_at=None):
    """`seen_at`: samples from the date to the last turn of the main loop before it, the next one coming late: the
    switch must have been prepared in that turn."""
    b = Bench(exe)
    b.frame(100, ANNOUNCE_US)
    b.frame(200, set_config(old, *CFG[old], 2))
    b.frame(300, req(1, 0x1c, struct.pack('<IH', old, 0), 3))
    b.loop(400, 16000)
    t_cfg = 16003
    b.frame(t_cfg, set_config(new, *CFG[new], 4))
    b.frame(t_cfg + 211, req(1, 0x1c, struct.pack('<IH', new, 0), 5))
    start = list(b.cmds)
    b.loop(t_cfg + 300, t_cfg + 15000)
    w, f = b.run()
    date = activation([x for x in f if len(x) > 40 and x[14 + 10] == 0x1c and struct.unpack_from('<Q', x, 14 + 14)[0] == 5], new)
    if seen_at is not None:
        b.cmds = start
        b.loop(t_cfg + 300, date - 500, 50)
        b.loop(date + seen_at, date + 400, 200 - seen_at)
        w, f = b.run()
    sizes = lambda t: '/'.join(str(f) for _, f in tx_streams(t))
    name = name or ('clock master, activate_config' if (old, new) == (TA, TB) else
                    'clock master, %s to %s samples per packet' % (sizes(old), sizes(new)))
    return check_switch(name, w, t_cfg, date, ref, old=old, new=new)


def status(frames, cookie):
    """Status of the reply to the request `cookie`."""
    for f in frames:
        if f[6:12] == US and f[12:14] == SG and f[25] & 0x80 and struct.unpack_from('<Q', f, 28)[0] == cookie:
            return struct.unpack_from('<I', f, 36)[0]
    return None


def scenario_clock_orders(exe, ref):
    """The clock stream TK when the requests of the controller do not come once and in the usual order."""
    def activate(cookie):
        return req(1, 0x1c, struct.pack('<IH', TK, 0), cookie)
    out = []
    # The configuration arrives before the device is told that it is the master.
    b = Bench(exe)
    b.frame(100, set_config(TK, *CFG[TK], 2))
    b.frame(200, ANNOUNCE_US)
    b.frame(300, activate(3))
    b.loop(400, 16000)
    w, f = b.run()
    st = (status(f, 2), status(f, 3))
    out.append(('clock stream, set_config before announce_master: accepted, started by activate_config',
                st == (0, 0) and image(w) == ref, st))
    # activate_config sent twice before the date, then the running configuration sent and activated again:
    # refused as the same configuration (0x25), the stream is not touched.
    b = Bench(exe)
    b.frame(100, ANNOUNCE_US)
    b.frame(200, set_config(TK, *CFG[TK], 2))
    b.frame(300, activate(3))
    b.frame(350, activate(4))
    b.loop(400, 16000)
    b.frame(16003, set_config(TK, *CFG[TK], 5))
    b.frame(16100, activate(6))
    b.loop(16200, 30000)
    w, f = b.run()
    st = [status(f, c) for c in (2, 3, 4, 5, 6)]
    again = [x for x in w if x[0] >= activation(f, TK) + 100 and x[1] in TABLES]
    out.append(('clock stream, activate_config and set_config repeated: 0x25, nothing rewritten',
                st == [0, 0, 0x25, 0x25, 0x25] and not again and image(w) == ref, (st, again[:3])))
    # A patch is sent but never activated: the clock stream keeps running as it is.
    b = Bench(exe)
    b.frame(100, ANNOUNCE_US)
    b.frame(200, set_config(TK, *CFG[TK], 2))
    b.frame(300, activate(3))
    b.loop(400, 16000)
    b.frame(16003, set_config(TL, *CFG[TL], 4))
    b.loop(16100, 30000)
    w, f = b.run()
    again = [x for x in w if x[0] >= 16003 and x[1] in TABLES]
    out.append(('clock stream, next set_config never activated: nothing written, it keeps running',
                status(f, 4) == 0 and not again and image(w) == ref, again[:3]))
    # As clock master, another configuration after one that has been activated but has not begun: the running one goes on until the new one begins.
    # In whatever order: its activation before or after the date of the one that it replaces, which may also be sent and activated once more.
    for name, new, after in (('activated before that date', TC, -300), ('activated after that date', TC, 400), ('and that one again', TB, None)):
        b = Bench(exe)
        b.frame(100, ANNOUNCE_US)
        b.frame(200, set_config(TA, *CFG[TA], 2))
        b.frame(300, req(1, 0x1c, struct.pack('<IH', TA, 0), 3))
        b.loop(400, 16000)
        b.frame(16003, set_config(TB, *CFG[TB], 4))
        b.frame(16100, req(1, 0x1c, struct.pack('<IH', TB, 0), 5))
        start = list(b.cmds)
        w, f = b.run()
        gone = activation([x for x in f if struct.unpack_from('<Q', x, 28)[0] == 5], TB)
        b.cmds = start
        b.loop(16200, gone - 1500)
        b.frame(gone - 1500, set_config(TC, *CFG[TC], 6))
        if after is None:
            b.frame(gone - 1400, set_config(TB, *CFG[TB], 7))
        at = gone + (after or -1300)
        b.loop(gone - 1390, at)
        b.frame(at, req(1, 0x1c, struct.pack('<IH', new, 0), 8))
        b.loop(at + 50, at + 15000)
        w, f = b.run()
        date = activation([x for x in f if struct.unpack_from('<Q', x, 28)[0] == 8], new) if status(f, 8) == 0 else 0
        gap = [x for x in outgoing(w) if gone - 1500 <= x[0] < date and x[1] in TABLES and x[1] != 13]
        cut = [x for x in w if x[0] >= gone - 1500 and x[1] == 0 and not x[2] & 1]
        out.append(('another set_config in place of a pending one, %s: no silence until it begins' % name,
                    date > gone and not gap and not cut and image(w) == reference(exe, new), (status(f, 8), date - gone, gap[:3], cut[:3])))
    return out


def slave_bench(exe, t_cfg):
    b = Bench(exe)
    b.cmds.append('S %d' % MOFF)
    b.frame(100, set_config(TA, *CFG[TA], 2))
    b.frame(200, beacon(200 + MOFF, TA))             # the master already runs TA: it starts at once
    b.loop(201, t_cfg)
    b.frame(t_cfg, set_config(TB, *CFG[TB], 4))
    return b


def scenario_slave(exe, ref, name, beacon_at=None, token=TA, nxt=0, at=1):
    """Locked slave, set_config at t_cfg, then one master beacon at `beacon_at` (local counter)
    carrying words 7, 8 and 9. `at` is a local date, published on the master counter."""
    t_cfg = 15005
    b = slave_bench(exe, t_cfg)
    if beacon_at is not None:
        b.loop(t_cfg + 1, beacon_at)
        b.frame(beacon_at, beacon(beacon_at + MOFF, token, nxt, at + MOFF if at != 1 else 1))
        b.loop(beacon_at + 1, t_cfg + 14000)
    else:
        b.loop(t_cfg + 1, t_cfg + 14000)
    w, _ = b.run()
    if token == TB or (nxt == TB and at != 1 and at <= beacon_at):
        return check_switch(name, w, t_cfg, beacon_at if token == TB else at, ref,
                            late=(beacon_at, beacon_at + 200))
    if nxt == TB and at != 1:
        return check_switch(name, w, t_cfg, at, ref)
    after = [x for x in w if x[0] >= t_cfg and x[1] in TABLES]
    return [('%s: nothing written, the old configuration keeps running' % name, not after, after[:3])]


def scenario_rate(exe):
    """Clock master, audio running, then another sample rate and a new configuration right after it: the reception (register 0,
    bit 0) is off only while the block is written. It must see the stream from the start to tell when it has settled (settle.c)."""
    b = Bench(exe)
    b.frame(100, req(2, 0x11, struct.pack('<6sBBII', US, 1, 2, 48000, 1), 1))
    b.frame(200, set_config(TA, *CFG[TA], 2))
    b.frame(300, req(1, 0x1c, struct.pack('<IH', TA, 0), 3))
    b.loop(400, 16000)
    t = 16003
    b.frame(t, req(2, 0x11, struct.pack('<6sBBII', US, 1, 2, 44100, 1), 4))
    b.frame(t + 500, set_config(TB, *CFG[TB], 5))
    b.frame(t + 700, req(1, 0x1c, struct.pack('<IH', TB, 0), 6))
    b.loop(t + 800, t + 60000, 50)
    w, _ = b.run()
    on = [x[0] - t for x in w if x[0] >= t and x[1] == 0 and x[2] & 1]
    started = [x for x in w if x[0] >= t and x[1] == 3 and x[2] == TB]
    return [('rate change: reception on again at once, and through the configuration that follows',
             started and on and on[0] <= 200, (on[:3], len(started)))]


def scenario_high_rate(exe):
    """48 to 96 kHz as clock master, then a switch of configuration at 96 kHz. The writes of a switch take the same
    time, twice as many samples: with 32 samples per packet and a light configuration they fit in the gap, else
    the emission is cut first. The clock streams must come back in every case."""
    for old, new, cut in ((TN, TC, False), (TK, TL, False), (TL, TK, True), (TC, TN, False)):
        b = Bench(exe)
        b.frame(100, req(2, 0x11, struct.pack('<6sBBII', US, 1, 2, 48000, 1), 1))
        b.loop(200, 2000)
        b.frame(2000, req(2, 0x11, struct.pack('<6sBBII', US, 1, 2, 96000, 1), 2))
        b.frame(2300, set_config(old, *CFG[old], 3))
        b.frame(2500, req(1, 0x1c, struct.pack('<IH', old, 0), 4))
        b.loop(2600, 130000, 11)
        t = 130007
        b.frame(t, set_config(new, *CFG[new], 5))
        b.frame(t + 300, req(1, 0x1c, struct.pack('<IH', new, 0), 6))
        b.loop(t + 400, t + 40000, 11)
        w, f = b.run()
        date = activation([x for x in f if len(x) > 40 and x[24] == 0x1c and struct.unpack_from('<Q', x, 28)[0] == 6], new)
        # As in check_switch(): the header of a stream that the old one does not send may be written ahead.
        idle = range(len(tx_streams(old)), SLOTS)
        sw = [x for x in outgoing(w) if x[0] >= t and x[1] in TABLES and not (x[0] < date and x[1] == 13 and x[2] >> 14 in idle)]
        lo = -1 + (window_lo(old) + 1) * 2
        gap = min(n for _, n in tx_streams(old) + tx_streams(new))
        # At 96 kHz the server comes first; what the others get here fits beside it.
        on = {x[1]: x[2] for x in sw if x[1] in range(TX, TX + SLOTS)}
        lit = [on.get(TX + i, 0) for i in range(SLOTS) if on.get(TX + i, 0) & ON]
        streams = CFG[new][0]
        # The slots that the new one uses: the server from the first on, others from the last down.
        off = [x for x in sw if on.get(x[1], 0) & ON and not x[2] & ON]
        ok = sw and date + lo <= sw[0][0] and bool(off) == cut and (cut or sw[-1][0] < date + gap - 1) \
            and lit == [ON | struct.unpack_from('<H', e, 18)[0] for e in streams]
        delay = [x[2] for x in w if x[1] == 2]
        name = '96 kHz, switch %08x to %08x: %s, every stream on, wait as asked' % (old, new, 'emission cut first' if cut else 'written in the gap')
        # Every stream here asks for 32 samples: the least that its packets allow, or the usual time without one.
        want = max([struct.unpack_from('<H', e, 10)[0] + 64 for e in CFG[new][1] if struct.unpack_from('<H', e, 14)[0]] or [160])
        yield name, ok and delay[-1] == want, (sw and (sw[0][0] - date, sw[-1][0] - date), off[:2], lit)


def scenario_wait(exe):
    """The server asks for another wait while sound plays: everything else changes on its date. A longer wait comes 192 samples later, when the outputs have faded; a
    shorter one half a second after the last change. While the outputs are closed both come with the configuration, and nothing is left to do when they open: a
    write after that would be a gap, and the stream would settle again (audio_retime())."""
    CFG[TQ ^ 1] = CFG[TQ]
    CFG[TR ^ 1] = CFG[TR]
    up, down, closed = (192, 230), (24192, 24230), (0, 40)
    for name, steps, want in (
            ('longer, outputs closed', (TR, TQ), [(1, 100, closed)]), ('shorter, outputs closed', (TQ, TR), [(1, 64, closed)]),
            ('longer, 64 to 100', (TR, TQ), [(1, 100, up)]), ('shorter, 100 to 64', (TQ, TR), [(1, 64, down)]), ('the same', (TQ, TQ ^ 1), []),
            ('shorter and back at once', (TQ, TR, TQ), []),
            ('longer, shorter, longer, shorter: up once, down once, after the last', (TR, TQ, TR, TQ, TR), [(1, 100, up), (4, 64, down)])):
        b, dates = Bench(exe), []
        b.frame(100, ANNOUNCE_US)
        b.frame(200, set_config(steps[0], *CFG[steps[0]], 2))
        b.frame(300, req(1, 0x1c, struct.pack('<IH', steps[0], 0), 3))
        b.loop(400, 16000)
        t = 16003
        b.outputs('closed' not in name)
        for n, token in enumerate(steps[1:]):
            b.frame(t, set_config(token, *CFG[token], 10 + n))
            b.frame(t + 211, req(1, 0x1c, struct.pack('<IH', token, 0), 30 + n))
            b.loop(t + 300, t + 15000)
            t += 15003
        b.outputs(True)
        b.loop(t, t + 30000)
        w, f = b.run()
        dates = [activation([x for x in f if len(x) > 40 and x[24] == 0x1c and struct.unpack_from('<Q', x, 28)[0] == 30 + n], token) for n, token in enumerate(steps[1:])]
        first = [x for x in w if x[1] == 2 and x[0] < dates[0]]
        waits = [x for x in w if x[1] == 2 and x[0] >= dates[0]]
        cut = [x for x in w if x[0] >= dates[0] and (x[1] == 0 and not x[2] & 1 or x[1] == TX and not x[2] & ON)]
        good = len(waits) == len(want) and all(x[2] == value and lo <= x[0] - dates[n - 1] <= hi for x, (n, value, (lo, hi)) in zip(waits, want))
        yield f'another wait, {name}', good, (dates, waits)
        yield '  ... neither reception nor transmission stops', not cut, cut[:3]
        yield '  ... the first one was in place from the start', bool(first) and first[-1][2] == CFG[steps[0]][1][0][12], first[-2:]


exe = sys.argv[1]
ref = reference(exe, TB)
t_cfg = 15005
date = align512(t_cfg + MOFF + 8000) - MOFF                     # a 512-aligned date on the master counter
checks = []
checks += scenario_master(exe, ref)
checks += scenario_master(exe, ref, name='clock master, switch seen 7.5 ms ahead', seen_at=-360)
checks += scenario_master(exe, reference(exe, TC), TA, TC)      # buffer 80 to 224
checks += scenario_master(exe, reference(exe, TE), TC, TE)      # 224 to 80, PC driver at 32
checks += scenario_master(exe, reference(exe, TD), TA, TD)      # 80 to 40: gap of 8 samples
ref_k = reference(exe, TK)
checks += scenario_master(exe, reference(exe, TL), TK, TL, 'clock stream, 16 inputs patched')
checks += scenario_master(exe, ref_k, TL, TK, 'clock stream, patch removed')
checks += scenario_master(exe, reference(exe, TM), TK, TM, 'clock stream, 16 to 8 samples per packet')
checks += scenario_master(exe, reference(exe, TN), TK, TN, 'clock stream, 16 to 32 samples per packet')
checks += scenario_master(exe, reference(exe, TO), TK, TO, 'clock stream, second stream with 16 inputs')
checks += scenario_master(exe, reference(exe, TP), TK, TP, 'clock stream, other server address')
checks += scenario_clock_orders(exe, ref_k)
checks += scenario_slave(exe, ref, 'slave, no beacon')
checks += scenario_slave(exe, ref, 'slave, beacon announcing the date ahead', t_cfg + 2000, nxt=TB, at=date)
checks += scenario_slave(exe, ref, 'slave, beacon announcing the date 300 before it', date - 300, nxt=TB, at=date)
checks += scenario_slave(exe, ref, 'slave, beacon announcing a date already passed', date + 300, nxt=TB, at=date)
checks += scenario_slave(exe, ref, 'slave, beacon already running the new token', t_cfg + 2000, token=TB)
checks += scenario_slave(exe, ref, 'slave, next token without a date', t_cfg + 2000, nxt=TB)
checks += scenario_rate(exe)
checks += list(scenario_high_rate(exe))
checks += list(scenario_wait(sys.argv[2]))                      # with the half second of the unit; the others end before it is over
for name, ok, detail in checks:
    print('  %-96s %s' % (name, 'right' if ok else 'WRONG %s' % (detail,)))
sys.exit(0 if all(ok for _, ok, _ in checks) else 1)
