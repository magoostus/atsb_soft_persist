# Copyright (c) 2026 Rieger Gergő and the OpenStagebox contributors
"""Does side_by_side.py find a fault, and does it stop where it does not know enough? On small_board.v, built like an image, without any finished build of a box.

One bit of a LUT table, one word of the program, one start value, a register taken for a constant or for another one, a pad that is driven where it should be let go: each changed alone in a copy of
the netlist must be reported. So must a wrong table, start value, word or setting in the image while the netlist is right. An unknown cell, a PLL with other numbers or with another use of its
feedback, and a register that has lost its name stop with a message.
usage: test_side_by_side.py [folder to work in]"""
import json
import random
import re
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
LATTICE = HERE.parent
ROOT = LATTICE.parents[2]
sys.path.insert(0, str(HERE))
import image_values  # noqa: E402
import other_program  # noqa: E402

failed = []


def must(what, ok, detail=""):
    """Prints one point, and counts it if it is wrong, with the end of `detail`."""
    print(f"  {'right' if ok else 'WRONG'}  {what}{'' if ok else ': ' + str(detail)[-1500:]}", flush=True)
    if not ok: failed.append(what)


def program(path, seed):
    """2,048 words of 36 bits. Some have 3 in their lowest bits, which makes the counter skip."""
    r = random.Random(seed); path.mkdir(parents=True, exist_ok=True)
    (path / "fw.hex").write_text("".join(f"{r.getrandbits(36):09x}\n" for _ in range(2048)))


def build(b):
    """The steps of the rule for top.bit in ../Makefile, on the small board."""
    program(b, 1)
    (b / "board.lpf").write_text("".join((LATTICE / f"boards/{x}.lpf.txt").read_text() for x in ("main_board", "sd_rev_b")))
    subprocess.run(["yosys", "-q", "-l", "yosys.log", "-p", f"read_verilog -DSYNTHESIS {LATTICE}/rtl/xilinx_parts.v {HERE}/small_board.v; synth_ecp5 -top board -json top.json; stat"], cwd=b, check=True, stdout=subprocess.DEVNULL)
    with open(b / "route.log", "w") as log:
        subprocess.run(["nextpnr-ecp5", *image_values.options(LATTICE / "Makefile"), "--json", "top.json", "--lpf", "board.lpf", "--textcfg", "top.config"], cwd=b, check=True, stdout=log, stderr=log)
    subprocess.run(["ecppack", "--compress", "top.config", "top.bit"], cwd=b, check=True)


def compare(b, name, *more):
    """(exit code, output) of side_by_side.py for the build `b`, with its work in the folder `name` there."""
    r = subprocess.run([sys.executable, "-B", str(HERE / "side_by_side.py"), str(b), str(ROOT), "--work", str(b / name), "--ms", "0.7", *more], capture_output=True, text=True)
    return r.returncode, r.stdout + r.stderr


def changed(b, name, change):
    """top.json of the build with one change, compared with the sources."""
    whole = json.loads((b / "top.json").read_text()); change(whole["modules"]["board"])
    path = b / f"{name}.json"; path.write_text(json.dumps(whole))
    return compare(b, name, "--start-values", "netlist", "--netlist", str(path))


def cell(net, kind, about):
    """The first cell of a type whose name has `about` in it."""
    return next(c for n, c in sorted(net["cells"].items()) if c["type"] == kind and about in n)


def flip(p, key, at):
    """Turns the bit round that stands at place `at` of a parameter written in bits."""
    v = p[key]; p[key] = v[:at] + ("1" if v[at] in "0x" else "0") + v[at + 1:]


def driven_low(net):
    """spi_miso driven all the time, at 0 where it was let go: the level that its resistor gives it anyway."""
    pad, lut = net["cells"]["spi_miso_$_TBUF__Y"], cell(net, "LUT4", "unit"); new = 1 + max(b for c in net["cells"].values() for bits in c["connections"].values() for b in bits if isinstance(b, int))
    level, enable = pad["connections"]["A"], pad["connections"]["E"]
    net["cells"]["always_low"] = {**lut, "parameters": {"INIT": "1000100010001000"}, "connections": {"A": level, "B": enable, "C": ["0"], "D": ["0"], "Z": [new]}}
    pad["connections"].update(A=[new], E=["1"])


def feedback_as_clock(net):
    """A PLL with a second output, and a flip-flop that takes the feedback for its clock."""
    pll = cell(net, "EHXPLLL", ""); pll["parameters"]["CLKOS_ENABLE"] = "ENABLED"; cell(net, "TRELLIS_FF", "unit.sum_")["connections"]["CLK"] = pll["connections"]["CLKOP"]


def main(b):
    """Builds the small board in the folder `b` and tries every point. Returns whether one failed."""
    b.mkdir(parents=True, exist_ok=True); build(b)
    code, out = compare(b, "as_built")
    must("the small board as it is: no difference, start values out of the image", code == 0 and "== " in out and "SAME at 0.700 ms" in out and "out of the .bit" in out, out)
    kinds = {c["type"] for c in json.loads((b / "top.json").read_text())["modules"]["board"]["cells"].values()}
    lost = {"LUT4", "TRELLIS_FF", "CCU2C", "PFUMX", "TRELLIS_DPR16X4", "DP16KD", "MULT18X18D", "IDDRX1F", "EHXPLLL", "$_TBUF_"} - kinds
    must("it has one of each part", not lost, lost)
    program(b / "second", 2)
    code, out = compare(b, "other_program", "--start-values", "netlist", "--program", str(b / "second"))
    must("another program in both circuits: no difference", code == 0 and "the program is another one" in out, out)

    code, out = compare(b, "as_built", "--reach", "ping answered")
    must("without a difference, but not as far as asked for: not passed", code == 1 and "did not get as far" in out, out)

    # Faults in the netlist. A LUT of the sum, in the case A = 1, B = 0 (C is always 0 and D 1 there: a bit for another case is no fault); word 2 of the memory of 36 bits, which is read at even addresses; the lowest bit of a register that starts at 0
    where = {"one bit of a LUT table": ("lut", lambda n: flip(cell(n, "CCU2C", "unit.sum")["parameters"], "INIT0", 15 - 9)),
             "one word of a block RAM": ("ram", lambda n: flip(cell(n, "DP16KD", "unit.wide")["parameters"], "INITVAL_00", 319 - 80)),
             "one start value": ("start", lambda n: cell(n, "TRELLIS_FF", "unit.sum_")["parameters"].update(REGSET="SET" if cell(n, "TRELLIS_FF", "unit.sum_")["parameters"]["REGSET"] == "RESET" else "RESET"))}
    for what, (name, change) in where.items():
        code, out = changed(b, name, change)
        first = re.search(r"DIFFERENT at ([\d.]+) ns: (\S+):", out)
        must(f"{what} changed: found{f' at {first[1]} ns in {first[2]}' if first else ''}", code == 1 and first, out)

    # A fault in a name alone moves nothing else, so only the comparison of that name can find it. unit.lks is the shorter one of two names for the same flip-flops then
    differs_in = lambda out: (re.search(r"DIFFERENT at [\d.]+ ns: (.+?): sources", out) or [0, "nothing"])[1]
    code, out = changed(b, "constant", lambda n: n["netnames"]["unit.sum"]["bits"].__setitem__(5, "0"))
    must("a bit of a register that is a constant in the netlist: found in that register", code == 1 and differs_in(out) == "unit.sum", out)
    code, out = changed(b, "merged", lambda n: n["netnames"]["unit.adc_s"].update(bits=n["netnames"]["unit.lks"]["bits"]))
    must("a register that the netlist takes for another one: found under its own name", code == 1 and differs_in(out) == "unit.adc_s", out)
    code, out = changed(b, "driven", driven_low)
    must("a pad that is driven at the level of its resistor, not let go: found there", code == 1 and differs_in(out) == "pad spi_miso", out)

    code, out = changed(b, "program_word", lambda n: flip(cell(n, "DP16KD", "unit.cpu.rom")["parameters"], "INITVAL_3F", 319 - 4))
    must("one word of the program changed that no run reads: found without one", code == 1 and "STOP: fw.hex is in 0 memories of the netlist" in out, out)

    # Stops
    code, out = changed(b, "cell", lambda n: cell(n, "LUT4", "unit").update(type="LUT9"))
    must("a cell without a model stops with its name", code == 1 and "STOP: no model for LUT9 (1, first unit" in out, out)
    code, out = changed(b, "pll", lambda n: cell(n, "EHXPLLL", "").get("parameters").update(CLKFB_DIV=f"{24:032b}"))
    must("a PLL that does not give 100 MHz stops with its numbers", code == 1 and re.search(r"that does not give 100 MHz from 16 MHz\. CLKI_DIV \d+, CLKFB_DIV 24", out) and "SAME" not in out.replace("NOT THE SAME", ""), out)
    code, out = changed(b, "feedback", feedback_as_clock)
    must("a PLL whose feedback clocks something else, at a frequency that nobody checks, stops", code == 1 and "STOP: CLKOP of unit.dcm.pll is taken as the feedback alone" in out, out)
    code, out = changed(b, "name", lambda n: n["netnames"].update(renamed=n["netnames"].pop("unit.cpu.ms")))
    must("a register that the bench needs and does not find stops with its name", code == 1 and "STOP: no register unit.cpu.ms in the netlist" in out, out)

    # Faults in the image alone, in its text form
    routed, text = b / "as_built/routed.json", (b / "as_built/unpacked.config").read_text()
    def image(name, old, new, count=1):
        path = b / f"{name}.config"; path.write_text(re.sub(old, new, text, count=count, flags=re.M))
        try: return image_values.read(routed, path)[0]
        except SystemExit as e: return str(e)
    right = image_values.read(routed, b / "as_built/unpacked.config")[0]
    cells = json.loads(routed.read_text())["modules"]; (cells,) = (m["cells"] for m in cells.values())
    lut = next(c for n, c in cells.items() if c["type"] == "TRELLIS_COMB" and "unit.sum" in n and len(c["connections"].get("F", [])))
    x, y, part, k = re.fullmatch(r"X(\d+)/Y(\d+)/(\w+)\.(\w+)", lut["attributes"]["NEXTPNR_BEL"]).groups()
    table = rf"(^\.tile R{y}C{x}:PLC2\n(?:(?!\n\n).)*?^word: {part}\.{k}\.INIT )(\d+)"
    wrong = image("lut_image", "(?s)" + table, lambda m: m[1] + m[2][:-16] + "".join("10"[int(c)] for c in m[2]))
    must("a LUT table that is wrong in the image alone stops", isinstance(wrong, str) and "LUT tables in the image are not those of the netlist" in wrong, wrong)
    wrong = image("start_image", r"REGSET RESET", "REGSET SET")
    must("a start value that is wrong in the image alone is seen there", isinstance(wrong, dict) and sum(wrong[n] != right[n] for n in right) == 1, wrong)
    wrong = image("ram_image", r"(^\.bram_init \d+\n)([0-9a-f]{3})", lambda m: m[1] + f"{int(m[2], 16) ^ 1:03x}")
    must("so is a word of a block RAM", isinstance(wrong, dict) and sum(wrong[n] != right[n] for n in right) == 1, wrong)

    def other_image(name, old, new):
        """The build in a folder `name` with one place of the text form of its image changed, before anybody has looked at it."""
        bit = b / name; bit.mkdir(exist_ok=True)
        for f in b.glob("*.*"):
            if f.is_file(): (bit / f.name).write_bytes(f.read_bytes())
        config, changes = re.subn(old, new, text, count=1, flags=re.M); (bit / "wrong.config").write_text(config)
        subprocess.run(["ecppack", "--compress", "wrong.config", "top.bit"], cwd=bit, check=True)
        return bit, changes
    bit, _ = other_image("wrong", r"(^\.bram_init 3\n)([0-9a-f]{3})", lambda m: m[1] + f"{int(m[2], 16) ^ 1:03x}")
    code, out = compare(bit, "run")
    must("an image with one other word than its netlist is refused", code == 1 and "STOP: 1 start values or block RAMs in the image are not those of the netlist" in out, out)

    bit, changes = other_image("setting", r"(WRITEMODE_A )READBEFOREWRITE", r"\1WRITETHROUGH")
    code, out = compare(bit, "run")
    must("so is one with another mode of a block RAM, which is not read cell by cell", changes and code == 1 and "STOP: the image is not what ecppack makes of top.config" in out, f"{changes} changed, {out}")

    # What the build itself writes between nextpnr and ecppack: said, not refused. Nothing may get lost there
    plain = (b / "top.config").read_text(); more = ".tile MIB_R1C72:BANKREF2A\nenum: BANK.VCCIO 3V3"; said = []
    for name, config in (("added", f"{plain}\n.comment a mark\n\n{more}\n"), ("lost", re.sub("^enum: .*READBEFOREWRITE\n", "", plain, count=1, flags=re.M))):
        bit, _ = other_image(name, "^$", ""); (bit / "marked.config").write_text(config); subprocess.run(["ecppack", "--compress", "marked.config", "top.bit"], cwd=bit, check=True)
        try: said.append(image_values.packed(bit, bit))
        except SystemExit as e: said.append(str(e))
    must("a setting that the build added to the configuration is said", said[0].endswith("the build added " + more.replace("\n", " ")), said[0])
    must("one that it lost stops", said[1].startswith("STOP: marked.config of the build does not have every line of top.config"), said[1])

    # The start value of a LUT memory lost on the way into the image: routed as it is, and only the netlist says 1
    bit, _ = other_image("lut_memory", "^$", ""); whole = json.loads((bit / "top.json").read_text())
    cell(whole["modules"]["board"], "TRELLIS_DPR16X4", "")["parameters"]["INITVAL"] = "0" * 63 + "1"; (bit / "top.json").write_text(json.dumps(whole)); (bit / "run").mkdir(exist_ok=True)
    for f in ("top.config", "routed.json"): (bit / "run" / f).write_bytes((b / "as_built" / f).read_bytes())
    code, out = compare(bit, "run")
    must("a start value of a LUT memory that the image does not have is refused", code == 1 and "STOP: 1 start values or block RAMs in the image are not those of the netlist" in out, out)

    net = json.loads((b / "top.json").read_text())["modules"]["board"]["cells"]; program(b / "third", 3)
    try: other_program.exchange(net, b / "third", b / "second"); said = "exchanged"
    except SystemExit as e: said = str(e)
    must("a program that is not the one of the build is not exchanged", "is in 0 memories of the netlist" in said, said)
    zeros = b / "zeros"; zeros.mkdir(exist_ok=True); (zeros / "fw.hex").write_text("000000000\n" * 2048)
    try: other_program.exchange(net, zeros, b / "second"); said = "exchanged"
    except SystemExit as e: said = str(e)
    must("a program for a memory that the circuit does not have neither", "has no memory for it" in said, said)
    print("OK the method finds its faults" if not failed else f"FAILED: {len(failed)}")
    return bool(failed)


if __name__ == "__main__":
    sys.exit(main(Path(sys.argv[1] if len(sys.argv) > 1 else HERE / "build/method").resolve()))
