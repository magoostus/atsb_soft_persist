# Copyright (c) 2026 Norman Alié and the OpenStagebox contributors
# SD16 port: Rieger Gergő
"""The converter link in a scenario of test_top.py: where its frame sits when the outputs open, and in `phases` that and the reception."""
import os

from box import WIDE

# Cells in which the DAC samples may arrive after a seat (rtl/audio/adda.v). It takes 128, or 128 or 129 at 88.2 and 96 kHz, and the
# sample lies anywhere in that cell; then come one period of 16 MHz, the step of the sample clock, and half a cell of
# resynchronisation: 0.8 + 0.5 cells either way at 48 kHz, 1.5 + 0.5 at 96 kHz.
SEATED = range(126, 131)
SEATED_FAST = range(125, 133)
FAST = {'rates': (1,), 'rates-short': (1,), 'aes': (1, 2), 'recorder': (1, 2, 3)}        # openings at 88.2 or 96 kHz, in STEPS of rates.py, aes_lines.py and recorder.py


def check_run(d, sc):
    """run.txt: "normal operation", which makes the controller open the outputs, only on a converter frame that sits right. It is seated at
    each start and change of rate, and left alone at a change of the clock role."""
    rows = [l.split() for l in open(os.path.join(d, 'run.txt'))]
    rises = [[int(x) for x in r] for r in rows if r[1] == '1']
    told = 'converter clock does not settle' in open(os.path.join(d, 'console.txt'), encoding='latin-1').read()
    if sc == 'drift':                        # PAUSE_MS + SEAT_MAX_MS of the Makefile
        least = 28e6 if WIDE else 16e6
        return [('normal operation after %.1f ms without a still converter frame, %d seats, a line on the console' % (
            rises[0][0] / 1e6 if rises else 0, rises[0][2] if rises else 0), len(rises) == 1 and least <= rises[0][0] <= least + 3e6 and rises[0][2] > 2 and told)]
    want = {'rates': 3, 'rates-short': 3, 'role': 2}.get(sc)        # the start and each change of rate; a new start of the processor in others
    cells = [SEATED_FAST if i in FAST.get(sc, ()) else SEATED for i in range(len(rises))]
    return [('normal operation: frame seated before, then in cells %s' % ', '.join('%d to %d' % (r[4], r[5]) for r in rises),
             bool(rises) and (want is None or len(rises) == want) and all((r[2] == 0 if sc == 'role' and i else r[2] >= 1) and r[4] in c and r[5] in c for i, (r, c) in enumerate(zip(rises, cells))) and not told)]


def check_phases(d):
    """Sampling phases of the reception: what the bench got from 4 frames with each of them."""
    lines = [l.split() for l in open(os.path.join(d, 'phases.txt'))]
    res = [('phase 1 at power-up, kept when the processor starts again; that of port B set apart', lines[0] == ['1', '2', '3'])]
    for (ideal, phase, inside, good, starts), want in zip(lines[1:9], '32103210'):
        res.append(('phase %s, %s: %s of 4 frames, %s starts' % (phase, 'stable PHY' if ideal == '1' else 'PHY of the data sheet', good, starts),
                    phase == want and (good == '4' and starts == '4') == (inside == '1') and (inside == '1' or good == '0')))
    before, dropped, seated = [int(x) for x in lines[9][:3]]
    return res + [('converter frame at cell %d: request dropped in normal operation (%d), seated when muted (%d)' % (before, dropped, seated),
                   not 120 <= before <= 135 and abs(dropped - before) <= 1 and seated in SEATED),
                  ('misread converter frames in 0.5 ms: %s, with a spare bit at 1 %s; capture instant %s, setting %s' % tuple(lines[9][3:]),
                   lines[9][3] == '0' and 23 <= int(lines[9][4]) <= 25 and lines[9][5:] == ['2', '0f' if WIDE else '07'])]
