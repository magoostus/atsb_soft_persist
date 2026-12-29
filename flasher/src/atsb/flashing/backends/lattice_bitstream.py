# Copyright (c) 2026 Rieger Gergő and the ATSB contributors
"""A bitstream for the Lattice FPGA of the newer boxes: which FPGA it is for, and how it lies in the external flash. Pure functions, no I/O."""
from __future__ import annotations

import struct

from .sdx_protocol import PAGE

HEAD = 0x400        # the preamble is looked for so far, and so is every name that stands in front of it


def bitstream_idcode(bit: bytes) -> int | None:
    """The FPGA a Lattice bitstream is made for, None if it is none."""
    start = bit.find(b"\xff\xff\xbd\xb3", 0, HEAD)
    at = bit.find(b"\xe2\0\0\0", start, start + 0x40) if start >= 0 else -1
    return struct.unpack_from(">I", bit, at + 4)[0] if 0 <= at <= len(bit) - 8 else None


def record(bit: bytes, length_in_front: bool = True) -> bytes:
    """A bitstream as the box finds it in the external flash: its length, itself, and 0xFF up to a whole block. `length_in_front`: not on the
    DL8, whose FPGA reads the flash from its first byte."""
    data = (struct.pack(">I", len(bit)) if length_in_front else b"") + bit
    return data + b"\xff" * (-len(data) % PAGE)
