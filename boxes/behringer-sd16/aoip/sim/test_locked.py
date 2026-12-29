#!/usr/bin/env python3
# Copyright (c) 2026 Rieger Gergő and the OpenStagebox contributors
"""The unit on a board with locks, on the simulated unit with its firmware (tb_top.v with SYSTEM, as test_system.py uses it): the program is built with the settings of the board,
BOX_RATES 2 and for most BOX_PREAMPS_OFF 1, the gateware with NO_PREAMPS 1 or as that board has it (test-box-locked of boxes/shared/lattice and xilinx).

usage: test_locked.py <folder of the bench>

Audio goes both ways at 48 kHz. Gain and 48 V asked for over the web, the confirmed 48 V too, and 96 kHz asked for by a controller change nothing: the requests are refused, no message to the original
controller asks for a gain step or 48 V, and the outputs of the preamp chain are never enabled, although the controller sends a word with every 48 V at the start.
A board that does not lock the preamps (BOARD_FWDEFS without BOX_PREAMPS_OFF, a DL32) gets the gain and the 48 V of one input, and the lock of the rates is the same."""
import os
import struct
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / 'tests'))
import outputs_played as heard  # noqa: E402
from box import INPUTS, NAME, OUTPUTS  # noqa: E402
from controller import MS, PATCH, play, put, subscription, tell, wait  # noqa: E402
from cosim import Browser, Sim, nb  # noqa: E402
from peers import HOST_PORT, RATE, STAGE, Peers  # noqa: E402
from system_checks import STACK, check_controller, check_played, check_sent, mail, writes  # noqa: E402

PREAMPS = 'BOX_PREAMPS_OFF=1' not in os.environ.get('BOARD_FWDEFS', '')


def main():
    folder = Path(sys.argv[1])
    sim = Sim(folder)
    net, web = Peers(sim), Browser(sim)
    wait(sim, 'ask for an address and take it', lambda: net.leased, 15 * MS)
    wait(sim, 'lead the clock', lambda: len(net.clock) >= 2, 50 * MS)
    net.wants([1, 2, INPUTS])
    order = subscription([(out, '%02d' % channel, STAGE) for out, channel in PATCH.items()])
    sim.send(nb.udp(HOST_PORT, 4440, struct.pack('>5H', 0x2809, 10 + len(order), 0x77, 0x3010, 0) + order))

    # ---- everything that would switch a preamp, as test_system.py asks for it, and the rate that the board does not have
    asked_48 = None
    # Where they are switched, the last input stays without 48 V: it would be silent, and its samples are looked at.
    for i, line in enumerate((b'PUT /gain/3/5', b'PUT /48v/1/on?confirm=yes', b'PUT /48v/%d/on?confirm=yes' % INPUTS)[:2 if PREAMPS else 3]):
        before = sim.now
        code, body = put(web, line, 1031 + i)
        if PREAMPS:
            assert code == 200, (line, code, body)
            asked_48 = asked_48 or i == 1 and before
        else:
            assert code == 423, (line, code, body)           # locked: the page says so
    tell(sim, 0x81, struct.pack('>II', 1, 96000))

    tied = play(sim, net)
    wait(sim, 'go on', lambda: sim.now > tied + 30 * MS, 40 * MS)
    code, s = put(web, b'PUT /identify', 1041)
    on, steps = ([1] + [0] * (INPUTS - 1), [0, 0, 5] + [0] * (INPUTS - 3)) if PREAMPS else ([0] * INPUTS, [0] * INPUTS)
    assert code == 200 and (s['p48'], s['gain'], s['rate']) == (on, steps, RATE), (code, s)
    off = sim.now
    if PREAMPS:
        code, s = put(web, b'PUT /48v/1/off', 1043)
        assert code == 200 and not any(s['p48']), (code, s)
        sim.until(sim.now + 4 * MS)
    sim.end()

    # ---- what came of it
    assert [v for t, v in writes(folder, 28)] == [1], 'the rate has changed'
    least, most, dumb = check_sent(net, net.audio, RATE, asked_48)
    played = heard.analogue(folder) + heard.digital(folder)[0]
    assert all(heard.silent(played[out - 1], 0, sim.now) for out in range(1, OUTPUTS + 1) if out not in PATCH), 'an output that nobody patched plays'
    waited, delay = check_played(net, played, dict(rate=RATE, fed=net.fed, flow=net.flow, begin=0), sim.now, RATE // 1000, NAME + '-' + net.mac[3:].hex())
    messages = mail(folder)
    if PREAMPS:
        first, last = messages[0][1], messages[-1][1]        # what the page calls 0 is the lowest step of the controller but one
        assert last[2] > first[2] and last[:2] + last[3:] == first[:2] + first[3:] and {tuple(m[2]) for m in messages} == {(), (1,)}, messages
        check_controller(folder, asked_48, off)
    else:
        assert messages and all(steps == [0] * INPUTS and not on for _, steps, on in messages), messages
    stack, driven, early, dropped, _ = map(int, open(folder / 'end.txt').read().split())
    assert stack <= STACK and (driven, early, dropped) == (int(PREAMPS), 0, 0), (stack, driven, early, dropped)
    print('OK board with locks: %.0f ms at 48 kHz, %d packets sent, outputs %s play %.1f samples after their date; %s, %d bytes of stack'
          % (sim.now / MS, len(net.audio), ', '.join(map(str, PATCH)), delay, ('96 kHz asked for and refused, gain and 48 V reach the controller in %d messages' if PREAMPS else
             'gain, 48 V and 96 kHz asked for and nothing of it in %d messages, preamps never enabled') % len(messages), stack))


if __name__ == '__main__':
    main()
