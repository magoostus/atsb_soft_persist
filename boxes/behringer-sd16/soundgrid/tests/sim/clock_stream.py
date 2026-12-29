# Copyright (c) 2026 Norman Alié and the OpenStagebox contributors
# SD16 port: Rieger Gergő
"""Scenario `clock-stream` of test_top.py (github.com/normanalie/OpenStagebox/issues/17)."""
import struct

import rates
from config_switch import TA, TB
from markers import PAUSE
from sg_frames import C1, FPP, SERV, SG, TAG, announce_us, cfg_body, hdr, sync_requests

# ---------------------------------------------------------------- scenario clock-stream (github.com/normanalie/OpenStagebox/issues/17)
# What LV1 sends a clock master: with nothing patched, one transmit stream to the server with no channel;
# then a patch (16 inputs to the server, 2 outputs from it); then the patch removed, which brings back the
# first configuration with its token. (token, cookie of set_config, cookie of activate_config, streams)
CLOCK_STEPS = [
    (TA, 2, 3, [(SERV, 0, 1, [])], []),
    (TB, 4, 5, [(SERV, 0, 4, list(range(16)))], [(SERV, 2, [(0xF00, 0), (0xF01, 1)])]),
    (TA, 6, 7, [(SERV, 0, 1, [])], []),
]


def clock_frames(mac):
    def req(svc, op, body, cookie):
        return mac + C1 + SG + hdr(svc, 0x64 + svc, op, 0x02, cookie) + body

    def step(token, c_cfg, c_act, txs, rxs):
        return [('set_config %08x' % token, req(1, 0x1e, cfg_body(token, txs, rxs), c_cfg), True),
                ('activate_config %08x' % token, req(1, 0x1c, struct.pack('<IH', token, 0), c_act), True)]
    # Each pause outlasts the activation lead of the test firmware (at most 1023 samples, 21.3 ms). The slave
    # asks while the clock stream runs; the last pause reaches the second beacon, 100 ms after the first.
    return [announce_us(mac)] + step(*CLOCK_STEPS[0]) + [('pause', PAUSE, 250)] + sync_requests(mac) + \
        step(*CLOCK_STEPS[1]) + [('pause', PAUSE, 250)] + step(*CLOCK_STEPS[2]) + [('pause', PAUSE, 480)]


def check_clock(got, mac):
    """Replies to set_config and activate_config, every packet sent to the server, and the beacons."""
    replies, packets, beacons, res = {}, [], [], []
    for f in got:
        p = f[14:]
        if f[6:12] != mac:
            continue
        if f[12:16] == TAG and f[16:18] == SG and f[18 + 10] == 0x01 and f[18 + 6] == 9:
            beacons.append(struct.unpack_from('<12I', f, 40))
        elif f[12:14] == SG and p[11] & 0x80 and p[10] in (0x1c, 0x1e):
            replies[struct.unpack_from('<Q', p, 14)[0]] = p[22:]
        elif f[:6] == SERV:
            packets.append(f)
    dates = []
    for token, c_cfg, c_act, txs, rxs in CLOCK_STEPS:
        want = struct.pack('<IIIHH', 0, 1, token, len(txs), len(rxs)) + bytes(2 * (len(txs) + len(rxs)))
        r = replies.get(c_cfg, b'')
        res.append(('set_config %08x: every stream accepted (result 0, not 0x27)' % token, r[:len(want)] == want, r[:len(want)].hex()))
        r = replies.get(c_act, b'\xff' * 8)
        res.append(('activate_config %08x: accepted, date returned' % token, r[:4] == bytes(4), r[:8].hex()))
        dates.append(struct.unpack_from('<I', r, 4)[0])
    print('  switch dates: %s' % ', '.join('%08x' % d for d in dates))

    def expected(date):
        """The packet dated `date`: header only for the clock stream, padded with zeros to 60 bytes; else a header and
        room for the samples, which right() looks at."""
        token, _, _, txs, _ = CLOCK_STEPS[sum(date >= d for d in dates) - 1]
        _, _, stream, chans = txs[0]
        return SERV + mac + SG + bytes.fromhex('0105030001100100010000000000') + struct.pack('<I', token) + bytes(8) + \
            struct.pack('<IHH', date, FPP, stream) + bytes(4 * FPP * len(chans) or 12)

    def right(f, want):
        """Same packet, and each channel carries its own input: the models of the ADCs number the samples. Those above the inputs of the box (SD8: 9 to 16) are silent."""
        if len(want) == 60 or f[:48] != want[:48] or len(f) != len(want):
            return f == want
        v = [round(x * (1 << 23)) & 0xffffff for x in struct.unpack('<%df' % ((len(f) - 48) // 4), f[48:])]
        return all(x == (i // FPP << rates.TAG | (v[0] + i % FPP) & rates.COUNT if i // FPP < rates.INPUTS else 0) for i, x in enumerate(v))
    bad = [(i, f) for i, f in enumerate(packets) if not right(f, expected(dates[0] + FPP * i))]
    res.append(('first packet to the server dated at the activation', bool(packets) and struct.unpack_from('<I', packets[0], 40)[0] == dates[0],
                packets and packets[0][28:48].hex()))
    res.append(('one packet every %d samples, never a gap, across both switches' % FPP, bool(packets) and not bad,
                bad and 'packet %d: %s' % (bad[0][0], bad[0][1][:60].hex())))
    last = dates[0] + FPP * (len(packets) - 1)
    res.append(('no channel: 60 bytes, header only, zero padding; 16 channels: 1072 bytes',
                not bad and [len(expected(d)) for d in dates] == [60, 1072, 60] and last >= dates[2] + 20 * FPP,
                'last packet %08x' % last))
    # Beacons: the first one leaves when the role is taken, before any configuration runs.
    def running(st):
        return ([0] + [x[0] for x in CLOCK_STEPS])[sum((st - d) & 0x80000000 == 0 for d in dates)]
    res.append(('beacons: 10 per second, rate, running token', len(beacons) >= 2
                and all(abs(b[0] - a[0] - 4800) <= 96 for a, b in zip(beacons, beacons[1:]))
                and all(b[4] == 48000 and b[7] == running(b[0]) for b in beacons)
                and beacons[0][7] == 0 and beacons[-1][7] == TA and beacons[-1][8:12] == (0, 1, 0, 1),
                [tuple('%x' % w for w in b) for b in beacons]))
    errors = []
    for n, ok, detail in res:
        print('  %-14s %-62s %s' % ('clock-stream', n, 'right' if ok else 'WRONG %s' % (detail,)))
        if not ok:
            errors.append('clock-stream: ' + n)
    return errors
