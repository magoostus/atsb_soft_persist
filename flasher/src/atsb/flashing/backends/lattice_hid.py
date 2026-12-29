# Copyright (c) 2026 Rieger Gergő and the ATSB contributors
"""USB HID programming backend for the update mode of the boxes with a Lattice FPGA whose controller keeps its original program: SD8, SD16, S16,
DL8, DL16 and DL32, revision B. The S32 with this FPGA gets a controller program too: s32_hid.py.

Read from the machine code of the official updaters 3.1 (docs/original-updates.md): blocks in rising order with the true length in front, only
the DL8 without it. Nothing of the page order or the length limit of the Xilinx boards applies. No real box has been written from here, and
the updaters always send the controller program too: that the FPGA image alone is enough is known from other boxes only.
"""
from __future__ import annotations

import re
from dataclasses import dataclass

from ...core.errors import ManagerError
from ...devices.base import DetectedDevice
from ..base import Image, Progress, WriteReport
from . import sdx_protocol as p
from .hid_blocks import BlockHidBackend
from .lattice_bitstream import HEAD, bitstream_idcode, record


@dataclass(frozen=True)
class Board:
    """How one update mode takes its image."""
    length_in_front: bool = True


# By (vendor, product) id. Whatever a box.json calls supported, nothing else is written from here.
BOARDS = {
    (0x1397, 0x00F5): Board(),                          # SD8 and SD16
    (0x1397, 0x00F6): Board(),                          # S16
    (0x26A0, 0x000C): Board(),                          # DL16
    (0x26A0, 0x000D): Board(),                          # DL32
    (0x26A0, 0xDF02): Board(length_in_front=False),     # DL8
}

# What our builds write into the head of a bitstream. All these boxes have the same FPGA, and in the wrong one two chips can drive against each other.
NAMED = re.compile(rb"ATSB ([a-z0-9-]{1,40}) revision ")

# The same in the bitstreams of the official updates 3.1, which name their design there: some boxes share one. It also tells a cut one, whose hash nobody knows.
DESIGN = re.compile(rb"\b(SD8|S16|DL8|DL32)_impl1\b")
DESIGNS = {b"SD8": {"behringer-sd8", "behringer-sd16"}, b"S16": {"behringer-s16", "midas-dl16"}, b"DL32": {"midas-dl32", "behringer-s32"}, b"DL8": {"midas-dl8"}}


class LatticeHidBackend(BlockHidBackend):
    """`Image.fpga` is a whole Lattice bitstream file: its head belongs to what the FPGA reads."""
    id = "lattice-usb-hid"
    image_format = "lattice-bit"
    image_suffix = ".bit"
    needs_official = False

    def payload(self, data: bytes) -> bytes:
        """The file itself. Raise ValueError if it is no bitstream of this kind."""
        if bitstream_idcode(data) is None:
            raise ValueError("no Lattice bitstream")
        return data

    def validate(self, device: DetectedDevice, image: Image) -> None:
        """Raise ManagerError unless the image is for this box and its FPGA, and not longer than its definition allows."""
        self._require_board(device, image, frozenset(BOARDS))
        revision, idcode = device.revision, bitstream_idcode(image.fpga)
        if idcode is None or idcode != revision.fpga_idcode:
            raise ManagerError("WRONG_PACKAGE", f"IDCODE {idcode and hex(idcode)}, expected {revision.fpga_idcode and hex(revision.fpga_idcode)}")
        if (named := NAMED.search(image.fpga, 0, HEAD)) and named[1].decode() != device.definition.id:
            raise ManagerError("WRONG_PACKAGE", f"the bitstream itself says that it is for {named[1].decode()}")
        if (design := DESIGN.search(image.fpga, 0, HEAD)) and device.definition.id not in DESIGNS[design[1]]:
            raise ManagerError("WRONG_PACKAGE", f"the bitstream itself says that it is an original one for {' and '.join(sorted(DESIGNS[design[1]]))}")
        pages = len(self._blocks(device, image))
        if pages > (revision.max_pages or 0):
            raise ManagerError("WRONG_PACKAGE", f"{pages} pages, at most {revision.max_pages} are known to fit")
        if image.controller is not None and len(image.controller) not in p.CONTROLLER_SIZES:
            raise ManagerError("FACTORY_FILE_INVALID", "controller size")

    def program(self, device: DetectedDevice, image: Image, progress: Progress) -> WriteReport:
        """Write the image, then the controller if there is one, each from its first block to its last. Without the restart command of the official
        updaters: nothing starts by itself with loudspeakers connected, only after USB is out and somebody has switched the box on."""
        self.validate(device, image)
        jobs = [("Writing firmware", number, data) for number, data in self._blocks(device, image)]
        if image.controller is not None:
            jobs += [("Writing controller firmware", number, data) for number, data in p.controller_pages(image.controller)]
        return self._write_blocks(device, jobs, progress, restart=False)

    @staticmethod
    def _blocks(device: DetectedDevice, image: Image) -> list[tuple[int, bytes]]:
        data = record(image.fpga, BOARDS[device.raw.vid, device.raw.pid].length_in_front)
        return [(p.FPGA_PAGE_BASE + i // p.PAGE, data[i:i + p.PAGE]) for i in range(0, len(data), p.PAGE)]
