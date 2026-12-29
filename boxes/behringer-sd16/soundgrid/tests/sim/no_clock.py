# Copyright (c) 2026 Rieger Gergő and the OpenStagebox contributors
"""Scenario `no-clock` of test_top.py: the audio PLL gives no clock at all, as a unit with a dead one, or whose controller does not set it up. To the network such a unit looks healthy: it answers, is the clock
master and sends its audio packets on time. The controller is told, and with that the outputs are muted and the port lamps are off. LV1 is told by the one field that carries nothing it works with, the
temperature: 0.0, on a board that has to say so (BOX_SAYS_NO_CLOCK), else the length of the preamp chain as ever."""
import os
import struct

from box import INPUTS
from markers import PAUSE
from sg_frames import C1, SERV, SG, announce_us, cfg_body, hdr, micro

DEFINES = '-DSEL_POS=0 -DTAIL_NS=3000000 -DNO_PREAMPS=1 -DPLL_DEAD'
TOKEN, ASKED = 0x61616161, 0x42
SAYS = 'BOX_SAYS_NO_CLOCK=1' in os.environ.get('BOARD_FWDEFS', '')


def frames(mac):
    def req(svc, op, body, cookie):
        return mac + C1 + SG + hdr(svc, 0x64 + svc, op, 0x02, cookie) + body
    ask = micro(6)
    return [announce_us(mac),
            ('set_config', req(1, 0x1e, cfg_body(TOKEN, [(SERV, 0, 4, list(range(8)))], []), 2), True),
            ('activate_config', req(1, 0x1c, struct.pack('<IH', TOKEN, 0), 3), True),
            ('pause', PAUSE, 400),
            ('power supply and temperature', req(2, 0x16, struct.pack('<IHH', 0x45, len(ask), 1) + ask, ASKED), True)]


def check(d, mac):
    """What went out, and register 0x0F as the controller read it last."""
    sent = [bytes.fromhex(line)[:-4] for line in open(os.path.join(d, 'tx.txt')).read().split()]
    audio = [f for f in sent if f[12:14] == SG and f[20:25] == b'\x01\x00\x01\x00\x00']
    told = [f[48 + 3] for f in sent if f[24:26] == b'\x16\x82' and struct.unpack_from('<Q', f, 28)[0] == ASKED]
    status = int(open(os.path.join(d, 'r0f.txt')).read(), 16)
    want = [0 if SAYS else 72 if INPUTS == 8 else 144]
    errors = []
    for name, ok in (('%d audio packets leave all the same' % len(audio), len(audio) > 50),
                     ('LV1 reads %s tenths of a degree' % told, told == want),
                     ('the controller hears that the converters do not run', status >> 31 == 0)):
        print('  %-14s %-62s %s' % ('no-clock', name, 'right' if ok else 'WRONG'))
        errors += [] if ok else ['no-clock: ' + name]
    return errors
