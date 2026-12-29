#!/usr/bin/env python3
# Copyright (c) 2026 Norman Alié and the OpenStagebox contributors
# SD16 port: Rieger Gergő
"""Test of the complete system in simulation: the whole gateware (rtl/top.v) runs the real firmware and talks over RMII
with a simulated controller (sim/tb_top.v); a simulated MCU writes register 0x0E (OUT switch) and the Device DNA is
simulated.

    test_top.py defines <scenario>                      iverilog definitions of the scenario
    test_top.py prepare <folder> <scenario>             writes rx.hex
    test_top.py check <folder> <scenario> <sgtest>      checks tx.txt, jtag.txt, r0f.txt

Scenarios (https://github.com/normanalie/OpenStagebox/blob/2a363a0091e49d613119c7bcf77ef9aa0b872a49/docs/developer/firmware-architecture.md):
  ionic              OUT switch on 1-8: IONIC 16 identity, all sample rates, gain (relay step and digital trim), 48 V,
                     output levels, address 02:53:3b:<DNA>
  ionic-9-16         the same on 9-16: nothing tells the two apart
  locked             the same in the image built with NO_PREAMPS = 1 (preamps off whatever happens): no trim either. Also with the program of a board
                     that has locks, BOARD_FWDEFS in the environment (boxes/shared/lattice, test-box-locked)
  switch-safe        on 17-24, safe mode, address 02:53:3a:<DNA>, then moved to 9-16 while running: a line on the
                     console, and the preamps never driven whatever the network and the controller send; no trim either
  late-*             the controller reports the position of the switch 6 ms after its first write, a 0 that looks like
                     1-8: the mode is chosen by then. 17-24 must lock the preamps all the same, 1-8 and 9-16 must work
  moved-safe         on 1-8, then moved to 17-24 while running: outputs of the preamps off at once. Moved back: still
                     off, also when the processor has started again. A command given over JTAG before is not applied
                     twice
  bumped             the same move, but shorter than the time that locks for good: off meanwhile, then back as before
  controller-silent  the MCU never writes 0x0E: error once the time is up
  no-dna             Device DNA unreadable: error, nothing ever sent
  phases             the same, then the Ethernet reception with each of its 4 sampling phases: those that fall in the
                     window the PHY promises receive, the others do not; all 4 receive from a PHY that is stable except
                     for 2 ns. Then the registers of the converter link
  hears-nothing      a PHY whose data can only be read with phases 3 and 0, not with the first one: the LED of port A
                     says so, then the firmware goes to phase 3 by itself and the unit answers
  drift              Device DNA unreadable, and an audio PLL that never settles: "normal operation" is reported all the
                     same after the time allowed for it
  no-clock           an audio PLL without any clock: audio packets leave all the same, the controller is told, and LV1 where the board has to say it
                     (no_clock.py)
  config-switch      clock master, two configurations one after the other (github.com/normanalie/OpenStagebox/issues/5):
                     the audio packets of the first one go on without a gap until the switch date returned by
                     activate_config, the first packet of the second one carries exactly that date
  clock-stream       clock master with nothing patched (github.com/normanalie/OpenStagebox/issues/17): LV1 asks for one
                     transmit stream to the server with no channel, the clock stream. It must be accepted and sent as
                     header-only packets from the activation date, without a gap when a patch adds real audio and when
                     the patch is removed
  rates              clock master at 44.1, then 96, then 48 kHz, with 16 inputs sent to the server, 8 outputs received
                     from it and a clock stream to a computer; every sample is followed from the model of the ADC to the
                     packet, and from the packet to the model of the DAC (rates.py). Each time the PLL locks where the
                     hand-over to or from the converters would spoil samples, until the firmware seats the frame
  patch              a new configuration with the same wait while the outputs play: nothing to be heard of it (patch.py)
  as-built           the audio of `patch` on a box with the settings of its image, then gain and 48 V asked for, which arrive only where the
                     board does not lock them (as_built.py)
  rates-short        `rates`, with a server that asks for a shorter wait of the outputs than its packets allow
  web                not with NET=0: `config-switch`, with a browser that fetches the web page and changes gain, 48 V
                     and an output meanwhile (web.py)
  aes                as `rates`, at 44.1, 96, 88.2 and 48 kHz, with 12 outputs received as 10 + 2 channels; outputs 9 to
                     12 are followed to the two AES3 pairs (aes_lines.py). In every other scenario with audio, that
                     these give a valid silence
  resume             clock master, 8 outputs received: the stream starts, loses a packet, stops shortly, then for long.
                     The outputs wait until it has settled at its start and after the long stop, not otherwise
                     (resume.py)
  role               as clock master, sending 16 inputs: another master, then the unit again (role.py)
  restart            as clock master, sending audio: the processor alone starts again. No audio packet begins after that, as the
                     48 V goes off at that moment
  web-far            not with NET=0: `ionic`, as slave of a master that puts the start of a configuration hours away:
                     the web page still answers
  setup              not with NET=0: `ionic` on 9-16, with a browser at the fixed address that sets gain and 48 V next to the
                     host and gives the unit another address; the host releases it and claims it again (web.py)
  ports*             port B as the backup of port A: cables pulled and put back (ports.py)

NET=1 in the environment, set by the Makefile, tells that program and gateware have the web page: what the SD16 sends
besides SoundGrid, to find an address, is left out of the comparison. AES_PINS=0 tells that the gateware leaves out the pads of
the digital outputs.

The replies sent on the wire must be those of the same firmware compiled for the host (tests/host/sgtest.c, same
identity, same address), itself compared with the reference by test_sg.py.
The firmware is compiled with shorter delays (choice frozen after 2 stable ms, MCU silent after 6 ms): see the
Makefile.
"""
import os, struct, subprocess, sys, zlib

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(ROOT, '..', '..', '..', 'tools', 'diagnostics'))
import aes_lines
import no_clock
import patch
import ports
import rates
import recorder
import resume
import sd16_status
import sd8_read
import web
from box import BOX, GAIN, INPUTS, MAILBOX, MODE_NAME, PREAMPS_OFF, WIDE
from config_switch import check_stamps
from converters import check_phases, check_run
from markers import GRID, PAUSE, SERVER
from preamps import check_mute, check_preamps
from restart import check_silent_restart
from scenarios import MODE, SCENARIOS, STREAMING, frames
from sg_frames import BCAST, DNA, M, TAG

AS_BUILT = '-DAS_BUILT' in os.environ.get('BOARD_DEFINES', '').split()     # sim/tb_top.v: the state comes without the characters of the console


def prepare(d, sc):
    with open(os.path.join(d, 'rx.hex'), 'w') as fh:
        for _, fr, r in frames(sc)[0]:
            if fr is SERVER:
                fh.write('fd ff %02x 00\n' % r)
                continue
            if fr is GRID:
                fh.write('fe ff %02x %02x\n' % (r & 255, r >> 8))
                continue
            if fr is ports.CABLES:
                fh.write('fd ff %02x %02x\n' % (r & 255, r >> 8))
                continue
            if fr is PAUSE:
                fh.write('ff ff %02x %02x\n' % (r & 255, r >> 8))
                continue
            fh.write('%02x %02x ' % (len(fr) & 255, len(fr) >> 8) + ' '.join('%02x' % b for b in fr) + '\n')
        fh.write('00 00\n')


def check(d, sc, bench):
    errors = []
    _, ident, mb = SCENARIOS[sc]
    fl, mac = frames(sc)
    if sc in ports.DEFINES:
        errors = ports.check(d, sc, fl, mac, MODE.get(sc, 2), DNA, bench)
        print('%s : %s' % (sc, 'FAILED' if errors else 'OK'))
        sys.exit(1 if errors else 0)
    if sc == 'no-clock':
        errors = no_clock.check(d, mac)
        print('%s : %s' % (sc, 'FAILED' if errors else 'OK'))
        sys.exit(1 if errors else 0)
    if sc == 'setup':
        fl = [x for x in fl if isinstance(x[1], bytes)]      # without the pauses
    got = []
    lines = open(os.path.join(d, 'tx.txt')).read().split()
    stamps = [int(x, 16) for x in open(os.path.join(d, 'txst.txt')).read().split()]
    if sc in STREAMING and lines:        # the audio does not stop: the last frame is cut by the end
        last = bytes.fromhex(lines[-1])
        if len(last) < 8 or zlib.crc32(last[:-4]) != struct.unpack('<I', last[-4:])[0]:
            lines.pop()
    others, other_stamps, last_other = [], [], False       # frames that are not SoundGrid; the last one sent is one of them
    if os.environ.get('NET'):
        both = [(l, s) for l, s in zip(lines, stamps)]
        others = [bytes.fromhex(l)[:-4] for l, _ in both if l[24:26] == '08']
        other_stamps = [s for l, s in both if l[24:26] == '08']
        last_other = bool(lines) and lines[-1][24:26] == '08'
        lines, stamps = [l for l, _ in both if l[24:26] != '08'], [s for l, s in both if l[24:26] != '08']
    if sc in STREAMING:
        errors += check_stamps(sc, [bytes.fromhex(l) for l in lines], stamps, mac)
    for line in lines:
        fr = bytes.fromhex(line)
        if zlib.crc32(fr[:-4]) != struct.unpack('<I', fr[-4:])[0]:
            errors.append('wrong check sequence of a frame sent: ' + line[:60])
        got.append(fr[:-4])

    if sc in STREAMING:
        errors += STREAMING[sc][1](got, mac)
        if sc in ('rates', 'rates-short'):
            errors += rates.check_converters(d, got, rates.SHORT if sc == 'rates-short' else rates.STEPS)
        if sc in ('patch', 'as-built'):
            errors += patch.check_outputs(d, got)
        if sc == 'resume':
            errors += resume.check_outputs(d)
        if sc == 'restart':
            errors += check_silent_restart(d, [bytes.fromhex(l)[:-4] for l in open(os.path.join(d, 'tx.txt')).read().split()])
        if os.environ.get('AES_PINS') != '0':
            errors += aes_lines.check(d, sc == 'aes', {'recorder': recorder.STEPS, 'patch': patch.STEPS, 'as-built': patch.STEPS}.get(sc, rates.STEPS))
        if sc == 'web':
            date, told = next((struct.unpack_from('<I', f, 40)[0], t) for f, t in zip(got, stamps)
                              if f[24:26] == b'\x1c\x82' and f[28:36] == struct.pack('<Q', 5))
            errors += web.check(d, mac, DNA, others, other_stamps, date, date - told & 0xffffffff)
    elif ident:
        # What the firmware compiled for the host answers to the same frames
        cmds = ['H 0 0 ' + fr.hex() for _, fr, _ in fl] + ['T 5 1']
        out = subprocess.run([bench, ident, mac.hex()], input='\n'.join(cmds) + '\n', capture_output=True, text=True,
                             check=True, env={**os.environ, 'SGTEST_DNA': '%x' % DNA, 'SGTEST_MODE': str(MODE.get(sc, 2))}).stdout
        expect = [bytes.fromhex(l[2:]) for l in out.splitlines() if l.startswith('F ')]
        if sc == 'hears-nothing':
            print('  discovery answered %d times of %d' % (len(got), len(fl)))
            if not 6 <= len(got) < len(fl) or any(g != expect[0] + bytes(60 - len(expect[0])) for g in got):
                errors.append('no answer, or not the right one: %s' % [g.hex() for g in got[:2]])
            expect = got = []
        if sc == 'web-far':
            errors += web.check_far(others)
        if sc == 'setup':
            errors += web.check_setup(others)
        errors += web.check_address(sc, others) if os.environ.get('NET') else []
        if len(got) < len(expect):
            errors.append('%d frames sent, %d expected' % (len(got), len(expect)))
        names = [n for n, _, r in fl if r] + ['synchronisation exchange (802.1Q)']
        status = names.index('clock state') if sc != 'hears-nothing' else None
        for i, (e, g) in enumerate(zip(expect, got)):
            e = e + bytes(max(0, 60 - len(e)))
            if i == status:                  # sample counter: depends on the instant
                e = e[:72] + g[72:76] + e[76:]
            if i == len(expect) - 1:         # t1 of the exchange: our counter
                e = e[:40] + g[40:44] + e[44:]
            if names[i] == 'status record':  # the words of the platform: looked at below
                record = sd16_status.records(g)
                e = e[:76] + g[76:]
            ok = e == g
            print('  %-40s %s' % (names[i], 'same' if ok else 'DIFFERENT'))
            if not ok:
                errors.append('%s:\n    expected %s\n    got      %s' % (names[i], e.hex(), g.hex()))
        for g in got[len(expect):]:          # next exchanges, 100 ms later
            if not (g[:6] == M and g[12:16] == TAG and g[18 + 10] == 0x02):
                errors.append('unexpected frame: ' + g.hex())
    else:
        print('  no frame sent: %s' % ('right' if not got else 'WRONG (%d)' % len(got)))
        if got:
            errors.append('%d frames sent while not on the network' % len(got))

    s = sd8_read.parse(sd8_read.from_bits(os.path.join(d, 'jtag.txt')))
    r0f = int(open(os.path.join(d, 'r0f.txt')).read(), 16)
    if s is None:
        errors.append('wrong JTAG signature')
    else:
        con = open(os.path.join(d, 'console.txt'), encoding='latin-1').read()
        tail = con[:s['con_count']][-256:]
        macs = ':'.join('%02x' % b for b in mac)
        mode = s['dbg'][1] >> 14 & 7
        common = [('processor', s['resetn'] == 1 and s['trap'] == 0),
                  ('links', s['link'] == (1, 1)),
                  # measurement gate of 10 ms in the bench: 480 edges for 48 kHz
                  ('word clock and PLL (local clock, also in error)', s['clkctl'] == 1 and s['trim'] == 0 and (479 <= s['pll_hz'] <= 481 or sc == 'drift')),
                  # A line may be written while the chain is read, in the place of the oldest characters, and the count is from before it. AS_BUILT: no chain
                  ('console: last 256 characters read back', AS_BUILT and s['con_count'] == len(con) or len(tail) == len(s['console']) > 0 and
                   all(c == t or con[s['con_count'] + i:][:1] == c for i, (c, t) in enumerate(zip(s['console'], tail)))),
                  ('no damaged frame received', s['rx_bad'] == 0),
                  ('state of the firmware', s['dbg'][0] >> 16 == 0x5347)]
        if sc in STREAMING:
            want = [('console: switches', con.count(' running') >= STREAMING[sc][2])]
            if sc == 'as-built':
                want.append(('mailbox: gain and 48 V %s' % ('in no message' if PREAMPS_OFF else 'sent to the controller'), [l.split() for l in open(os.path.join(d, 'preamp.txt'))] == MAILBOX))
        elif sc == 'hears-nothing':
            said = [con.rfind(x) for x in ('LED A: hears nothing', 'nothing received: sampling phase 3', 'LED A: out of the network')]
            want = [('LED of port A: hears nothing, then phase 3, then out of the network', -1 not in said and said == sorted(said)),
                    ('phase read back: %d' % (s['dbg'][1] >> 5 & 3), s['dbg'][1] >> 5 & 3 == 3 and con.count('sampling phase') == 1)]
        elif ident:
            accepted = sum(1 for n, fr, _ in fl if fr[:6] in (mac, BCAST) and 'audio' not in n)
            want = [('console: mode, identity, address', '%s-soundgrid V2' % BOX in con and 'mode: %s' % MODE_NAME in con
                     and ('identity %s' % ('Dspro_sg4k' if WIDE else ident)) in con and 'address ' + macs in con),
                    ('console: host, master', 'claimed by 0a:00:00:00:00:01' in con and 'slave of 00:1c:d1:aa:00:01' in con),
                    ('console: collision reported', 'COLLISION' in con),
                    ('console: update refused', 'update refused (op 02)' in con),
                    ('address (MAC register)', s['mac'] == macs),
                    ('mode read back over JTAG', mode == {'switch-safe': 5}.get(sc, 4)),
                    ('frames received', s['rx_good'] == accepted and s['rx_bad'] == 0 and s['rx_lost'] == 0),
                    # with NET=1 the last one may leave while the JTAG chain is read
                    ('frames sent', s['tx_sent'] == len(got) + len(others) - (last_other and s['tx_sent'] < len(got) + len(others))),
                    ('claimed, slave synchronising', s['dbg'][1] >> 4 & 1 == 1 and s['dbg'][1] >> 8 & 3 == 2),
                    # LEDs: A connected in error (collision) = green at this instant; B has a link but nothing is
                    # received there = out of the network, red flash (t < 250 ms; `setup` takes longer)
                    ('LED (register 0x0F as the MCU reads it)', r0f & 0x7ffffff0 == 0 and (r0f & 0xf in ((0, 8) if WIDE else (2,)) or sc == 'setup') and 'LED A: connected, in error' in con)]
            if ident in ('IONIC', 'STAGEGRID'):
                r = record[0] if record else dict.fromkeys(sd16_status.FIELDS, 0)
                print('    ' + sd16_status.show(r).replace('\n', '\n    '))
                # released and driven; locked by the switch meanwhile; in the others not released, or never driven
                pre = {'ionic': 3, 'ionic-9-16': 3, 'web-far': 3, 'setup': 3, 'late-1-8': 3, 'late-9-16': 3, 'bumped': 3, 'moved-safe': 5, 'late-safe': 5, 'locked': 1}.get(sc, 0)
                # While the PLL starts, the ADCs run at a wrong speed: a few frames misread, depending on the instant. None from
                # "normal operation" on.
                early, late = [int(x) for x in open(os.path.join(d, 'adclink.txt')).read().split()]
                want.append(('converter frames misread: %d while the PLL started, %d after' % (early, late - early), 0 <= early <= 4 and late == early))
                want.append(('status record: state, clocks, receive phase, converters, preamps',
                             (r['state'] & 0x1ffff) == (0x33 | mode << 14) and 479 <= r['pll'] & 0x3ffff <= 481 and r['ethernet'] & 0xffff > 10
                             and r['rx_check'] & 0xffff >= r['ethernet'] & 0xffff and r['rx_check'] >> 24 >= r['ethernet'] & 0xff and r['rx_phase'] == 1
                             and r['converter_frames'] & 0xffff > 100 and r['converter_cells'] >> 16 == 1 and r['adc_link'] == early
                             and r['preamps'] == pre and r['digital_outputs'] & 1 == (os.environ.get('AES_PINS') != '0') and r['audio_errors'] == r['audio_gaps'] == 0 and 5 <= r['ms'] < (400 if sc == 'setup' else 40)))
                want.append(('mailbox: gain of channel %d and 48 V of channel %d sent to the controller' % (GAIN + 1, INPUTS), [l.split() for l in open(os.path.join(d, 'preamp.txt'))]
                             == MAILBOX))
            if sc == 'switch-safe':
                want.append(('OUT switch moved after the start: a line and nothing else', 'OUT switch moved (position 1)' in con
                             and con.count('mode: ') == 1))
        else:
            msg = {'controller-silent': "the MCU did not write 0x0E",
                   'no-dna': 'Device DNA unreadable', 'drift': 'Device DNA unreadable', 'phases': 'Device DNA unreadable'}[sc]
            want = [('console: ' + msg, msg in con and 'identity' not in con),
                    ('address never written', s['mac'] == '00:00:00:00:00:00'),
                    ('mode read back over JTAG', mode == {'controller-silent': 2}.get(sc, 3)),
                    # red burst (t < 250 ms) on both ports, both with a link: 01 and 01
                    ('LED: error bursts', r0f & 0x7ffffff0 == 0 and r0f & 0xf == (0b1000 if WIDE else 0b0011) and 'LED A: error' in con
                     and 'LED B: error' in con),
                    ('nothing handled, nothing sent', s['dbg'][2] == 0 and s['tx_sent'] == 0)]
        if sc == 'phases':
            want += check_phases(d)
        for name, ok in common + want + check_preamps(d, sc) + check_mute(d, sc) + check_run(d, sc):
            print('  JTAG, %-50s %s' % (name, 'right' if ok else 'WRONG'))
            if not ok:
                errors.append('JTAG: ' + name)
        if errors:
            sd8_read.show(s)
    for e in errors:
        print('ERROR: ' + e)
    print('%s : %s' % (sc, 'OK' if not errors else 'FAILED'))
    sys.exit(1 if errors else 0)


if __name__ == '__main__':
    if sys.argv[1] == 'defines':
        print(SCENARIOS[sys.argv[2]][0])
    elif sys.argv[1] == 'prepare':
        prepare(sys.argv[2], sys.argv[3])
    else:
        check(sys.argv[2], sys.argv[3], sys.argv[4])
