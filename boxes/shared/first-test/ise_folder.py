#!/usr/bin/env python3
# Copyright (c) 2026 Rieger Gergő and the OpenStagebox contributors
"""Puts the folder together from which ISE makes the test image for the S32 or the Midas DL32 of the old revision: the gateware, the constraints and the checks of the SD16 (its ise/stage.py), less the converter side, plus what is
this board's own. So a repair there reaches this image too.

usage: ise_folder.py <folder of the program> <folder>      the folder; the build is its build.sh, on a computer with ISE 14.7
       ise_folder.py --defines                             the facts of the box, as a simulator wants them
       ise_folder.py --size <top.bit>                      the image against the official one

THE SIZE. The official update writes 511,752 bytes in 250 pages, in their order, with the true length in front. An image that needs no more is written in exactly that way, and nothing has to
be known about what the update mode of this box does with a larger one. Hence the limit here, and hence the area for the whole design (OWN)."""
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
AOIP = ROOT / 'boxes/behringer-sd16/aoip'
OFFICIAL = 511_752                                           # bytes of the image in the official updates 3.1 of both boxes, which is the same one
USB = {'s32-a': '1397:00d6', 'dl32-a': '26a0:0006'}            # in update mode
IMAGE = {'s32-a': 'behringer-s32-a-first-test.bit', 'dl32-a': 'midas-dl32-a-first-test.bit'}

# The original controller of this family wants another version than that of the SD16, and talks to the PLL behind another number (boxes/midas-dl32/docs/preamps-of-the-old-revision.md).
DEFINES = {'AES_PINS_OFF': '', 'NO_AUDIO': '', 'MCU_VERSION': "32'h80010002", 'MCU_PLL': "3'd2"}

# Balls that this image drives at a constant level: the resets of the converters, active low. In the original image both are outputs, each a bit of the controller, as the reset of the PHYs is.
OWN = """
# S32 and DL32, old revision. Converters in reset, always.
NET "adc_rst_n" LOC = C7 | IOSTANDARD = LVCMOS33 | DRIVE = 6 | SLEW = SLOW;
NET "dac_rst_n" LOC = R1 | IOSTANDARD = LVCMOS33 | DRIVE = 6 | SLEW = SLOW;
# The original holds this ball high. It is INIT_B of the configuration as well, so it is not driven here: a pull-up lets it rest at the same level, and whoever pulls it low, wins.
NET "init_b" LOC = T12 | IOSTANDARD = LVCMOS33 | PULLUP;
# Not used in the original image of this board, where they have the pull-down of every unused ball. So here too.
NET "u1tx" LOC = T11 | IOSTANDARD = LVCMOS33 | PULLDOWN;
NET "u1rx" LOC = R11 | IOSTANDARD = LVCMOS33 | PULLDOWN;
# Everything in the right two thirds of the chip, where the Ethernet pads are: the frames of the empty columns compress to nothing. Without this the image needs 267 pages (THE SIZE, above).
INST "*" AREA_GROUP = "right";
AREA_GROUP "right" RANGE = SLICE_X28Y0:SLICE_X79Y143;
AREA_GROUP "right" RANGE = RAMB16_X1Y0:RAMB16_X1Y15;
"""
# What of the constraints and of the pad list of the SD16 belongs to its converter board.
CONVERTERS = r'mclk|bclk|fsync|adc_d[01]|dac_d0|ada_\w+|cs_(?:ad|da)_n|adda_rst_n'


def without(text, pattern, count):
    text, n = re.subn(pattern, '', text, flags=re.M)
    if n != count:
        sys.exit('the files of the SD16 have changed: %d lines of %s, %d expected' % (n, pattern, count))
    return text


def folder(program, out):
    box, kind = (Path(program) / 'built_with.txt').read_text().split()
    if box not in USB or kind != 'first-test':
        sys.exit('%s is not the program of this image' % program)
    # stage.py knows the boxes that are released; the board is that of an SD16 without the digital outputs. What it has made is then changed here.
    out = Path(out)
    said = Path(program) / 'for_stage'
    said.mkdir(exist_ok=True)
    for f in Path(program).glob('fw*.hex'):
        (said / f.name).write_bytes(f.read_bytes())
    (said / 'built_with.txt').write_text('sd8\n')
    subprocess.run([sys.executable, str(AOIP / 'ise/stage.py'), str(said), str(out)], check=True, stdout=subprocess.DEVNULL)
    lines = ''.join('`define %s %s\n' % d if d[1] else '`define %s\n' % d[0] for d in DEFINES.items())
    top = (out / 'top.v').read_text().split('\n', 1)         # its first line is that of stage.py
    assert top[0] == '`define AES_PINS_OFF' == lines.split('\n')[0]
    (out / 'top.v').write_text(lines + top[1])
    (out / 'mcu_bus.v').write_text(lines + (out / 'mcu_bus.v').read_text())
    ucf = without((out / 'top.ucf').read_text(), r'^NET "(?:%s)" .*\n' % CONVERTERS, 13)
    # What JTAG writes in the SD16 are settings of the converters: that register is gone with them, and its clocks.
    ucf = without(ucf, r'^(?:NET|TIMESPEC) .*gjtag.*\n', 3)
    (out / 'top.ucf').write_text(without(ucf, r'^NET "u1[tr]x" .*\n', 2) + OWN)
    (out / 'pads.txt').write_text(without((out / 'pads.txt').read_text(), r'^(?:%s) .*\n' % CONVERTERS, 6))
    (out / 'image_name.txt').write_text(IMAGE[box] + '\n')
    print('for ISE: %s. The image that comes out as top.bit has to be called %s, and is only for the box with the USB number %s' % (out, IMAGE[box], USB[box]))


def size(image):
    sys.path.insert(0, str(ROOT / 'flasher/src'))
    from atsb.flashing.backends import sdx_protocol as p
    raw = p.strip_bit_header(Path(image).read_bytes())
    pages = p.fpga_pages(raw)
    if p.xilinx_idcode(raw) is None or p.xilinx_idcode(raw) & 0xfffffff != 0x2230093:
        sys.exit('no image for an XC3S1400A')
    if len(raw) > OFFICIAL:
        sys.exit('%d bytes: more than the %d of the official image. Not for this box' % (len(raw), OFFICIAL))
    assert p.send_order(pages) == pages and pages[0][1][:4] == len(raw).to_bytes(4, 'big') and [n for n, _ in pages] == list(range(0x1000, 0x1000 + len(pages)))
    print('%d bytes, %d pages from 0x1000 on in their order, true length: as the official image with its %d bytes and 250 pages' % (len(raw), len(pages), OFFICIAL))


if __name__ == '__main__':
    if sys.argv[1:] == ['--defines']:
        print(' '.join('"-D%s%s"' % (k, '=' + v if v else '') for k, v in DEFINES.items()))
    elif sys.argv[1] == '--size':
        size(sys.argv[2])
    else:
        folder(*sys.argv[1:])
