#!/usr/bin/env python3
# Copyright (c) 2026 S32 AoIP port contributors
# License: PolyForm Noncommercial 1.0.0.
"""check_stack.py on small programs whose depth is known, and on those that it must refuse.
usage: test_check_stack.py <prefix of the tools> <folder for the files>"""
import subprocess
import sys
from pathlib import Path

cross, folder = sys.argv[1], Path(sys.argv[2])
folder.mkdir(parents=True, exist_ok=True)
CHECK = Path(__file__).resolve().parent.parent / 'check_stack.py'
HEAD = '.syntax unified\n.cpu cortex-m3\n.thumb\n'


def run(functions, room=200):
    """Exit code and text of the check for a program of these functions, {name: lines}."""
    source, elf = folder / 'prog.S', folder / 'prog.elf'
    source.write_text(HEAD + ''.join(f'.global {n}\n.type {n},%function\n.thumb_func\n{n}:\n{body}\n' for n, body in functions.items()))
    subprocess.run([cross + 'gcc', '-mcpu=cortex-m3', '-mthumb', '-nostdlib', '-static', '-Wl,-e,Reset_Handler', '-Wl,-Ttext=0x08000000', '-o', elf, source], check=True)
    out = subprocess.run([sys.executable, CHECK, cross, elf, str(room)], capture_output=True, text=True)
    return out.returncode, out.stdout + out.stderr


START = 'bl main\n1: b 1b'
LEAF = 'push {r4, lr}\nsub sp, #40\nadd sp, #40\npop {r4, pc}'
MAIN = 'push {r4, r5, r6, lr}\ncbz r0, 1f\nbl leaf\n1: pop {r4, r5, r6, pc}'

code, said = run({'Reset_Handler': START, 'main': MAIN, 'leaf': LEAF})
assert code == 0 and 'stack: 64 of 200' in said and 'main 16 > leaf 48' in said, said
code, said = run({'Reset_Handler': START, 'main': MAIN, 'leaf': LEAF}, 63)
assert code != 0 and 'does not fit' in said, said
code, said = run({'Reset_Handler': START, 'main': MAIN, 'leaf': LEAF, 's32_systick_isr': 'push {r4, r5}\npop {r4, r5}\nbx lr'})
assert code == 0 and 'stack: 108 of 200 bytes at most, 44 of them for the interrupt' in said, said
# The end of a function that is a jump to another one: its own stack is free by then. A return under a condition, and the cases of a table.
code, said = run({'Reset_Handler': START, 'main': 'push {r4, r5, r6, lr}\npop {r4, r5, r6, lr}\nb.w leaf', 'leaf': LEAF})
assert code == 0 and 'stack: 48 of 200' in said, said
code, said = run({'Reset_Handler': START, 'main': 'push {r4, lr}\ncmp r0, #0\nit eq\npopeq {r4, pc}\nbl leaf\npop {r4, pc}', 'leaf': LEAF})
assert code == 0 and 'stack: 56 of 200' in said, said
code, said = run({'Reset_Handler': START, 'main': 'push {r4, lr}\ntbb [pc, r0]\n2: .byte (3f-2b)/2, (4f-2b)/2\n.p2align 1\n3: pop {r4, pc}\n4: bl leaf\npop {r4, pc}', 'leaf': LEAF})
assert code == 0 and 'stack: 56 of 200' in said, said
# A call under a condition counts like any other one, and so does a jump into another function.
code, said = run({'Reset_Handler': START, 'main': 'push {r4, lr}\ncmp r0, #0\nit eq\nbleq leaf\npop {r4, pc}', 'leaf': LEAF})
assert code == 0 and 'stack: 56 of 200' in said and 'main 8 > leaf 48' in said, said
code, said = run({'Reset_Handler': START, 'main': 'cmp r0, #0\nbne.w leaf\nbx lr', 'leaf': LEAF})
assert code == 0 and 'stack: 48 of 200' in said, said
# The other form of a table: its address is made right before the jump. Without that it could be a table of functions.
SWITCH = 'push {{r4, lr}}\n{}\nldr.w pc, [r1, r0, lsl #2]\n.p2align 2\n2: .word 3f + 1, 4f + 1\n3: pop {{r4, pc}}\n4: bl leaf\npop {{r4, pc}}'
code, said = run({'Reset_Handler': START, 'main': '.p2align 2\n' + SWITCH.format('adr.w r1, 2f'), 'leaf': LEAF})
assert code == 0 and 'stack: 56 of 200' in said, said
for body, why in (('push {lr}\nbl main\npop {pc}', 'recursion'), ('push {lr}\nblx r3\npop {pc}', 'through a pointer'), ('mov sp, r3\nbx lr', 'sp is set'), ('push {r4, lr}\nbx lr', 'returns with 8'),
                  ('push {lr}\ncmp r0, #0\nit ne\nblxne r3\npop {pc}', 'through a pointer'), ('cmp r0, #0\nit ne\nbxne r3\nbx lr', 'through a pointer'),
                  ('ldr.w pc, [r3]', 'through a pointer'), (SWITCH.format('nop').replace('bl leaf', 'nop'), 'through a pointer'), ('ldmia r3!, {r4, pc}', 'through a pointer'),
                  ('svc #0\nbx lr', 'nobody follows'), ('cmp r0, #0\nit ne\nsubne sp, #8\nbx lr', 'under a condition'), ('ldmdb sp!, {r4, r5}\nbx lr', 'sp is set'), ('msr msp, r0\nbx lr', 'sp is set')):
    code, said = run({'Reset_Handler': START, 'main': body})
    assert code != 0 and why in said, (why, said)
print('check_stack: depths of small programs right, calls under a condition too; recursion, calls through pointers, unbalanced returns and unknown branches refused')
