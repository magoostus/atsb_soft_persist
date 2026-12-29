# Copyright (c) 2026 Norman Alié and the OpenStagebox contributors
# SD16 port: Rieger Gergő
"""The scenarios of test_top.py: the definitions of the bench, identity and address for each, and the frames that it gets. What each one is for: test_top.py."""
import struct

import aes_lines
import as_built
import no_clock
import patch
import ports
import rates
import recorder
import resume
import role
import sd16_status
import web
from box import GAIN, IDENT, INPUTS, WIDE
from clock_stream import check_clock, clock_frames
from config_switch import TA, check_switch, switch_frames
from markers import GRID, PAUSE, SERVER
from restart import check_restart, restart_frames
from sg_frames import BCAST, C1, DNA, M, SERV, SG, TAG, announce_us, cfg_body, dna_mac, hdr, micro, pairs, sync_requests

SCENARIOS = {
    'ionic': ('-DSEL_POS=0', 'IONIC', 0x3b),
    'locked': ('-DSEL_POS=0 -DNO_PREAMPS=1', 'IONIC', 0x3b),
    'late-safe': ('-DSEL_POS=2 -DPOS_LATE_NS=6000000 -DBOOT_NS=9000000', 'IONIC', 0x3b),
    'late-1-8': ('-DSEL_POS=0 -DPOS_LATE_NS=6000000 -DBOOT_NS=9000000', 'IONIC', 0x3b),
    'late-9-16': ('-DSEL_POS=1 -DPOS_LATE_NS=6000000 -DBOOT_NS=9000000', 'IONIC', 0x3b),
    'moved-safe': ('-DSEL_POS=0 -DSEL_LATE=2 -DSEL_BACK=0', 'IONIC', 0x3b),
    'bumped': ('-DSEL_POS=0 -DSEL_LATE=2 -DSEL_BACK=0 -DLOCKW=18', 'IONIC', 0x3b),
    'switch-safe': ('-DSEL_POS=2 -DSEL_LATE=1', 'IONIC', 0x3a),
    'controller-silent': ('-DSEL_POS=-1 -DBOOT_NS=8000000 -DTAIL_NS=3000000', None, None),
    'no-dna': ('-DSEL_POS=0 -DSIM_DNA_ABSENT=1 -DTAIL_NS=3000000', None, None),
    'phases': ('-DSEL_POS=0 -DSIM_DNA_ABSENT=1 -DTAIL_NS=3000000 -DPHASES', None, None),
    'hears-nothing': ('-DSEL_POS=0 -DPHY_NS=15 -DTAIL_NS=45000000', 'IONIC', 0x3b),
    'drift': ('-DSEL_POS=0 -DSIM_DNA_ABSENT=1 -DTAIL_NS=%d -DPLL_OFF=1.01' % (15000000 if WIDE else 3000000), None, None),
    'no-clock': (no_clock.DEFINES, 'IONIC', 0x3b),
    'config-switch': ('-DSEL_POS=0 -DTAIL_NS=3000000', 'IONIC', 0x3b),
    'clock-stream': ('-DSEL_POS=0 -DTAIL_NS=3000000', 'IONIC', 0x3b),
    'restart': ('-DSEL_POS=0 -DTAIL_NS=3000000', 'IONIC', 0x3b),
    'role': ('-DSEL_POS=0 -DTAIL_NS=3000000', 'IONIC', 0x3b),
    'web': ('-DSEL_POS=0 -DTAIL_NS=3000000', 'IONIC', 0x3b),
    'web-far': ('-DSEL_POS=0', 'IONIC', 0x3b),
    'setup': ('-DSEL_POS=1', 'IONIC', 0x3b),
    'ionic-9-16': ('-DSEL_POS=1', 'IONIC', 0x3b),
    'resume': ('-DSEL_POS=0 -DTAIL_NS=3000000 -DSERVER', 'IONIC', 0x3b),
    'aes': ('-DSEL_POS=0 -DTAIL_NS=3000000 -DSERVER -DSRV0=10 -DSRV1=2', 'IONIC', 0x3b),
    'recorder': ('-DSEL_POS=0 -DTAIL_NS=3000000 -DSERVER', 'IONIC', 0x3b),
    'patch': ('-DSEL_POS=0 -DTAIL_NS=3000000 -DSERVER -DSRV_LATE=%d' % patch.LATE, 'IONIC', 0x3b),
    'as-built': ('-DSEL_POS=0 -DSERVER -DSRV_LATE=%d' % patch.LATE, 'IONIC', 0x3b),
    'rates': ('-DSEL_POS=0 -DTAIL_NS=3000000 -DSERVER -DLOCK_CELLS=24\'hff0804', 'IONIC', 0x3b),
    'rates-short': ('-DSEL_POS=0 -DTAIL_NS=3000000 -DSERVER -DLOCK_CELLS=24\'hff0804', 'IONIC', 0x3b),
}
SCENARIOS.update({sc: (d, 'IONIC', 0x3a if sc == 'ports-safe' else 0x3b) for sc, d in ports.DEFINES.items()})
if WIDE:
    SCENARIOS = {sc: (d + (' -DSRV0=11 -DSRV1=5' if sc in ('rates', 'rates-short', 'patch', 'as-built', 'recorder') else ''), i and IDENT, mb and mb + 2) for sc, (d, i, mb) in SCENARIOS.items()}
MODE = {'switch-safe': 3, 'ports-safe': 3}                  # operating mode (sg.h), 2 otherwise


def output_levels(mac):
    if WIDE:                             # it has none: the level of the clip lamps, which does nothing
        return ('clip lamps', mac + C1 + SG + hdr(2, 0x66, 0x16, 0x02, 26) + struct.pack('<IHH', 59, 8, 1) + pairs(8, 253), True)
    data = micro(3, 1, 0, 1, 1, 1, 1, 1, 0, 1, 1, 1, 1)
    return ('output levels', mac + C1 + SG + hdr(2, 0x66, 0x16, 0x02, 26) + struct.pack('<IHH', 0x45, len(data), 1) + data, True)


def outlast(fl):
    """With 32 inputs a configuration starts 32 ms later (ACTIVATE_LEAD in the Makefile): so much longer is the first long pause after each activate_config."""
    waits = False
    for name, f, r in fl if WIDE else ():
        waits = waits or name.startswith('activate_config')
        longer = waits and f is PAUSE and r >= 50
        waits = waits and not longer
        yield name, f, r + 320 * longer
    if not WIDE:
        yield from fl


def frames(sc, mac=None):
    """(name, frame, reply expected?) for each, and the address of the SD16, `mac` if it is given."""
    _, ident, mb = SCENARIOS[sc]
    mac = mac or dna_mac(mb or 0x3b)
    if sc in ports.DEFINES:
        return list(outlast(ports.frames(sc, PAUSE, switch_frames(mac)[:3], frames('ionic', mac)[0]))), mac
    if sc == 'no-clock':
        return no_clock.frames(mac), mac
    if sc in STREAMING:
        fl = STREAMING[sc][0](mac)
        return fl if sc in ('rates', 'recorder') else list(outlast(fl)), mac             # those two have their own

    def req(svc, op, body=b'', dst=mac, cookie=0):
        return dst + C1 + SG + hdr(svc, 0x64 + svc, op, 0x02, cookie) + body

    if sc == 'hears-nothing':                    # the bench waits 6 ms for an answer: 100 ms of deafness take 16 of them
        return [('discovery %d' % i, BCAST + C1 + SG + hdr(10, 10, 0x02, 0x0a, 8, minor=2), i > 17) for i in range(24)], mac

    def tun(prop, sub, data, cookie):
        return req(2, 0x16, struct.pack('<IHH', prop, len(data), sub) + data, cookie=cookie)

    f = [
        ('presence (broadcast)', req(0, 0x06, dst=BCAST, cookie=1), True),
        ('list of services', req(0, 0x02, cookie=2), True),
        ('firmware version', req(4, 0x01, cookie=3), True),
        ('property 0x0a', req(2, 0x16, struct.pack('<IHH', 0x0a, 0, 0), cookie=4), True),
        ('claim', req(0, 0x05, struct.pack('<I', 1), cookie=5), True),
        ('presence after the claim', req(0, 0x06, dst=BCAST, cookie=6), True),
        ('capabilities', req(1, 0x10, cookie=7), True),
        ('discovery ping', BCAST + C1 + SG + hdr(10, 10, 0x02, 0x0a, 8, minor=2), True),
        ('clock state', req(2, 0x12, cookie=9), True),
        ('frame for another device', req(0, 0x02, dst=mac[:5] + bytes([mac[5] ^ 1]), cookie=10), False),
        ('audio (opcode 0)', BCAST + M + SG + hdr(1, 1, 0x00, 0x00, 11) + bytes(200), False),
    ]
    if ident == 'STAGEGRID':
        f += [('gateway version', tun(60, 1, b'', 20), True),
              ('board information', tun(59, 1, pairs(0x8a, 0, 0, 0, 0), 21), True),
              ('gain channel %d' % (GAIN + 1), tun(59, 1, pairs(1, GAIN, 43), 22), True),               # relays 42.5, trim 0.5
              output_levels(mac),
              ('table of clock sources', tun(60, 6, bytes(28), 27), True),
              ('meters', tun(60, 4, struct.pack('<4I', 32, 8, 16, 12), 28), True),                      # those that are always 0
              ('status record', sd16_status.request(mac, C1, 30), True),
              ('48 V channel %d' % INPUTS, tun(59, 1, pairs(2, INPUTS - 1, 1), 23), True)]
    if ident == 'IONIC':
        f += [('gateway version', tun(0x46, 1, b'', 20), True),
              ('board information', tun(0x45, 1, micro(5), 21), True),
              ('gain channel %d' % (GAIN + 1), tun(0x45, 1, micro(7, GAIN, 46), 22), True),         # 43 dB: relays 42.5, trim 0.5
              output_levels(mac),
              ('HMX', tun(0x45, 1, micro(9, 10, 1), 27), True),
              ('impedance', tun(0x45, 1, micro(10, 10, 1), 28), True),
              ('power supply and temperature', tun(0x45, 1, micro(6), 29), True),
              ('status record', sd16_status.request(mac, C1, 30), True),
              ('48 V channel %d' % INPUTS, tun(0x45, 1, micro(8, INPUTS - 1, 1), 23), True)]
    f += [
        ('firmware update (refused)', req(4, 0x02, bytes(16), cookie=24), True),
        ('collision: our address as source', BCAST + mac + SG + hdr(0, 0x64, 0x06, 0x02, 25), False),
        ('clock master announced', req(2, 0x11, struct.pack('<6sBBII', M, 1, 2, 48000, 1), cookie=12), True),
        ('beacon of the master (802.1Q)', BCAST + M + TAG + SG + hdr(9, 9, 0x01, 0x09, 0, minor=4, ctx=0) +
         struct.pack('<12I', 123456, 0, 0, 0, 48000, 0, 0, 0, 0, 1, 0, 1), False),
    ]
    if sc == 'web-far':                  # words 8 and 9 of the beacon: next configuration and its date
        name, beacon, _ = f.pop()
        f.insert(-1, ('set_config', req(1, 0x1e, cfg_body(TA, [(SERV, 0, 1, [0, 1])], []), cookie=31), True))
        f = web.far(mac, f, (name, beacon[:-16] + struct.pack('<4I', TA, 123456 + 0x60000000, 0, 1), False))
    if sc == 'setup':
        f = web.setup(mac, DNA, f, PAUSE)
    if not ident:                        # not on the network: nothing answers, a few frames are enough
        f = f[:4]
    return f, mac


# Scenarios where audio streams run: their frames, their checks, configurations started (console).
STREAMING = {'config-switch': (switch_frames, check_switch, 2), 'restart': (restart_frames, check_restart, 1), 'clock-stream': (clock_frames, check_clock, 3),
             'role': (lambda mac: role.frames(mac, hdr, cfg_body, announce_us(mac), SERV, C1, PAUSE, sync_requests(mac)), role.check, 1),
             'web': (lambda mac: web.frames(mac, DNA, switch_frames, PAUSE, GRID), check_switch, 2),
             'rates': (lambda mac: rates.frames(mac, hdr, cfg_body, PAUSE, sync_requests(mac), grid=GRID), rates.check_streams, 3),
             'rates-short': (lambda mac: rates.frames(mac, hdr, cfg_body, PAUSE, sync_requests(mac), rates.SHORT, wish=rates.SHORT_WISH, grid=GRID), rates.check_streams, 3),
             'aes': (lambda mac: rates.frames(mac, hdr, cfg_body, PAUSE, sync_requests(mac), aes_lines.STEPS, aes_lines.RX, grid=GRID),
                     lambda got, mac: rates.check_streams(got, mac, aes_lines.STEPS, aes_lines.RX), 4),
             'patch': (lambda mac: patch.frames(mac, hdr, cfg_body, PAUSE, sync_requests(mac)), lambda got, mac: [], 2),       # its streams: config-switch
             'as-built': (as_built.frames, as_built.check, 2),
             'recorder': (lambda mac: rates.frames(mac, hdr, cfg_body, PAUSE, sync_requests(mac), recorder.STEPS, settle=150),
                          lambda got, mac: rates.check_streams(got, mac, recorder.STEPS), 5),
             'resume': (lambda mac: resume.frames(mac, hdr, cfg_body, announce_us(mac), output_levels(mac), sync_requests(mac), PAUSE, SERVER), resume.check, 1)}
