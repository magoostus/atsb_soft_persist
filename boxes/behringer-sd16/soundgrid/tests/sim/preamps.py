# Copyright (c) 2026 Norman Alié and the OpenStagebox contributors
# SD16 port: Rieger Gergő
"""What a scenario of test_top.py did to the preamps and to the digital levels around them."""
import os

import resume
from box import GAIN, INPUTS, OUTPUTS, PREAMPS_OFF, WIDE
from scenarios import SCENARIOS, STREAMING


def check_mute(d, sc):
    """The last input goes silent when its 48 V is switched, until MUTE_MS of the Makefile after the controller has read the message, and
    comes back; no other input does. With the preamps locked its level does not move at all."""
    *rows, last = open(os.path.join(d, 'mute.txt')).read().split('\n')[:-1]
    rows, low = [[int(x) for x in r.split()] for r in rows], int(last)
    read = [r[0] for r in rows if r[1] < 0]              # messages taken by the controller, the last one with the 48 V
    rows = [r for r in rows if r[1] >= 0]
    if PREAMPS_OFF or sc != 'web' and (sc in STREAMING and sc != 'as-built' or sc == 'hears-nothing' or not SCENARIOS[sc][1]):
        return [('48 V not switched: no input silent', all(r[2] for r in rows) and low == 8192)]
    ch16 = [r for r in rows[max(16, INPUTS):] if r[1] == INPUTS - 1]          # after the levels of the start
    if sc == 'web':                      # on, and off again before the controller has read anything: the relay never moves
        took = (ch16[1][0] - ch16[0][0]) / 1e6 if len(ch16) == 2 else 0
        return [('48 V of input 16 on and off over the web: silent at once, for %.1f ms, no other input silent' % took,
                 [r[2] for r in ch16] == [0, 8192] and 14 <= took <= 60 and all(r[2] for r in rows if r[1] != INPUTS - 1) and low == 0)]
    if sc == 'setup':                    # on by the host, off by the web before the controller has read it: open again; then on by the web, as in the others
        before, ch16 = ch16[:2], ch16[2:]
        if [r[2] for r in before] != [0, 8192]:
            ch16 = []
    took = (ch16[1][0] - read[-1]) / 1e6 if len(ch16) == 2 and ch16[0][0] < read[-1] - 20e6 else 0
    # 14 ms, give or take one count and one turn of the main loop, which reads the time once, at its start
    locked = sc in ('locked', 'switch-safe', 'late-safe')
    return [('48 V of input %d: silent at once, back at 0 dB %.1f ms after the message is read, no other input silent' % (INPUTS, took),
             [r[2] for r in ch16] == [0, 8192] and 12 <= took <= 16 and all(r[2] for r in rows if r[1] != INPUTS - 1)),
            ('level reached: %d of 8192%s' % (low, ', preamps locked' if locked else ''), low == (8192 if locked else 0) or sc in ('bumped', 'moved-safe'))]


def check_preamps(d, sc):
    """What reached the preamp chain. The controller sent a word with every 48 V bit at start-up and another one
    after each message of its mailbox. Safe mode, error, or mode not known: no latch, outputs never enabled."""
    lines = open(os.path.join(d, 'pre.txt')).read().split('\n')
    slats, enables, soen_n, relays, unsafe = lines[0].split()
    # Digital levels in use, 8192 = 0 dB: the 16 inputs; then of the 12 outputs, 0 as long as no stream has settled
    levels, trims, outs = [int(x) for x in lines[1].split()], [8192] * max(16, INPUTS), [8192 if sc in ('rates', 'rates-short', 'patch', 'as-built', 'aes', 'recorder') else 0] * OUTPUTS
    # So +18 and +24 dBu are only seen here in `resume`; that they are asked for right is a matter of test_tunnel.py.
    works = sc in ('ionic', 'ionic-9-16', 'web-far', 'setup', 'late-1-8', 'late-9-16', 'bumped')
    if sc == 'resume':
        outs = resume.LEVELS
    if works := works or sc == 'as-built' and not PREAMPS_OFF:
        trims[GAIN] = 8677
    res = [('digital level: trims %s, outputs %s' % ('of input %d' % (GAIN + 1) if works else 'at 0 dB', 'as asked for' if any(outs) else 'silent without a stream'), levels == trims + outs),
           ('preamp outputs never on with the switch on 17-24', int(unsafe) <= 1)]
    if WIDE:
        return res + [('this FPGA has no line to the preamps', (slats, enables, soen_n) == ('0', '0', '1'))]
    if sc == 'locked' or PREAMPS_OFF:                       # the word goes through the registers, their outputs stay off
        return res + [('preamps off in this image: chain never latched, outputs never enabled', (slats, enables, soen_n) == ('0', '0', '1'))]
    if sc in ('moved-safe', 'bumped'):       # bit 0 released by the firmware, 1 driven, 2 locked until power-off
        want = {'moved-safe': ['5', '5'], 'bumped': ['1', '3']}[sc]
        pre, again = (lambda x: (x[:2], x[2:]))(open(os.path.join(d, 'relock.txt')).read().split())
        # Before the restart: message waiting, its inputs 1 to 4 (one of them the input with the gain, on an SD8), outputs off, another message waiting. After it: released, cycles
        # with the outputs on; message, inputs 1 to 4; then with its word: released, outputs off, latch pulses, `unsafe`, relays.
        res += [('48 V commands before the restart are forgotten, one that nobody has read too', again[:2] == ['1', '85120101' if GAIN < 4 else '85010101'] and again[3] == '1' and again[6:8] == ['1', '01010101']),
                ('processor started again: released by the firmware', again[4] == again[8] == '1')]
        res.append(('register 0x70 on 17-24, then moved back: %s, %s expected' % (pre, want), pre == want))
    if sc == 'moved-safe':                   # the start-up word had been latched before the switch moved
        return res + [('preamps enabled, then off for good, nothing latched any more', (slats, enables, soen_n) == ('1', '1', '1')),
                      ('processor started again on 1-8: still locked by the gateware', (again[2], again[5]) == ('1', '0') and again[9:12] == ['1', '1', unsafe])]
    if sc == 'bumped':                       # the restart with 48 V on
        res.append(('restart with 48 V on: outputs on before, %s cycles on until the new word, then on with it' % again[5],
                    again[2] == '0' and again[5] == '0' and again[9:] == ['0', str(int(slats) + 2), unsafe, '%036x' % sum(5 << 9 * i for i in range(INPUTS))]))
    if sc in ('switch-safe', 'late-safe', 'controller-silent', 'no-dna', 'phases', 'drift'):
        return res + [('preamps locked: chain never latched, outputs never enabled', (slats, enables, soen_n) == ('0', '0', '1'))]
    boxes = sum(1 for _ in open(os.path.join(d, 'preamp.txt')))
    word = 0
    for _ in range(INPUTS):
        word = word << 9 | (0x180 + boxes - 1 if boxes else 0x101)
    times = '2' if sc in ('bumped', 'restart') else '1'
    return res + [('preamps released: start-up word then %d more latched, outputs enabled %s time(s)' % (boxes, times),
             (int(slats), enables, soen_n, int(relays, 16)) == (1 + boxes, times, '0', word))]
