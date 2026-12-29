#!/usr/bin/env python3
# Copyright (c) 2026 S32 AoIP port contributors
# Copyright (c) 2026 Rieger Gergő and the OpenStagebox contributors
# License: PolyForm Noncommercial 1.0.0.
"""The deepest that the stack of the Cortex-M3 program can get, on any way through it, from its machine code: the main program and on top of it the one interrupt, SysTick.

usage: check_stack.py <prefix of the tools> <program.elf> <bytes that there are>

What boxes/behringer-sd16/aoip/fw/check_stack.py does for the other processor: every branch and every call is followed, whether its condition can be true or not, so the result is never too
small. That works because the program has no recursion and no call through a pointer, and because each function moves sp by constants and under no condition; whatever breaks one of these is an
error here, and so is a branch or a use of sp that this file does not know. A crash does not count: its handler begins the stack anew. Nothing in the box would notice an overflow, the stack would grow into the variables below it."""
import re
import subprocess
import sys

FRAME = 36                               # what the processor saves for an interrupt, 8 registers and 4 bytes to align them
MAIN, INTERRUPT = 'Reset_Handler', 's32_systick_isr'
CONDITIONS = 'eq|ne|cs|hs|cc|lo|mi|pl|vs|vc|hi|ls|ge|lt|gt|le'
NO_BRANCH = 'bfc', 'bfi', 'bic', 'bics', 'bkpt'                  # all others that begin with b are taken for one


def load(cross, elf):
    """{address: (instruction, operands, next address, function)}, and the address of each function."""
    text = subprocess.run([cross + 'objdump', '-d', '--no-show-raw-insn', elf], capture_output=True, text=True, check=True).stdout
    code, starts, name, last = {}, {}, None, None
    for line in text.splitlines():
        if m := re.match(r'([0-9a-f]+) <(.+)>:', line):
            name, last = m[2], None
            starts[name] = int(m[1], 16)
        elif (m := re.match(r'\s*([0-9a-f]+):\t(\S+)\s*([^@;<]*)', line)) and not m[2].startswith('.'):
            at = int(m[1], 16)
            code[at] = [m[2].removesuffix('.n').removesuffix('.w'), m[3].strip().replace(' ', ''), None, name]
            if last is not None:
                code[last][2] = at
            last = at
        else:
            last = None                  # a table or a constant: nothing runs into it
    return code, starts


def plain(op):
    """The instruction without its condition, and whether it has one. Of `muls` and the like it cuts a piece off too: they change neither the way nor sp, so nobody asks for their name."""
    m = re.fullmatch(rf'(\w+?)({CONDITIONS})', op)
    return (m[1], True) if m and op not in NO_BRANCH and op != 'svc' else (op, False)


def registers(operands):
    """Bytes of a list {r4, r5, lr}, and whether it has pc."""
    names = operands[operands.index('{') + 1:operands.index('}')].split(',')
    assert not any('-' in n for n in names), operands
    return 4 * len(names), 'pc' in names


def moved(op, args):
    """(bytes that an instruction takes from the stack, whether it returns). None: sp is set to something that is no constant."""
    if op == 'push' or (op == 'stmdb' and args.startswith('sp!')):
        return registers(args)[0], False
    if op == 'pop' or (op in ('ldmia', 'ldmfd') and args.startswith('sp!')):
        n, back = registers(args)
        return -n, back
    if m := re.fullmatch(r'(?:r\w+|lr|ip|sl|fp)(?:,\w+)?,\[sp,#-(\d+)\]!', args):
        return int(m[1]), False
    if m := re.fullmatch(r'(\w+)(?:,\w+)?,\[sp\],#(\d+)', args):
        return -int(m[2]), m[1] == 'pc'
    if (op in ('add', 'addw', 'sub', 'subw')) and (m := re.fullmatch(r'sp,(?:sp,)?#(\d+)', args)):
        return int(m[1]) * (1 if op.startswith('sub') else -1), False
    if (args.startswith('sp,') and op not in ('cmp', 'tst', 'str', 'strd')) or re.search(r'sp!|\[sp[^]]*\]!|\[sp\],', args):
        return None
    return 0, False


class Depth:
    def __init__(self, code, starts):
        self.code, self.starts, self.known, self.busy = code, starts, {}, set()

    def fail(self, at, why):
        op, args, _, name = self.code[at]
        sys.exit(f'stack: {at:x} in {name}: {op} {args}: {why}')

    def table(self, at):
        """Whether the jump at `at` takes its target from the table of a `switch`: one that lies in the function, whose address the instruction before it has made from pc."""
        op, args, _, _ = self.code[at]
        if op in ('tbb', 'tbh'):
            return args.startswith('[pc,')
        m = re.fullmatch(r'pc,\[(\w+),\w+,lsl#2\]', args) if op == 'ldr' else None
        before = next((self.code[a] for a in (at - 2, at - 4) if a in self.code), None)
        return bool(m and before and before[0] in ('add', 'addw') and before[1].startswith(f'{m[1]},pc,#'))

    def of(self, entry):
        """Bytes below the sp of the caller that the function at `entry` can reach, and the functions on the way there."""
        if entry in self.known:
            return self.known[entry]
        if entry in self.busy:
            self.fail(entry, 'recursion')
        self.busy.add(entry)
        here, worst, way, depth, todo, tables = self.code[entry][3], 0, [], {}, [(entry, 0)], []
        while todo:
            at, sp = todo.pop()
            if at in depth:
                if depth[at] != sp:
                    self.fail(at, f'reached with {depth[at]} and with {sp} bytes in use')
                continue
            depth[at] = sp
            op, args, after, _ = self.code[at]
            base, conditional = plain(op)
            following = [after]
            taken = moved(base, args)
            if taken is None or (base == 'msr' and args.lower().startswith(('msp', 'psp')) and here != MAIN):
                self.fail(at, 'sp is set')
            if conditional and taken[0] and not taken[1]:
                self.fail(at, 'sp moves under a condition')
            sp += taken[0]
            if sp > worst:
                worst, way = sp, []
            if taken[1] or (base == 'bx' and args == 'lr'):
                if sp:
                    self.fail(at, f'returns with {sp} bytes in use')
                following = [after] if conditional else []
                sp = depth[at]           # on the other way it has not happened
            elif base in ('b', 'bl', 'cbz', 'cbnz'):
                conditional = conditional or base in ('cbz', 'cbnz')
                target = int(args.split(',')[-1], 16)
                if base == 'bl' or self.code[target][3] != here:           # a call, or a jump that ends this function with another one
                    below, there = self.of(target)
                    if sp + below > worst:
                        worst, way = sp + below, there
                    following = [after] if base == 'bl' or conditional else []
                else:
                    following = [target] + ([after] if conditional else [])
            elif self.table(at):
                if tables and tables[-1] != sp:
                    self.fail(at, 'two tables with another stack each')
                tables.append(sp)
                following = []
            elif base in ('blx', 'bx') or args.startswith('pc,') or 'pc}' in args:
                self.fail(at, 'a call through a pointer')
            elif base in ('svc', 'tbb', 'tbh') or (base.startswith('b') and base not in NO_BRANCH):
                self.fail(at, 'a branch that nobody follows here')
            elif op == 'udf':
                following = []
            todo += [(n, sp) for n in following if n is not None]
            if not todo and tables:      # the places that only the table of a `switch` leads to: all with the stack that it had
                rest = [a for a, c in self.code.items() if c[3] == here and a >= entry and a not in depth]
                todo = [(min(rest), tables[-1])] if rest else []
        self.busy.discard(entry)
        self.known[entry] = worst, [f'{here} {max(depth.values())}'] + way
        return self.known[entry]


def main():
    cross, elf, room = sys.argv[1], sys.argv[2], int(sys.argv[3])
    code, starts = load(cross, elf)
    depth = Depth(code, starts)
    most, path = depth.of(starts[MAIN])
    interrupt = FRAME + depth.of(starts[INTERRUPT])[0] if INTERRUPT in starts else 0
    print(f'stack: {most + interrupt} of {room} bytes at most, {interrupt} of them for the interrupt, by {" > ".join(path)}')
    if most + interrupt > room:
        sys.exit(f'{elf}: the stack does not fit')


if __name__ == '__main__':
    main()
