# Copyright (c) 2026 Rieger Gergő and the OpenStagebox contributors
"""Scenario `patch` of test_top.py: somebody patches in LV1 while the outputs play. A new configuration comes, with other inputs in the streams and
the same wait for the outputs, and nobody may hear it: every sample of the server once and in order, across the switch. The rate stays at 48 kHz.
The server changes its token by the date, not by what the box does, and its packets take LATE samples: the last ones of the old configuration come when the program has switched.

tests/host/test_audioswitch.py says that such a switch writes nothing that belongs to the outputs; here the sound itself is looked at."""
import os

import rates
from rates import A, B, PC, SERV

# As rates.STEPS. The second one: the two streams to the server exchange their inputs, and the computer, which had a clock stream only, gets two.
STEPS = [(48000, 0x11110001, 16, 80, [(SERV, 0, 1, A), (SERV, 1, 2, B), (PC, 2, 3, [])], [0, 0, 0]),
         (48000, 0x22220002, 16, 80, [(SERV, 0, 1, B), (SERV, 1, 2, A), (PC, 2, 3, A[:2])], [0, 0, 0])]
WAIT = STEPS[0][3]
LATE = 44                                # the program takes up to 35 for the switch and the turn after it, where it could close the old set too early; a packet of 16 is still 20 before its time


def frames(mac, hdr, cfg_body, pause, slave):
    """Those of rates.py, without the order for a rate in the second step: LV1 sends none with a new patch."""
    out = rates.frames(mac, hdr, cfg_body, pause, slave, STEPS)
    orders = [f for f in out if f[0].startswith('rate ')]
    return [f for f in out if f is not orders[1]] + slave


def check_outputs(d, got):
    """dac.txt: from the first sample on, over the switch, to the end."""
    rows = [[int(x) for x in line.split()] for line in open(os.path.join(d, 'dac.txt'))]
    rows = rows[:-40]                        # the bench stops the server at the end
    dates = rates.switch_dates(got)
    res = [('two configurations taken', len(dates) == 2, dates)]
    log = [[int(x) for x in line.split()] for line in open(os.path.join(d, 'server.txt'))]
    made, last = [[t for t, n in log if n == code] for code in (5, 4)]
    count = next((r[1] - dates[-1] for r in rows if last and r[0] >= last[0]), None)
    res.append(('the last packet with the old token leaves %s samples after the date, when the program has switched' % count,
                len(made) == len(last) == 1 and made[0] < last[0] and count is not None and LATE <= count < LATE + 16, (made, last)))
    lag = [(r[1] - r[3 + 7]) & 0xfffff for r in rows]
    good = [all(v == (c << 20 | (r[1] - x) & 0xfffff) for c, v in enumerate(r[3:])) and WAIT <= x < WAIT + 8 for r, x in zip(rows, lag)]
    first = next((k for k, ok in enumerate(good) if ok), None)
    at = next((k for k, r in enumerate(rows) if r[1] >= dates[-1]), len(rows))
    gap = first is not None and next((k for k in range(first, len(rows)) if not good[k]), None)
    res.append(('the outputs play for %s samples before the new patch and %d after it' % (first is not None and at - first, len(rows) - at),
                first is not None and at - first > 240 and len(rows) - at > 720, (first, at, len(rows))))
    res.append(('all outputs, each sample of the server once and in order over the switch, %s samples behind the clock' % sorted(set(lag[first:] if first is not None else [])),
                first is not None and gap is None and len(set(lag[first:])) == 1, gap and (gap - at, rows[gap])))
    return rates.report(res)
