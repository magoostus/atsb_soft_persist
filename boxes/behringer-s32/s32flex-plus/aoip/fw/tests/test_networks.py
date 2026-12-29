#!/usr/bin/env python3
# Copyright (c) 2026 S32 AoIP port contributors
# Copyright (c) 2026 Rieger Gergő and the OpenStagebox contributors
# License: PolyForm Noncommercial 1.0.0.
"""What a controller sees and does, with the finished program (unit.c): "Redundant" or "Switched", and what it has set after the power was away. The records and the orders are those that Eq-Libre found
with Dante Controller 4.18 and a WING (public issue 3 of ATSB), and so are the first of these scenes.

  - two networks are the state of the start. A choice is said at once and in force after the restart that the controller orders, in which the PHYs are in reset;
  - one network: record of one interface, the gateware joins the sockets only after both were asked, right before it once more, and nothing but that question leaves for the closed one; each box takes
    another time for it; a ring or a storm is not forgotten and stays closed until a cable moves;
  - subscriptions, names, latency, rate and the choice are there after power-off without anybody patching, the audio plays again by itself, 48 V is off; a damaged copy leaves the older one.

usage: test_networks.py <library made of tests/unit.c> <folder of the build> [log]   log: a program made with LOG=1, and only its log (flow_log.h)"""
import ctypes
import json
import os
import struct
import sys
import zlib
from pathlib import Path

SD16 = Path(__file__).resolve().parents[5] / 'behringer-sd16/aoip'
sys.dont_write_bytecode = True
os.environ.setdefault('BOX', 's32')
sys.path.insert(0, str(SD16 / 'tests'))
import test_two_ports as ports  # noqa: E402
import compare  # noqa: E402

R_NETWORK, R_CLKCTL, PHY = 0x30, 0x44, 0x10
ONE, JOIN, CLEAR, RING, STORM, HEARD = 1, 2, 4, 0x10, 0x20, 0x300
SWITCHED, REDUNDANT = 0, 1
COPY, KEPT = 4096, 8192
QUESTION = b'\x88\xb5'


class Box(ports.Two):
    """Notes what the program does with the switch of the gateware, and its question to the networks (s32_chain.c): `asked` has the time of each, and 1 for one at the closed socket, 0 for the others."""
    def __init__(self, *a, **k):
        self.network, self.asked = [], []
        super().__init__(*a, **k)

    def look(self):
        for _, v, f in self.units.wrote:
            if f and f[12:14] == QUESTION:
                assert f[:6] == b'\xff' * 6 and f[6:12] == self.mac and len(f) == 60, f.hex()
                self.asked.append((self.ms, v >> 16))
        self.units.wrote = [n for n in self.units.wrote if not n[2] or n[2][12:14] != QUESTION]
        self.network += [(self.ms, a, v) for a, v, f in self.units.wrote if f is None and a in (R_NETWORK, R_CLKCTL)]
        super().look()

    def choose(self, two, one=1, interface=0):
        self.tell(0x13, struct.pack('>IHH', interface, one, two))

    def restart(self):
        self.tell(0x90, struct.pack('>2H', 1, 0))


def started(build, link=3, before=1, **k):
    w = Box(compare.Units(build), seed=1, link=before, **k)
    w.run(3000, 5)
    w.link = link
    w.run(20000, 5)
    return w


def record(w, kind, asks):
    first = len(w.sent)
    w.tell(asks, bytes(8))
    w.run(300)
    return next(f[42:] for f in w.sent[first:] if f[36:38] == b'\x21\xfe' and f[68:70] == struct.pack('>H', kind))


def flags(w):
    """How many interfaces there are, and the 16 bits behind them: 1 redundant now, 2 redundant after the next start."""
    d = record(w, 0x11, 0x13)
    n = struct.unpack('>H', d[32:34])[0]
    assert n in (1, 2), d[28:48].hex()
    at = 40 + 28 * n - 4
    size, pointer, value = struct.unpack('>3H', d[at:at + 6])
    assert size == 24 and 24 + pointer == at + 8, d.hex()           # the place of what waits for a restart, counted from byte 24
    return n, value


def asks_around(w, joined):
    """The last thing before the sockets are joined is a question out of each of them, with time for the way back, and the first thing behind it is another one."""
    before, behind = [x for x in w.asked if x[0] < joined][-2:], [ms for ms, _ in w.asked if ms >= joined]
    assert {c for _, c in before} == {0, 1} and all(15 <= joined - ms <= 100 for ms, _ in before), (joined, before)
    assert behind and behind[0] - joined <= 5, (joined, behind[:2])


def test_choice(build):
    w = started(build)
    assert b'\0\0\x70\x4b' in record(w, 0x60, 0x61)[:80], 'the ability to choose'
    assert flags(w) == (2, 3) and w.state(46000)['chain'] == 0
    assert not any(v & ONE for _, a, v in w.network if a == R_NETWORK), 'two networks'
    d = record(w, 0x20, 0x21)                                       # the clock on both networks, as a WING with two lays it out: port, PTPv1, multicast, network 2 or 3; at the end interface 0 and 1
    of = [d[24 + 0x6c + 16 * k:][:16] for k in range(2)]
    assert [(p[3], p[4:8].hex(), p[11]) for p in of] == [(1, '01020100', 2), (2, '01020100', 3)] and d[-8:] == bytes((0, 1, 0, 0, 0, 1, 0, 1)), d.hex()
    w.network = []
    w.choose(2), w.choose(SWITCHED, one=0), w.choose(SWITCHED, interface=1), w.run(5000)
    assert flags(w) == (2, 3), 'what is not this order'
    w.choose(SWITCHED), w.run(20000)
    assert flags(w) == (2, 1) and not w.network, 'said at once, and nothing happens before the restart'
    w.choose(REDUNDANT), w.run(1000)
    assert flags(w) == (2, 3)
    w.restart(), w.run(5000)
    assert not w.network and flags(w) == (2, 3), 'a restart without another choice is one of the network part alone'

    # One network. The gateware says nothing of the other side yet: a switch that holds new ports back.
    w.units.set(R_NETWORK, 0)
    w.choose(SWITCHED), w.restart(), w.run(3000)
    first = [(a, v) for _, a, v in w.network][:3]
    assert first[0][0] == R_CLKCTL and not first[0][1] & PHY and first[1] == (R_NETWORK, ONE) and first[2][1] & PHY, (first, 'the PHYs are in reset meanwhile')
    began = w.ms
    w.quiet()
    w.asked = []
    w.run(20000)
    assert flags(w) == (1, 0) and w.state(46010)['chain'] == 2 and w.state(46011)['closed'] == 2
    closed = sum(c for _, c in w.asked)
    assert not w.frames[1] and 35 <= closed <= 45 and 35 <= len(w.asked) - closed <= 45, (w.asked, 'both sockets are asked twice a second, and nothing else leaves for the closed one')
    joined = lambda: [ms for ms, a, v in w.network if a == R_NETWORK and v & JOIN]
    assert not joined(), 'nobody was heard'
    own = zlib.crc32(w.mac) % 4096                                 # the time that this box adds, out of its address
    w.run(30000)
    assert joined() and 36500 < joined()[0] - began - own < 41000 and w.state(46012)['chain'] == 3, 'half a minute and more'
    asks_around(w, joined()[0])
    w.quiet(), w.asked.clear(), w.run(10000)
    assert not w.frames[1] and not any(c for _, c in w.asked) and 75 <= len(w.asked) <= 101, (len(w.asked), 'joined, the question goes on')
    assert all(b - a <= 200 for (a, _, _), (b, _, _) in zip(w.network, w.network[1:]) if a > began), 'the sign of life for the gateware'
    # A frame of ours has come back: apart, and it stays so for as long as no cable moves.
    for danger, state in (STORM, 5), (RING, 4):
        w.units.set(R_NETWORK, danger), w.run(300)
        w.network = []
        w.run(600000, 5)
        assert not joined() and len({v & CLEAR for _, a, v in w.network if a == R_NETWORK}) == 1 and w.state(46020 + state)['chain'] == state, 'neither tried again nor forgotten by the program'
    assert w.state(46013)['chain'] == 4 and w.state(46014)['nets'][0] == 2, 'the network goes on over the other socket'
    w.link = 1
    w.run(2000)
    assert w.state(46015)['chain'] == 1 and not joined()
    for side in 0x100, 0x200:                                       # somebody at one of them alone: the other one may hang on a switch with spanning tree, so it is waited for as if nobody was there
        w.link, again = 3, w.ms
        w.run(50), w.units.set(R_NETWORK, side)
        w.network = []
        w.run(39000 + own)
        assert not joined(), (joined()[0] - again, own, 'one side is silent')
        w.run(3000)
        assert 40000 <= joined()[0] - again - own < 41000, (joined()[0] - again, own)
        w.link = 1
        w.run(2000)
        w.network = []
    w.link, again = 3, w.ms
    w.run(50), w.units.set(R_NETWORK, HEARD), w.asked.clear()
    w.run(8000)
    assert 3000 <= joined()[0] - again - own < 3600 and w.state(46016)['chain'] == 3, (joined()[0] - again, own, 'somebody was heard at both: 3 s and its own time')
    asks_around(w, joined()[0])
    # And back to two networks, with everything that belongs to them.
    w.choose(REDUNDANT), w.run(300)
    assert flags(w) == (1, 2)
    w.leader = ports.STAGE_MAC, 0, 100                              # somebody is in both
    w.restart(), w.quiet(), w.run(40000)
    assert flags(w) == (2, 3) and w.state(46017)['chain'] == 0 and w.state(46018)['nets'] == [2, 2] and ports.speaks_of_two(w), w.state(46019)
    print('networks: a choice is said at once and in force with the restart; joined after 40 s, also when one side was heard, or 3 s when both were, and up to 4 s more, another time in each box; a ring stays closed until a cable moves; and back')


def flash(w):
    f = w.units.programs[0].library.unit_store
    f.restype = ctypes.POINTER(ctypes.c_uint8 * KEPT)
    return bytes(f().contents)


def numbers(d):
    return [struct.unpack('<I', d[k + 12:k + 16])[0] if d[k:k + 4] == b'SAV1' else None for k in (0, COPY)]


def from_flash(build, d, **k):
    p = Path(build) / 'store.bin'
    p.write_bytes(d)
    os.environ['S32_STORE'] = str(p)
    try:
        w = started(build, **k)
    finally:
        del os.environ['S32_STORE']
    return w


def test_kept(build):
    w = ports_with_audio(build)
    w.labels(0x2013, 6, (1, 'Kick'), (32, 'Last')), w.labels(0x3001, 4, (16, 'Right'))
    w.ask(0x1001, b'Stagebox\0')
    w.web(b'PUT /gain/1/33', 46100), w.web(b'PUT /out/2/18', 46101)
    w.choose(SWITCHED)
    before = flash(w)
    w.run(5000)
    assert flash(w) == before, 'not at once'
    w.quiet()
    w.run(12000)
    one = flash(w)
    assert not w.mutes and all(v & 3 == 3 for _, v in w.controls), 'the audio goes on while the flash is written'
    assert one != before and w.state(46102)['kept'] == 0
    w.run(60000)
    assert flash(w) == one, 'only when something changes'
    w.choose(REDUNDANT), w.web(b'PUT /gain/1/34', 46103)
    w.run(14000)
    two = flash(w)
    newer = max((0, 1), key=lambda k: numbers(two)[k] or 0)
    spoilt = bytearray(two)
    spoilt[COPY * newer + 1500] ^= 1
    for d, gain, both in ((two, 34, True), (bytes(spoilt), 33, False)):
        w = from_flash(build, d, before=1 if both else 3)
        s = w.state(46110)
        assert (s['chain'] == 0) == both and flags(w) == ((2, 3) if both else (1, 0)), s
        assert s['p48'] == [0] * 32 and s['gain'][0] == gain and s['ref'][:3] == [24, 18, 24]
        said = b''.join(f for _, f in w.frames[0])
        assert b'Stagebox' in said and b'Kick@' in said and b'Last@' in said
        w.leader = ports.STAGE_MAC, 0, 100
        w.channels['01'] = ports.FORM[:-1] + ['nred=1', 'at2']
        w.run(45000)
        s = w.state(46111)
        assert s['state'][0] == 3 and s['state'][1] == 0 and s['clock'] == 1 and all(w.levels.values()), (s, 'the output plays again, and nobody has patched it')
        assert json.loads(w.web(b'GET /d', 46112).partition(b'\r\n\r\n')[2])['from'][0] == '01@STAGE'
        if d == two:
            assert flash(w) == d, 'nothing to write'
    assert w.web(b'GET /l', 46116)[9:12] == b'404', 'no log in a release'
    # Cleared on the page: not without the confirmation.
    assert w.web(b'PUT /forget', 46113)[9:12] == b'428'
    assert w.web(b'PUT /forget?confirm=yes', 46114)[9:12] == b'200'
    w.run(30000)
    s = w.state(46115)
    assert flash(w) == b'\xff' * KEPT and s['state'][0] == 0 and s['gain'][0] == 0 and s['ref'][1] == 24 and flags(w) == (2, 3) and s['kept'] == 0, s
    print('kept: subscriptions, names, gain and the choice are there after power-off and the audio plays again, 48 V is off; a damaged copy leaves the older one; cleared on the page')


def ports_with_audio(build):
    """As with_audio() there, with a Box."""
    two, ports.Two = ports.Two, Box
    try:
        return ports.with_audio(build)
    finally:
        ports.Two = two


def test_log(build):
    """The log has the request for the flow and its answer, and signs of life of a receiver only when they are late."""
    w = ports_with_audio(build)
    d = w.web(b'GET /l', 46200).partition(b'\r\n\r\n')[2]
    count, now = struct.unpack('<II', d[:8])
    at, seen = 8, []
    while at < len(d):
        size, flag, port, ms, length = struct.unpack('<BBHIH', d[at:at + 10])
        assert size >= 12 and ms <= now, d[at:at + 12].hex()
        seen.append((flag & 1, port, d[at + 12:at + size]))
        at += size
    assert at == len(d) and count >= len(seen) > 2
    assert any(sent and port == 14592 and data[6:8] == b'\1\0' for sent, port, data in seen) and any(not sent and port == 14592 for sent, port, data in seen), seen
    print('log: %d records, the request for a flow and its answer among them' % len(seen))


def main():
    os.environ.pop('S32_STORE', None)
    compare.load(sys.argv[1])
    if sys.argv[3:] == ['log']:
        test_log(sys.argv[2])
        return
    test_choice(sys.argv[2]), test_kept(sys.argv[2])


if __name__ == '__main__':
    main()
