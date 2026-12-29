#!/usr/bin/env python3
"""Size that a .bit file takes in the configuration flash of a box with the Xilinx FPGA (SD8, SD16, and the older S16, S32, DL16 and DL32), and whether
it may be programmed: boxes/<box>/box.json says how large an image has been proven there (max_pages).

usage: image_size.py <top.bit> <box>     exit code 0: usable; 1: too large, 3: larger than any proven image, or where none is proven than the official one
"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
OFFICIAL = 250          # pages of the official image of the SD8, SD16, DL16 and DL32 with this FPGA: known to fit, whatever else lies in the flash
MOST = 290              # pages. No update mode of these boxes was seen to take more: SD8, SD16, and an old DL32 (boxes/midas-dl32/docs/preamps-of-the-old-revision.md)
sys.path.insert(0, str(ROOT / "flasher/src"))
from atsb.flashing.backends import sdx_protocol as p  # noqa: E402

box = json.loads((ROOT / "boxes" / sys.argv[2] / "box.json").read_text("utf-8"))
image = p.strip_bit_header(Path(sys.argv[1]).read_bytes())
fits = [r for r in box["revisions"] if int(r.get("fpga_idcode", "0"), 16) == p.xilinx_idcode(image)]        # the type of the box with this FPGA
# None: no size proven on it. With `untested_pages`, max_pages is the size of the original or of a test version.
proven = max((r.get("max_pages", 0) for r in fits if "untested_pages" not in r), default=0) or None
pages = len(p.fpga_pages(image))
print(f"{sys.argv[1]}: {len(image)} bytes in flash, {pages} pages of 2 KiB "
      f"(proven on hardware: {proven or 'none on this box'})")
if pages > 512:
    sys.exit("image too large for the 1 MiB flash")
if proven is None and pages > MOST:
    sys.exit(f"image too large: {MOST} pages are the most that an update mode of these boxes was seen to take")
if proven is None:
    print("No image has been proven on this box. Its official image is the only size that is known to be right.", file=sys.stderr)
    if pages > OFFICIAL:
        print(f"LARGER THAN THE OFFICIAL IMAGE ({OFFICIAL} pages): nobody knows what lies behind it in the flash. ATSB Flasher warns of it and asks before it writes", file=sys.stderr)
    sys.exit(3 if pages > OFFICIAL else 0)
if pages > proven:
    print("LARGER THAN ANY PROVEN IMAGE: ATSB Flasher refuses it", file=sys.stderr)
    sys.exit(3)
