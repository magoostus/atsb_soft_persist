#!/usr/bin/env python3
# Copyright (c) 2026 Rieger Gergő and the ATSB contributors
# SPDX-License-Identifier: GPL-3.0-only
"""stack_check.py on small programs made here: the sum of a chain of calls and a handler, a RAM that is too small, a loop to the own start, and recursion."""
import subprocess
import sys
import tempfile
from pathlib import Path

from stack_check import CROSS, EXCEPTION, VECTORS

TOOLS = Path(__file__).resolve().parent
SOURCE = """
.syntax unified
.cpu cortex-m3
.thumb
.word _estack, main, handler
.rept {unused}
.word 0
.endr
.type main, %function
main: push {{r4, lr}}
 bl walk
 pop {{r4, pc}}
.type walk, %function
walk: push {{r4-r7, lr}}
 sub sp, #100
 cmp r0, #0
 {step} walk
 add sp, #100
 pop {{r4-r7, pc}}
.type handler, %function
handler: push {{r4, lr}}
 pop {{r4, pc}}
"""
NEEDED = 8 + 20 + 100 + 8 + EXCEPTION


def check(folder, step, free):
    """Exit code and words of the tool for a program whose function `walk` ends in `step`, with `free` bytes for the stack."""
    (folder / "p.s").write_text(SOURCE.format(step=step, unused=VECTORS - 3))
    subprocess.run([CROSS + "as", "-o", folder / "p.o", folder / "p.s"], check=True)
    subprocess.run([CROSS + "ld", "-Ttext=0x08002000", "-e", "0x08002000", "--defsym=_ebss=0x20000100", f"--defsym=_estack={0x20000100 + free}", "-o", folder / "p.elf", folder / "p.o"], check=True)
    r = subprocess.run([sys.executable, TOOLS / "stack_check.py", folder / "p.elf"], capture_output=True, text=True)
    return r.returncode, r.stdout + r.stderr


def main():
    with tempfile.TemporaryDirectory() as d:
        d = Path(d)
        for step, free, right, words in (("bne", NEEDED, True, f"{NEEDED} needed at most"), ("bne", NEEDED - 4, False, "does not fit"),
                                         ("blt", NEEDED, True, f"{NEEDED} needed at most"), ("bl", 0x4000, False, "recursion: walk"), ("it ne\n blne", 0x4000, False, "recursion: walk")):
            status, text = check(d, step, free)
            assert (status == 0) is right and words in text, (step, free, status, text)
    print("stack check: the sum is right, too little RAM and recursion are refused")


if __name__ == "__main__":
    main()
