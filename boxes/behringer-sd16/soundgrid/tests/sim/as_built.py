# Copyright (c) 2026 Rieger Gergő and the OpenStagebox contributors
"""Scenario `as-built` of test_top.py: a box with the settings of its image, the locks of its board closed (test-box-locked of boxes/shared/lattice and xilinx). The audio of `patch`, both ways
at 48 kHz, then gain and 48 V asked for as LV1 does. Where the board locks them no message has them and no input goes silent; on the DL32, which does not, they arrive."""
import struct

import patch
import rates
from box import GAIN, INPUTS, PREAMPS_OFF, WIDE
from markers import PAUSE
from sg_frames import C1, SG, cfg_body, hdr, micro, pairs, sync_requests

ASKED = 0x40                             # the cookie of the first of the two orders


def frames(mac):
    def order(cookie, stagegrid, ionic):
        prop, data = (59, pairs(*stagegrid)) if WIDE else (0x45, micro(*ionic))
        return mac + C1 + SG + hdr(2, 0x66, 0x16, 0x02, cookie) + struct.pack('<IHH', prop, len(data), 1) + data
    return patch.frames(mac, hdr, cfg_body, PAUSE, sync_requests(mac)) + [
        ('gain channel %d' % (GAIN + 1), order(ASKED, (1, GAIN, 43), (7, GAIN, 46)), True),
        ('48 V channel %d' % INPUTS, order(ASKED + 1, (2, INPUTS - 1, 1), (8, INPUTS - 1, 1)), True)]


def check(got, mac):
    """Every sample of the inputs, to the end where the preamps are locked: else up to the orders, which change them."""
    answers = [i for i, f in enumerate(got) if f[6:12] == mac and f[12:14] == SG and f[24:26] == b'\x16\x82' and struct.unpack_from('<Q', f, 28)[0] in (ASKED, ASKED + 1)]
    errors = rates.report([('gain and 48 V asked for, both answered', len(answers) == 2, answers)])
    return errors + (rates.check_streams(got if PREAMPS_OFF else got[:answers[0]], mac, patch.STEPS) if len(answers) == 2 else [])
