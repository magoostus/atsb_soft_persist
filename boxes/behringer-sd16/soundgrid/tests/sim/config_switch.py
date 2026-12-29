# Copyright (c) 2026 Norman Alié and the OpenStagebox contributors
# SD16 port: Rieger Gergő
"""Scenario `config-switch` of test_top.py (github.com/normanalie/OpenStagebox/issues/5), and when each frame of a scenario with audio leaves."""
import struct

import recorder
from box import WIDE
from markers import PAUSE
from sg_frames import C1, FPP, PC, SERV, SG, TAG, announce_us, cfg_body, hdr, sync_requests

TA, TB = 0x11110001, 0x22220002

# Destination -> (remote stream, channels) for each configuration: same links, new token, other stream numbers and
# other channels, as LV1 does when the network buffer of the server changes.
SWITCH_CFG = {
    TA: {SERV: (1, list(range(16))), PC: (3, [0, 1])},
    TB: {SERV: (4, [0, 1, 2, 3]), PC: (6, [2, 3])},
}


def switch_frames(mac):
    def req(svc, op, body, cookie):
        return mac + C1 + SG + hdr(svc, 0x64 + svc, op, 0x02, cookie) + body

    def cfg(token, cookie):
        c = SWITCH_CFG[token]
        txs = [(SERV, 0) + c[SERV], (PC, 1) + c[PC]]
        return req(1, 0x1e, cfg_body(token, [(d, i, st, ch) for d, i, st, ch in txs], [(SERV, 2, [(0xF00, 0), (0xF01, 1)])]), cookie)
    return [
        announce_us(mac),
        ('set_config A', cfg(TA, 2), True),
        ('activate_config A', req(1, 0x1c, struct.pack('<IH', TA, 0), 3), True),
        ('pause', PAUSE, 50),
    ] + sync_requests(mac) + [
        ('pause', PAUSE, 200),
        ('set_config B, A running', cfg(TB, 4), True),
        ('activate_config B', req(1, 0x1c, struct.pack('<IH', TB, 0), 5), True),
        ('pause', PAUSE, 250),
    ]


def check_stamps(sc, frames, stamps, mac):
    """Word 0 of the beacons and t3 of the synchronisation replies: master counter when the frame leaves (written by
    eth_txq at the start of the preamble, taken by the bench at the delimiter, 0.64 us later).
    An audio packet leaves once its last sample is taken, and before the next one of its stream is due. Only the audio of a recorder beside
    the server, which is sent last, may wait for that one too: the transmit buffer keeps it for 96 samples at least. With 32 inputs so may its clock packet, which has none."""
    errors, res, late = [], {'beacon': [], 'op 3': []}, []
    for f, mt in zip(frames, stamps):
        if f[6:12] != mac:
            continue
        if f[12:14] == SG and f[20:25] == b'\x01\x00\x01\x00\x00':
            date, fpp = struct.unpack_from('<IH', f, 40)
            late.append((((mt - date) & 0xffffffff) - (fpp - 1), 2 * fpp if f[:6] == recorder.REC and (len(f) > 64 or WIDE) else fpp))
        elif f[12:16] == TAG and f[16:18] == SG and f[18 + 10] == 0x01 and f[18 + 6] == 9:
            res['beacon'].append((struct.unpack_from('<I', f, 40)[0], mt))
        elif f[12:14] == SG and f[14 + 10] == 0x03 and f[14 + 6] == 9:
            res['op 3'].append((struct.unpack_from('<I', f, 56)[0], mt))
            if f[14 + 14:14 + 22] != struct.pack('<Q', 0x100 + len(res['op 3']) - 1):
                errors.append('op 3: cookie of the request not sent back')
    for k, v in res.items():
        ok = bool(v) and all((mt - w) & 0xffffffff <= 1 for w, mt in v)
        print('  %-14s %-62s %s' % (sc, 'time stamp at the departure: %s (%d frames)' % (k, len(v)),
                                    'right' if ok else 'WRONG %s' % [('%08x' % w, '%08x' % m) for w, m in v][:4]))
        if not ok:
            errors.append('time stamp at the departure: ' + k)
    ok = bool(late) and all(0 <= x < fpp for x, fpp in late)
    print('  %-14s %-62s %s' % (sc, 'audio packets: on the wire %d to %d samples after the last one' % (min(late, default=(0,))[0], max(late, default=(0,))[0]),
                                'right' if ok else 'WRONG'))
    if not ok:
        errors.append('audio packets leave late')
    return errors


def check_switch(got, mac):
    """Audio packets of each stream around the two switches."""
    errors, acts, audio = [], {}, {}
    for f in got:
        p = f[14:]
        if f[12:14] != SG or len(p) < 30:
            continue
        if f[6:12] == mac and p[10] == 0x1c and p[11] & 0x80:
            acts[struct.unpack_from('<Q', p, 14)[0]] = struct.unpack_from('<I', p, 26)[0]
        elif p[6:8] == b'\x01\x00' and p[8:10] == b'\x01\x00' and p[10] == 0 and len(f) >= 48:
            tok, date = struct.unpack_from('<II', f, 28)[0], struct.unpack_from('<I', f, 40)[0]
            fpp, stream = struct.unpack_from('<HH', f, 44)
            audio.setdefault(f[:6], []).append((tok, date, fpp, stream, (len(f) - 48) // (4 * FPP)))
    if 3 not in acts or 5 not in acts:
        return ['answers to activate_config missing (%s)' % sorted(acts)]
    at = {TA: acts[3], TB: acts[5]}
    print('  switch dates: A %08x, B %08x' % (at[TA], at[TB]))
    for dst, name in ((SERV, 'stream 0 (server)'), (PC, 'stream 1 (PC)')):
        pk = audio.get(dst, [])
        res = []
        a = [x for x in pk if x[0] == TA]
        b = [x for x in pk if x[0] == TB]
        other = [x for x in pk if x[0] not in (TA, TB)]
        res.append(('A: first packet dated at its switch', a and a[0][1] == at[TA], a and '%08x' % a[0][1]))
        res.append(('A: no gap up to the switch to B (set_config B included)',
                    a and all(y[1] - x[1] == FPP for x, y in zip(a, a[1:])) and a[-1][1] == at[TB] - FPP,
                    a and '%d packets, last %08x' % (len(a), a[-1][1])))
        res.append(('B: first packet dated exactly at the switch', b and b[0][1] == at[TB], b and '%08x' % b[0][1]))
        res.append(('B: no packet before its date, no A after it', b and all(x[1] >= at[TB] for x in b)
                    and pk.index(b[0]) == len(a) and not other, ''))
        res.append(('B: packets follow each other, no gap', len(b) >= 20 and all(y[1] - x[1] == FPP for x, y in zip(b, b[1:])),
                    '%d packets' % len(b)))
        st, ch = SWITCH_CFG[TB][dst]
        res.append(('B: header (remote stream, size, channels)', b and all(x[2:] == (FPP, st, len(ch)) for x in b),
                    b and b[0][2:]))
        for n, ok, detail in res:
            print('  %-14s %-62s %s' % (name, n, 'right' if ok else 'WRONG %s' % (detail,)))
            if not ok:
                errors.append('%s: %s' % (name, n))
    return errors
