# Copyright (c) 2026 Norman Alié and the OpenStagebox contributors
# SD16 port: Rieger Gergő
"""Scenario `restart` of test_top.py: the processor alone starts again while audio is sent."""
import os

from config_switch import switch_frames
from markers import PAUSE, SERVER
from sg_frames import SG, sync_requests


def restart_frames(mac):
    return switch_frames(mac)[:3] + [('pause', PAUSE, 300)] + sync_requests(mac) + [('processor starts again', SERVER, 3), ('pause', PAUSE, 200)]


def check_restart(got, mac):
    return []                            # by the number of the frame: check_silent_restart()


def check_silent_restart(d, got):
    """No audio packet begins after the restart: the 48 V goes off at that moment, and the program cannot mute an input yet."""
    sent, _ = [int(x) for x in open(os.path.join(d, 'restart.txt')).read().split()]
    audio = [i for i, f in enumerate(got) if f[12:14] == SG and f[20:25] == b'\x01\x00\x01\x00\x00']
    before, after = [i for i in audio if i <= sent], [i for i in audio if i > sent]      # `sent`: the one that was leaving
    ok = len(before) > 50 and not after
    print('  %-14s %-62s %s' % ('restart', '%d audio packets before the restart, %d begun after it' % (len(before), len(after)), 'right' if ok else 'WRONG'))
    return [] if ok else ['restart: audio goes on']
