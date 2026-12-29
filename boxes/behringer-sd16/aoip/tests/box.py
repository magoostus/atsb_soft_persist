# Copyright (c) 2026 Rieger Gergő and the OpenStagebox contributors
"""The box that is tested: BOX=sd16 (without it) or another one of docs/lineup.md, as the Makefile exports it. Its numbers are written here a second time on purpose and not read from
its description in boxes/shared/lineup: a wrong number there must fail. Run as a program it says them as definitions for the tests in C."""
import os

BOX = os.environ.get('BOX') or 'sd16'
NAME, INPUTS, OUTPUTS, ANALOGUE = {                    # ANALOGUE: outputs with an XLR; those above are digital
    'sd16': ('SD16', 16, 12, 8), 'sd8': ('SD8', 8, 8, 8), 's32': ('S32', 32, 16, 16), 's32a': ('S32', 32, 16, 16),
    'dl32': ('DL32', 32, 16, 16), 'dl16': ('DL16', 16, 8, 8), 's16': ('S16', 16, 8, 8), 'dl8': ('DL8', 8, 8, 8)}[BOX]
GATE_INPUTS = max(INPUTS, 16)                                # the gateware counts its channels so: the first output comes behind them
GATE_OUTPUTS = max(OUTPUTS, 12)
# How the gateware goes through a sample (audio.v, and audio_s32.v with 32 inputs), in cycles of 16 MHz: when the outputs are read, and when it rests. The boxes with fewer have the gateware of the SD16.
READS, RESTS = (64, 112) if INPUTS == 32 else (128, 152)
SAFE_FIRST = 16 if BOX == 's32' else INPUTS                 # inputs from here on begin at the lowest step, not at 0 dB
JOINS = BOX == 's32'                                      # a controller may choose one network on both ports or two: BOX_JOINS_PORTS
RENAME = BOX == 's32'                                         # it says that a controller may rename the unit
SWITCH = BOX not in ('dl32', 's32a')                          # the page speaks of an OUT switch
DIGITAL = OUTPUTS > ANALOGUE                                  # digital outputs behind the others
CONTROLLER = BOX in ('dl32', 's32a')                           # the original controller drives preamps and converters over lines of its own: sim/controller_dl32.v
COUNT = 19 if INPUTS == 32 else 20                           # bits of the count in a sample of the converters of sim/tb_top.v; above them the number of the input
CHAIN = 9 * INPUTS                                           # bits of the preamp chain


def tx_slot(channel):
    """What AUD_TX_SLOT says of input `channel`, 0: silence. With 32 inputs bit 11 says that there is one, else bit 4."""
    return ((1 << 11 if GATE_INPUTS > 16 else 16) | channel - 1) if channel else 0


def ours(channel):
    """The input that stands for input `channel` of an SD16: itself if the box has it, else the one 8 below. 0 stays silence."""
    return (channel - 1) % INPUTS + 1 if channel else 0


if __name__ == '__main__':
    print(f'-DTEST_INPUTS={INPUTS} -DTEST_OUTPUTS={OUTPUTS} -DTEST_NAME_LEN={len(NAME)}')
