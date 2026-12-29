#!/usr/bin/env python3
# Copyright (c) 2026 Rieger Gergő and the ATSB contributors
# SPDX-License-Identifier: GPL-3.0-only
"""How much stack a finished program of the controller can need, against what its RAM leaves. Stops the build when it is too little.

One kind of the S32 has about 20 KB of RAM, and a stack that runs into the variables shows on nothing but a box that behaves strangely. The answer is an upper bound, read from the
machine code: the deepest chain of calls of the main program, and on top of it every interrupt and fault handler once. A call through a pointer counts as the deepest function whose
address the program holds anywhere. Recursion has no bound and is refused; one through a pointer is not seen.

    stack_check.py <program.elf>
"""
import re
import struct
import subprocess
import sys
import tempfile
from pathlib import Path

CROSS = "arm-none-eabi-"
VECTORS = 16 + 68
CALL = re.compile(r"blx?(eq|ne|cs|cc|mi|pl|vs|vc|hi|ls|ge|lt|gt|le)?(\.[nw])?")     # and not ble, bls, blt
EXCEPTION = 32 + 4                                        # what the Cortex-M3 stores by itself, and its filling up to 8 bytes


def run(tool, *args):
    return subprocess.run([CROSS + tool, *map(str, args)], check=True, capture_output=True, text=True).stdout


def registers(text):
    """How many registers stand in {r4, r5-r7, lr}."""
    count = 0
    for part in re.search(r"\{(.*)\}", text)[1].split(","):
        first, _, last = part.strip().partition("-")
        count += int(last[1:]) - int(first[1:]) + 1 if last else 1
    return count


def functions(listing):
    """{address: (name, bytes of its own frame, addresses it calls, whether it calls through a pointer)}"""
    found, at = {}, None
    for line in listing.splitlines():
        if head := re.match(r"([0-9a-f]+) <(.*)>:$", line):
            at = int(head[1], 16)
            found[at] = [head[2], 0, set(), False]
            continue
        step = re.match(r" *[0-9a-f]+:\t(\S+)\s*([^@;]*)", line)
        if not step or at is None:
            continue
        op, args = step.groups()
        entry = found[at]
        if op.startswith("push") or (op.startswith("stmdb") and args.startswith("sp!")):
            entry[1] += 4 * registers(args)
        elif op.startswith("sub") and re.match(r"sp,.*#", args):
            entry[1] += int(re.search(r"#(\d+)", args)[1])
        elif op.startswith("sub") and args.startswith("sp"):
            sys.exit(f"{entry[0]}: a frame whose size only the run knows")
        elif push := re.search(r"\[sp, #-(\d+)\]!", args):
            entry[1] += int(push[1])
        elif op.startswith("blx") or (op.startswith("bx") and not args.startswith("lr")):
            entry[3] = True
        if op.startswith(("b", "cb")) and (goal := re.search(r"([0-9a-f]{7,8}) <", args)):
            goal = int(goal[1], 16)
            if goal != at or CALL.fullmatch(op):                          # a jump to the own start is a loop, a call of it is recursion
                entry[2].add(goal)
    for entry in found.values():
        entry[2] &= found.keys()                                          # a jump inside a function leads to no start of one
    return found


def check(elf):
    code = functions(run("objdump", "-d", "-C", "--no-show-raw-insn", elf))
    with tempfile.TemporaryDirectory() as folder:
        raw = Path(folder) / "raw"
        run("objcopy", "-O", "binary", elf, raw)
        data = raw.read_bytes()
    words = struct.unpack(f"<{len(data) // 4}I", data[:len(data) // 4 * 4])
    handlers = {w & ~1 for w in words[2:VECTORS]} & code.keys()
    held = {w & ~1 for w in words[VECTORS:] if w & 1} & code.keys()

    def depth(at, above=()):
        if at in above:
            sys.exit(f"recursion: {code[at][0]}")
        _, frame, calls, pointer = code[at]
        goals = calls | {x for x in held if pointer and x not in (*above, at)}
        return frame + max((depth(x, (*above, at)) for x in goals), default=0)

    main = depth(words[1] & ~1)
    need = main + sum(depth(x) + EXCEPTION for x in handlers)
    symbols = {name: int(value, 16) for value, _, name in (x.split() for x in run("nm", elf).splitlines() if len(x.split()) == 3)}
    free = symbols["_estack"] - symbols["_ebss"]
    used = symbols["_ebss"] - 0x20000000
    print(f"{Path(elf).name}: RAM {used} of {symbols['_estack'] - 0x20000000} bytes, {free} left for the stack, {need} needed at most "
          f"({main} by the program, the rest by {len(handlers)} handlers)")
    return need <= free


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    sys.exit(0 if check(sys.argv[1]) else "the stack does not fit into the RAM")
