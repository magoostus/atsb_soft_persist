"""USB update protocol of the stageboxes that take their firmware in blocks of 2 KB, first read on the SD8 and SD16: pure functions, no I/O. The
blocks, reports and controller programs are those of every box; the page order and the length limit only those of the types with the Xilinx FPGA.

The only implementation of this protocol in the project.
tests/test_protocol.py checks it against the reports of the flasher that programmed a real revision A
SD8. Memory rule of revision A: boxes/behringer-sd8/docs/flash-memory.md.

  Output report: 64 bytes, report ID 0 included:
      00 'F' '*' page_lo page_hi chunk(0..35) data[57] 00
  A page is 2048 bytes + checksum (u16 LE) + 2 bytes of padding = 36 chunks of 57 bytes.
  Acknowledge: 'F' '+' page_lo page_hi.   End and restart: 00 'F' '*' 'G' 00 FF.
"""
from __future__ import annotations

import struct

FPGA_PAGE_BASE = 0x1000
CONTROLLER_PAGE_BASE = 4
CONTROLLER_SIZE = 0x3000                      # SD8, SD16, S32 and DL32
CONTROLLER_SIZES = {0x2800, CONTROLLER_SIZE, 0x4000}      # and those of the DL8, and of the S16 and DL16
PAGE = 0x800
CHUNK = 57
CHUNKS = 36
FINISH = bytes(1) + b"F*G\x00\xff" + bytes(58)

# Revision A update mode. A larger length field erases the whole memory, and writing page n also
# ANDs its content into page ghost_page(n). Both are neutralised by capping the length field (the
# FPGA ignores it) and by ordering the pages.
PLAIN_PAGES = 250          # up to here, the manufacturer's own order is used
LENGTH_CAP = 510716        # largest length field known not to erase everything


def checksum(page: bytes) -> int:
    """The sum that the box works out over a page. It writes nothing of a page with another one."""
    c = 0
    for i, b in enumerate(page):
        x = i ^ c
        t = (x * 2) if (c & 0x8000) else ((~x) * 2 + 1)
        c = (t + b) & 0xFFFF
    return c


def page_reports(number: int, data: bytes) -> list[bytes]:
    """The reports that carry one page, in their order. A shorter page is filled with zeros."""
    if len(data) > PAGE:
        raise ValueError("page too long")
    body = data.ljust(PAGE, b"\0")
    body += struct.pack("<HH", checksum(body), 0)
    return [(struct.pack("<B2sHB", 0, b"F*", number, c) + body[c * CHUNK:(c + 1) * CHUNK]).ljust(64, b"\0")
            for c in range(CHUNKS)]


def is_ack(report: bytes, number: int) -> bool:
    """The box confirms page `number`, not another one: a late answer to the page before counts for nothing."""
    if report[:1] == b"\0":           # some systems keep the report ID
        report = report[1:]
    return report[:4] == struct.pack("<2sH", b"F+", number)


def fpga_pages(image: bytes) -> list[tuple[int, bytes]]:
    """(page number, data) in natural order. Page 0 starts with the length field."""
    length = len(image) if len(image) + 4 <= PLAIN_PAGES * PAGE else min(len(image), LENGTH_CAP)
    stream = struct.pack(">I", length) + image
    return [(FPGA_PAGE_BASE + i // PAGE, stream[i:i + PAGE]) for i in range(0, len(stream), PAGE)]


def ghost_page(n: int) -> int:
    """Page also written, by AND, when page n is written on revision A."""
    return ((n >> 4) & 0xF) << 5 | (n & 0x1F)


def _depth(n: int, total: int) -> int:
    d = 0
    while (g := ghost_page(n)) != n and g < total:
        n, d = g, d + 1
    return d


def send_order(pages: list[tuple[int, bytes]]) -> list[tuple[int, bytes]]:
    """Every page goes before the page it damages, whose own write erases the damage.
    Page 0 is also sent first, as in every validated programming run."""
    if len(pages) <= PLAIN_PAGES:
        return pages
    total = len(pages)
    rank = sorted(range(total), key=lambda n: (-_depth(n, total), n))
    return [pages[0]] + [pages[n] for n in rank]


def controller_pages(blob: bytes) -> list[tuple[int, bytes]]:
    """(page number, data) of the controller program out of an official update. Raise ValueError for a size that no update of these boxes has: the update
    mode lies in the same memory."""
    if len(blob) not in CONTROLLER_SIZES:
        raise ValueError("no controller program of these boxes has this size")
    return [(CONTROLLER_PAGE_BASE + k, blob[k * PAGE:(k + 1) * PAGE]) for k in range(len(blob) // PAGE)]


def strip_bit_header(data: bytes) -> bytes:
    """Raw configuration stream of a Xilinx .bit file (or the data itself if it has no header)."""
    if data[:2] != b"\x00\x09":
        return data
    p = 13
    while p < len(data):
        key, p = data[p], p + 1
        if key == ord("e"):
            n = struct.unpack_from(">I", data, p)[0]
            raw = data[p + 4:p + 4 + n]
            if len(raw) != n:
                raise ValueError("truncated .bit file")
            return raw
        p += 2 + struct.unpack_from(">H", data, p)[0]
    raise ValueError("invalid .bit file")


def _sync(data: bytes) -> int:
    """Where the sync word of a Xilinx configuration stream is, -1 if there is none. The FPGA skips whatever stands before it."""
    return data.find(b"\xaa\x99", 0, 0x200)


def possible_starts(data: bytes) -> set[int]:
    """Where a file whose hash is known may begin in `data`, for whoever looks for one: at its first byte or, because bytes in front change the hash and
    nothing for a Xilinx FPGA, up to 32 bytes before the sync word. The original updates 3.1 and our images have it at byte 32."""
    sync = _sync(data)
    return {0, *range(max(0, sync - 32), sync + 1)}


def xilinx_idcode(image: bytes) -> int | None:
    """The FPGA a Xilinx configuration stream is made for, None if it is none."""
    i = _sync(image)
    j = image.find(b"\x31\xc2", i, i + 0x100) if i >= 0 else -1
    return struct.unpack_from(">I", image, j + 2)[0] if 0 <= j <= len(image) - 6 else None
