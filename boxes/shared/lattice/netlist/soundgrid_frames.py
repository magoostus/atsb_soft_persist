# Copyright (c) 2026 Rieger Gergő and the OpenStagebox contributors
"""soundgrid_frames.py SOURCE BOX LOG FILE: audio both ways for a box with ATSB for SoundGrid, as a file of frames for side_by_side.py --frames.
LOG is the yosys.log of its build: the Ethernet address of the box, to which the frames go, is made of two definitions there.

The orders of the controller are those of the scenario `as-built` of the SoundGrid tests in SOURCE: two configurations, then gain and 48 V asked for. The audio server between them sends what the
box is configured to play. bench.v does not wait for an answer, so every frame has a fixed time here, with room for the answer; the program in the box must be the one of those tests, with
their short waits (README.md). A wrong guess of a time makes a gap in the sound, which both circuits get."""
import os
import re
import struct
import sys
from pathlib import Path

FIRST, ANSWER, RATE = 9.0, 0.7, 48000                    # ms until the box is on the network; ms for each answer
SWITCH = 1024 / 48                                       # ms until a configuration runs: 512 samples, to the next multiple of 512; twice as long as at the least


def number(log):
    """What the FPGA gives as its number (../rtl/xilinx_parts.v, DNA_PORT), from the definitions of the build. Builds up to SoundGrid 1.7.0 have no ADDRESS_GROUP."""
    group, unit = (re.search(rf"-D{name}=(\d+)", log) for name in ("ADDRESS_GROUP", "UNIT"))
    return 0x0A75B0000000000 + 256 * int(group[1] if group else 0) + int(unit[1])


def main(source, box, log, out):
    """Writes the file `out` for a box, from the scenario in the repository `source`."""
    root = Path(source); tests = root / "boxes/behringer-sd16/soundgrid/tests/sim"
    inputs = re.search(r"#define BOX_INPUTS\s+(\d+)", (root / f"boxes/shared/lineup/{box}.h").read_text())[1]
    os.environ.update(BOX=box, INPUTS=inputs)            # box.py and rates.py read them as they are loaded
    sys.path[:0] = [str(tests), str(root / "tools/diagnostics")]; sys.dont_write_bytecode = True
    import markers
    import rates
    import scenarios
    import sg_frames
    sg_frames.DNA = number(Path(log).read_text())        # not the number of the simulations
    mac = sg_frames.dna_mac(0x3D if inputs == "32" else 0x3B)
    t, frames, runs = FIRST, [], []                      # runs: (token, from when, until)
    for name, frame, wait in scenarios.STREAMING["as-built"][0](mac):
        if frame is markers.PAUSE: t += wait / 10; continue
        if not isinstance(frame, bytes): raise SystemExit(f"STOP: the scenario has an order that is not known here: {name}")
        frames.append((t, frame)); t += ANSWER
        if name.startswith("activate_config"):
            token = int(name.split()[1], 16)
            if runs: runs[-1][2] = t + SWITCH
            runs.append([token, t + (SWITCH if runs else 0), None])
    runs[-1][2] = end = t + 8
    for token, begin, until in runs:
        for date in range(int(begin * RATE / 1000) & ~15, int(until * RATE / 1000), 16):
            for source_mac, stream, pairs in rates.RX:
                samples = b"".join(struct.pack("<f", ((c + 1) << 12 | date + k & 0xFFF) / (1 << 23)) for c in range(len(pairs)) for k in range(16))
                body = mac + source_mac + b"\x89\x08" + bytes([1, 5, 3, 0, 1, 0x10, 1, 0, 1]) + bytes(5) + struct.pack("<I", token) + bytes(8) + struct.pack("<IHH", date, 16, stream) + samples
                frames.append(((date + 18) * 1000 / RATE, body))
    frames.sort(key=lambda x: x[0])
    with open(out, "w") as f:
        for at, frame in frames: f.write((struct.pack(">IHB", round(at * 1e5), max(len(frame), 60), 0) + frame.ljust(60, b"\0")).hex(" ") + "\n")
        f.write("00 " * 7 + "\n")
    print(f"{out}: {len(frames)} frames, the last at {end:.0f} ms")


if __name__ == "__main__":
    if len(sys.argv) != 5: sys.exit(__doc__)
    main(*sys.argv[1:])
