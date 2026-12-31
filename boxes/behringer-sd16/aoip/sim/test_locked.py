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


MC_BOOT = '-DDL32_MC_BOOT' in os.environ.get('BOARD_FWDEFS', '').split()


def check_boot_groups(net, asked_48):
    """No controller created a transmitter. Compare all four packets with
    the modelled converters, allowing input 1 to mute during its 48 V switch."""
    from peers import group_mac
    from system_checks import NUMBER, COUNT
    from test_control import dns_records
    records = [x for d in net.mdns if d[2] & 0x80 for x in dns_records(d)]
    groups = {int(x[1][0]): bytes(map(int, next(t for t in x[5] if t.startswith('a.0='))[4:].split('.')))
              for x in records if x[2] == 16 and '-bund.' in x[1] and x[4]}
    assert set(groups) == {5, 6, 7, 8} and len(set(groups.values())) == 4, groups
    assert not net.audio and {h[30:34] for _, _, h in net.bundle} == set(groups.values())
    for bank in range(4):
        group = groups[8 - bank]
        packets = [p for p in net.bundle if p[2][30:34] == group]
        assert group[:2] == bytes([239, 255]) and len(packets) > 60
        prev = sample = None
        for at, payload, head in packets:
            assert head[:6] == group_mac(group) and len(payload) == 393 and payload[0] == 2
            sec, pos = struct.unpack('>II', payload[1:9])
            date = sec * RATE + pos
            assert pos < RATE and (prev is None or date == prev + 16), (bank, date, prev)
            assert 0 < net.time_then(at) - (date + 15) * 10 ** 9 // RATE < 17 * 10 ** 9 // RATE
            prev = date
            for j in range(9, 393, 24):
                data = [int.from_bytes(payload[i:i+3], 'big') for i in range(j, j+24, 3)]
                number = data[1] & NUMBER
                assert sample is None or number == sample + 1
                sample = number
                start = int(not bank and asked_48 is not None and at > asked_48)
                assert data[start:] == [((bank*8+i) << COUNT) | number for i in range(start, 8)], (bank, date, data)
        print('OK boot group', 8-bank, 'channels', 8*bank+1, 'to', 8*bank+8, 'packets', len(packets))


def main():
    folder = Path(sys.argv[1])
    sim = Sim(folder)
    net, web = Peers(sim), Browser(sim)
    wait(sim, 'ask for an address and take it', lambda: net.leased, 15 * MS)
    wait(sim, 'lead the clock', lambda: len(net.clock) >= 2, 50 * MS)
    if not MC_BOOT:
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
    # Allow the 32 channel announcements and the four bundle records to finish.
    duration = (160 if MC_BOOT else 30) * MS
    wait(sim, 'go on', lambda: sim.now > tied + duration, duration + 10 * MS)
    code, s = put(web, b'PUT /identify', 1041)
    on, steps = ([1] + [0] * (INPUTS - 1), [0, 0, 5] + [0] * (INPUTS - 3)) if PREAMPS else ([0] * INPUTS, [0] * INPUTS)
    assert code == 200 and (s['p48'], s['gain'], s['rate']) == (on, steps, RATE), (code, s)
    if MC_BOOT:
        assert s['ref'] == [21] * 16 and s['label'] == 'PLL8 Up 12'
        assert 0 <= s['uptime_s'] <= sim.now // (1000 * MS)
        assert s['step'] == [1, 1, 3] + [1] * 29
        code, e = put(web, b'GET /e', 1042)
        assert code == 200 and e['v'] == 17 and 'adc13' not in e and 'req_ms' not in e
        assert s['dual'] == 1 and s['latency_us'] == 1000
        assert e['min_us'] == [0]*4 + [1000]*4 and len(e['failure']) == 5, e
        assert len(s['reject']) == len(s['acquire']) == 4
        assert len(s['rx_fpp']) == OUTPUTS
        assert all((0 < fpp <= 64) if state == 3 else fpp == 0 for state, fpp in zip(s['state'], s['rx_fpp'])), s
        assert len(s['rx_samples']) == OUTPUTS and len(e['slots']) == 8
    off = sim.now
    if PREAMPS:
        code, s = put(web, b'PUT /48v/1/off', 1043)
        assert code == 200 and not any(s['p48']), (code, s)
        sim.until(sim.now + 4 * MS)
    sim.end()

    # ---- what came of it
    assert [v for t, v in writes(folder, 28)] == [1], 'the rate has changed'
    if MC_BOOT:
        check_boot_groups(net, asked_48)
    else:
        check_sent(net, net.audio, RATE, asked_48)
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
          % (sim.now / MS, len(net.bundle if MC_BOOT else net.audio), ', '.join(map(str, PATCH)), delay, ('96 kHz asked for and refused, gain and 48 V reach the controller in %d messages' if PREAMPS else
             'gain, 48 V and 96 kHz asked for and nothing of it in %d messages, preamps never enabled') % len(messages), stack))


if __name__ == '__main__':
    main()
