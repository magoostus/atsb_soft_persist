# Copyright (c) 2026 Rieger Gergő and the OpenStagebox contributors
"""What the finished image holds, cell by cell of the netlist it was made of: the contents of the block RAMs, the start value of every flip-flop and LUT memory, and the table of every LUT.

An image has places, the netlist has names. nextpnr knows both, so the netlist is placed and routed again, with the options of the Makefile. Only if the configuration comes out byte for byte as the
one of the build are its places those of the image. Then each value is read at its place in the unpacked .bit: what ecppack and the marking of the image did is checked with it."""
import itertools
import json
import re
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "check"))
import ecp5_image  # noqa: E402


def options(makefile):
    """The options of nextpnr in the rule of the image, without the files."""
    text = Path(makefile).read_text().replace("\\\n", " ")
    rule = re.search(r"nextpnr-ecp5\s+(.*?)--json", text)
    seed = re.search(r"^SEED \?= (\d+)", text, re.M)
    if not rule or not seed: raise SystemExit(f"STOP: no nextpnr-ecp5 with SEED in {makefile}: its rule has changed, image_values.py has to follow")
    out = rule[1].replace("$(SEED)", seed[1]).split()
    if any("$" in x for x in out): raise SystemExit(f"STOP: options of nextpnr that image_values.py does not know: {' '.join(out)}")
    return out


def by_place(path):
    """The text form of a configuration as {(column, row): {setting: value}} and {number: contents of a block RAM}."""
    tiles, rams, cur, kind = {}, {}, None, None
    for line in open(path):
        w = line.split()
        if not w: continue
        if w[0] == ".tile":
            at = re.match(r"(?:\w+_)?R(\d+)C(\d+):", w[1])
            kind, cur = "tile", tiles.setdefault((int(at[2]), int(at[1])) if at else w[1], {})
        elif w[0] == ".bram_init": kind, cur = "ram", rams.setdefault(int(w[1]), [])
        elif w[0][0] == ".": kind = None
        elif kind == "ram": cur += [int(x, 16) for x in w]
        elif kind == "tile" and w[0] in ("enum:", "word:"): cur[w[1]] = w[2]
    return tiles, rams


def same_table(mode, want, got, nets):
    """Does the table `got` of the image answer to the nets of a LUT as `want` of the netlist does? `nets`: what is on A, B, C, D, None for nothing, which reads as 1. The router
    puts the nets on other pins and turns the table with them, and a net that is on two pins it may bring to one. Which pin it took is not looked at: that some choice fits is asked.
    The carry of a CCU2 also uses the first four values, by A and B alone."""
    names = sorted({n for n in nets if n is not None})
    cases = [dict(zip(names, bits)) | {None: 1} for bits in itertools.product((0, 1), repeat=len(names))]
    index = lambda pins, case, n: sum(case[p] << i for i, p in enumerate(pins[:n]))
    asked = [(case, want >> index(nets, case, 4) & 1, want >> index(nets, case, 2) & 1) for case in cases]
    return any(all(got >> index(pins, case, 4) & 1 == full and (mode != "CCU2" or got >> index(pins, case, 2) & 1 == low) for case, full, low in asked)
               for pins in itertools.product(names + [None], repeat=4))


def values(build, makefile, work):
    """{cell: value} for block RAMs (2,048 numbers of 9 bits), flip-flops ("SET", "RESET") and LUT memories (64 bits, only 0 is understood), and a line that says what was compared."""
    work = Path(work); build = Path(build)
    # Kept from an earlier run in the same folder: routed.json was written together with this top.config.
    same = lambda: (work / "top.config").exists() and (work / "top.config").read_bytes() == (build / "top.config").read_bytes()
    r = None
    if not (same() and (work / "routed.json").exists()):
        log = open(work / "route.log", "w")
        r = subprocess.run(["nice", "-n", "10", "nextpnr-ecp5", *options(makefile), "--json", str(build / "top.json"), "--lpf", str(build / "board.lpf"), "--textcfg", "top.config", "--write", "routed.json"],
                           cwd=work, stdout=log, stderr=log)
    if r and r.returncode: raise SystemExit(f"STOP: nextpnr failed, see {work / 'route.log'}")
    if not same():
        raise SystemExit("STOP: the netlist routed again gives another top.config than the build has: another nextpnr, or top.json is not the netlist of this image")
    text, whole = ecp5_image.unpack(build / "top.bit")
    if not whole: raise SystemExit("STOP: the image packed again from its own text form is another one: there is something in it that ecpunpack does not show")
    (work / "unpacked.config").write_text(text)
    return read(work / "routed.json", work / "unpacked.config")


def added(plain, marked):
    """The settings that the build put into `marked` beside those that nextpnr wrote into `plain`, both the text of a configuration. Stops if one of those is gone. Comments do not count."""
    more, rest = [], iter(marked.splitlines())
    for line in plain.splitlines():
        for other in rest:
            if other == line: break
            more.append(other)
        else: raise SystemExit(f"STOP: marked.config of the build does not have every line of top.config: {line} is lost")
    return [x for x in more + list(rest) if x.strip() and not x.startswith(".comment")]


def packed(build, work):
    """Stops unless the image is, byte for byte behind its comments, what ecppack makes of the configuration of the build, which has everything that nextpnr wrote. This ties every setting and every
    wire of the image to nextpnr, those too that values() does not read. Returns the line that says so, with what the build added on its own."""
    build = Path(build); plain, marked = build / "top.config", build / "marked.config"
    if not marked.exists(): marked = plain
    more = added(plain.read_text(), marked.read_text())
    subprocess.run(["ecppack", "--compress", str(marked), "packed.bit"], cwd=work, check=True, capture_output=True)
    if ecp5_image.stream((Path(work) / "packed.bit").read_bytes()) != ecp5_image.stream((build / "top.bit").read_bytes()):
        raise SystemExit(f"STOP: the image is not what ecppack makes of {marked.name}: a setting or a wire in it is another one than nextpnr wrote")
    return "every wire and setting of the image is as nextpnr wrote it, byte for byte" + (f"; the build added {' '.join(more)}" if more else "")


def read(routed, unpacked):
    """The same from files that are there already."""
    (module,) = json.loads(Path(routed).read_text())["modules"].values()
    tiles, rams = by_place(unpacked)
    out, tables, bad = {}, 0, []
    for name, c in module["cells"].items():
        at = re.fullmatch(r"X(\d+)/Y(\d+)/(\w+)(?:\.(\w+))?", c["attributes"].get("NEXTPNR_BEL", ""))
        if not at: continue
        x, y = int(at[1]), int(at[2]); tile = tiles.get((x, y), {}); p = c["parameters"]
        if c["type"] == "TRELLIS_FF":
            out[name] = tile.get(f"{at[3]}.REG{at[4][-1]}.REGSET", "SET")        # the text form leaves out what is the default of the chip
        elif c["type"] == "DP16KD":
            number = int(c["attributes"]["WID"], 2)
            # Its settings lie one column on, the number from its lowest bit up. That of the fourth block of a tile is spread over two columns, four bits and five, and each shows
            # the bits of the other as 1. A column whose own bits are all 0 has no line.
            first, second = (tiles.get((x + d, y), {}).get(f"{at[3]}.WID", "0" * 9) for d in (1, 2))
            word = first[:4] + second[4:] if at[3] == "EBR3" else first
            if int(word[::-1], 2) != number or number not in rams: raise SystemExit(f"STOP: block RAM {name} has the number {number} in the netlist and {word} at its place in the image")
            out[name] = rams[number]
        elif c["type"] == "TRELLIS_COMB":
            mode = p.get("MODE", "LOGIC"); want = int(p.get("INITVAL", "0"), 2)
            got = int(tile.get(f"{at[3]}.{at[4]}.INIT", "1" * 16), 2)
            if mode == "DPRAM":
                if got: raise SystemExit(f"STOP: LUT memory {name} starts with data in the image: image_values.py knows only empty ones")
                out[name.split("$")[0]] = 0
            elif mode != "RAMW_BLOCK" and any(c["connections"].get(o) for o in ("F", "OFX", "FCO")):        # nextpnr adds halves of carry cells whose outputs nobody uses
                tables += 1
                if not same_table(mode, want, got, [(c["connections"].get(pin) or [None])[0] for pin in "ABCD"]): bad.append(name)
    if bad: raise SystemExit(f"STOP: {len(bad)} of {tables} LUT tables in the image are not those of the netlist: {', '.join(bad[:5])}")
    return out, f"{tables} LUT tables of the image are those of the netlist, whatever pins the router took"
