# Copyright (c) 2026 Rieger Gergő and the OpenStagebox contributors
"""Finds the program in the block RAMs of a finished netlist, word for word, and puts another one there, for a run in which the hardware shall do what the real program does only after seconds
and with a network around it.

Which block RAM holds which bits of which .hex file is not taken from names alone: the program of the build must be found there first, bit for bit. The circuit itself stays as it is."""
from pathlib import Path


def words(path):
    """The words of 36 bits of a .hex file, as numbers."""
    return [int(x, 16) for x in Path(path).read_text().split()]


def slices(data, wide):
    """What the block RAMs of one memory hold, each 9, 18 or 36 bits (`wide` groups of 9) of every word, as cells of 9 bits."""
    out = []
    for first in range(0, 4, wide):
        cells = [w >> 9 * (first + k) & 0x1FF for w in data for k in range(wide)]
        out.append(cells + [0] * (2048 - len(cells)))
    return out


def moving(data):
    """The numbers of the bits that are not the same in every word."""
    some, every = 0, (1 << 36) - 1
    for w in data: some |= w; every &= w
    return [i for i in range(36) if (some ^ every) >> i & 1]


def nibbles(data, bits):
    """One block RAM of 4 bits a word with the bits `bits`, two words in a cell. yosys makes it of a memory whose other bits never change, and leaves those out."""
    four = [sum((w >> b & 1) << i for i, b in enumerate(bits)) for w in data]
    cells = [four[i] | four[i + 1] << 4 for i in range(0, len(four), 2)]
    return cells + [0] * (2048 - len(cells))


def held(cell):
    """The 2,048 cells of a DP16KD by its INITVAL parameters."""
    p, out = cell["parameters"], []
    for i in range(64):
        v = int(p.get(f"INITVAL_{i:02X}", "0").replace("x", "0"), 2)
        for j in range(16): out += [v >> 20 * j & 0x1FF, v >> 20 * j + 9 & 0x1FF]
    return out


def put(cell, data):
    """The reverse of held()."""
    for i in range(64):
        row = data[32 * i:32 * i + 32]
        cell["parameters"][f"INITVAL_{i:02X}"] = "".join(f"00{row[2 * j + 1]:09b}{row[2 * j]:09b}" for j in range(15, -1, -1))


def find(cells, folder):
    """{file: (block RAMs, what they get for given words)} for every fw*.hex of `folder`. Each must be found once and whole, so this is the proof that the netlist holds that program, the words
    that no run reads included. None for a file with the same word everywhere: yosys makes no memory of it."""
    rams, out = {}, {}
    for name, c in cells.items():
        if c["type"] == "DP16KD": rams.setdefault(name.rsplit(".", 2)[0], []).append(name)
    files = sorted(p.name for p in Path(folder).glob("fw*.hex"))
    if not files: raise SystemExit(f"STOP: no fw*.hex in {folder}")
    for f in files:
        data, bits, found = words(Path(folder) / f), moving(words(Path(folder) / f)), []
        if not bits: out[f] = None; continue
        for names in rams.values():
            names.sort(key=lambda n: int(n.rsplit(".", 1)[1])); now = [held(cells[n]) for n in names]; wide = 4 // len(names) if len(names) in (1, 2, 4) else 0
            if wide and len(data) * wide <= 2048 and now == slices(data, wide): found.append((names, lambda w, wide=wide: slices(w, wide)))
            if len(names) == 1 and len(bits) == 4 and now[0] == nibbles(data, bits): found.append((names, lambda w, bits=bits: [nibbles(w, bits)]))
        if len(found) != 1: raise SystemExit(f"STOP: {f} is in {len(found)} memories of the netlist, not in one: a word is wrong, its bits lie in another way there, or it is another build")
        out[f] = found[0]
    return out


def exchange(cells, old, new):
    """Replaces the program of the folder `old` by that of `new` in `cells`."""
    places = find(cells, old)
    for f, place in places.items():
        if not (Path(new) / f).exists(): raise SystemExit(f"STOP: {new} has no {f}: that program was built for another box")
        data, other = words(Path(old) / f), words(Path(new) / f)
        if len(data) != len(other): raise SystemExit(f"STOP: {f} has {len(data)} words in the build and {len(other)} in the other program")
        if place is None:
            if data != other: raise SystemExit(f"STOP: {f} is the same word everywhere in the build, so the circuit has no memory for it, and the other program needs one: take a smaller one")
            continue
        fixed = (1 << 36) - 1 - sum(1 << i for i in moving(data))        # bits that a memory of 4 bits a word does not have
        if len(place[0]) == 1 and len(moving(data)) == 4 and any((w ^ data[0]) & fixed for w in other):
            raise SystemExit(f"STOP: the netlist keeps 4 bits of {f}, the others are always the same, and the other program needs more of them")
        for n, v in zip(place[0], place[1](other)): put(cells[n], v)
    return list(places)
