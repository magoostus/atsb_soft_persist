"""USB HID programming backend for the update mode of the boxes with a Xilinx FPGA: SD8, SD16 and the other old ones.

The update mode is permanent in the stagebox and is never written by this backend, which is what
makes an interrupted programming recoverable. It has no read command: content cannot be backed up
nor read back, only acknowledged block by block.
"""
from __future__ import annotations

import struct

from ...core.errors import ManagerError
from ...devices.base import DetectedDevice
from ..base import Image, Progress, WriteReport
from . import sdx_protocol as p
from .hid_blocks import BlockHidBackend, HidApi

# The (vendor, product) ids of the boards whose memory sdx_protocol.py was measured on, revision A of the SD8 and SD16. Another
# board can need another page order or length: it takes a measurement and a line here, not only a box.json that says "supported".
MEASURED = frozenset({(0x1397, 0x00D5)})

# The other old boxes with this FPGA: S32, S16, DL32, DL16. Their official updaters send blocks in rising order with the true length, as sdx_protocol.py
# does up to the size of the original (docs/original-updates.md). Above it, the order and the length are those measured on the SD8: one owner wrote 290
# blocks to a DL32 and the original after it, another 271 of ours and the original (2026-12-28); for the S32, S16 and DL16 there is no such report. No restart command: nothing starts before USB is out and somebody switches the box on.
FROM_THE_UPDATERS = frozenset({(0x1397, 0x00D6), (0x1397, 0x00D2), (0x26A0, 0x0006), (0x26A0, 0x0005)})


class SdxHidBackend(BlockHidBackend):
    """`Image.fpga` is a Xilinx configuration stream without the header of its .bit file. Nothing in it names a box, unlike in a Lattice image of ours: which
    box it is for is known from its manifest, and by its hash if the program knows it."""
    id = "sdx-usb-hid"
    image_format = "xilinx-bit"
    image_suffix = ".bit"
    needs_official = False

    def _open_usb(self):            # HidApi by its name in this module: the tests put a simulated box there
        return HidApi(self._ids)

    def payload(self, data: bytes) -> bytes:
        """The stream behind the header. Raise ValueError if the file is cut off."""
        try:
            return p.strip_bit_header(data)
        except (IndexError, struct.error) as e:
            raise ValueError("truncated .bit file") from e

    def validate(self, device: DetectedDevice, image: Image) -> None:
        """Raise ManagerError unless the image is for this box and its FPGA, and not longer than what its definition allows."""
        self._require_board(device, image, MEASURED | FROM_THE_UPDATERS)
        revision = device.revision
        idcode = p.xilinx_idcode(image.fpga)
        if idcode is None or idcode != revision.fpga_idcode:
            raise ManagerError("WRONG_PACKAGE", f"IDCODE {idcode and hex(idcode)}, "
                                                f"expected {revision.fpga_idcode and hex(revision.fpga_idcode)}")
        n = len(p.fpga_pages(image.fpga))
        most = revision.untested_pages or revision.max_pages or 0
        if n > most:
            raise ManagerError("WRONG_PACKAGE", f"{n} pages, at most {most} may be written")
        if image.controller is not None and len(image.controller) not in p.CONTROLLER_SIZES:
            raise ManagerError("FACTORY_FILE_INVALID", "controller size")

    def larger_than_proven(self, device: DetectedDevice, image: Image) -> bool:
        """More pages than `max_pages` of the revision: allowed up to `untested_pages`, but the user is asked."""
        return len(p.fpga_pages(image.fpga)) > (device.revision.max_pages or 0)

    def program(self, device: DetectedDevice, image: Image, progress: Progress) -> WriteReport:
        """Write the image, then the controller if there is one, and restart the box if it is an SD8 or SD16. The order of the pages protects them from a
        fault of the board: sdx_protocol.py."""
        self.validate(device, image)
        jobs = [("Writing firmware", pg, d) for pg, d in p.send_order(p.fpga_pages(image.fpga))]
        if image.controller is not None:
            jobs += [("Writing controller firmware", pg, d) for pg, d in p.controller_pages(image.controller)]
        return self._write_blocks(device, jobs, progress, restart=(device.raw.vid, device.raw.pid) in MEASURED)
