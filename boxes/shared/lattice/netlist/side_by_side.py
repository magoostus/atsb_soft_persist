# Copyright (c) 2026 Rieger Gergő and the OpenStagebox contributors
"""side_by_side.py BUILD SOURCE: does the finished circuit of a Lattice image do what its sources do?

BUILD   folder of a build, boxes/shared/lattice/build/<box>-b-<kind>
SOURCE  the repository at the commit of that build; it may lie elsewhere than it did then

The netlist of the build and its sources run beside each other in bench.v, one simulation, and the first difference at a pad or in a register ends it. Which sources, with which definitions, is
taken from the log of yosys in BUILD: nothing here knows a box. Start values and block RAMs come out of the finished .bit (image_values.py), or with --start-values netlist out of top.json.
Exit code 0: no difference. README.md says what that means and what not."""
import argparse
import hashlib
import json
import re
import shutil
import subprocess
import sys
import time
from pathlib import Path

import image_values
import other_program

HERE = Path(__file__).resolve().parent
# What the bench gives to an input or takes from an output, by the names that the ports of the boards have.
INPUTS = {"clk16": "clk16", "fpgaclk": "clk16", "a_dv": "a_dv", "phy0_dv": "a_dv", "a_err": "1'b0", "phy0_err": "1'b0", "a_rxd": "a_rxd", "phy0_rxd": "a_rxd",
          "b_dv": "1'b0", "phy1_dv": "1'b0", "b_err": "1'b0", "phy1_err": "1'b0", "b_rxd": "2'b0", "phy1_rxd": "2'b0",
          "spi_clk": "sck", "spi_mosi": "mosi", "sel_registers_n": "s0", "sel0_n": "s0", "sel_peripherals_n": "s1", "sel1_n": "s1", "pll_out": "pll_out",
          "adc_d": "noise[8 +: {n}]", "adc_d0": "noise[8]", "adc_d1": "noise[9]", "serial_in": "noise[20]", "answer_card_a": "noise[22]", "answer_card_b": "noise[24]"}
OUTPUTS = {"a_clk": "a_clk", "phy0_rclk": "a_clk", "a_txen": "a_txen", "phy0_txen": "a_txen", "a_txd": "a_txd", "phy0_txd": "a_txd", "b_txen": "b_txen", "phy1_txen": "b_txen",
           "b_txd": "b_txd", "phy1_txd": "b_txd", "mdc": "mdc", "phymdc": "mdc", "bit_clock": "bit_clock", "bclk": "bit_clock", "adc_bclk": "bit_clock"}
SOUND = ("dac_d", "dac_d0", "st_d")                       # what plays: the changes are counted, to see whether anything did
BOTH_WAYS = {"mdio": "mdio", "phymdio": "mdio", "spi_miso": "miso"}      # bench.v turns their pull resistors round, which shows who drives
NEEDED = {"a_clk", "a_txen", "a_txd", "mdc", "bit_clock"}
# Registers that the bench reads or moves. The address of the processor has the one name or the other, by the wires around it.
ADDRESS, MILLISECONDS, PHY_RESET = ("unit.cpu.mem_addr", "unit.cpu.cpu.mem_addr"), "unit.cpu.ms", "unit.rstc"
MADE_BY_YOSYS = re.compile(r"_(TRELLIS_|LUT4_|CCU2C_|PFUMX_|L6MUX21_|MULT18X18D_|DP16KD_|\$_TBUF_)|\$")

VERILOG_PATH = re.compile(r"[A-Za-z_]\w*(\[\d+\])*(\.[A-Za-z_]\w*(\[\d+\])*)*")        # a name that the sources can have too; those of a mapped memory have parts like .0.0


def stop(text):
    """Ends the run: something is missing or wrong, and going on would say less than it seems to."""
    raise SystemExit(f"STOP: {text}")


def tool(work, *command, log):
    """Runs a tool of the build in `work`."""
    with open(work / log, "w") as f:
        try: r = subprocess.run(["nice", "-n", "10", *command], cwd=work, stdout=f, stderr=subprocess.STDOUT)
        except FileNotFoundError: stop(f"{command[0]} is not installed: README.md, What it needs")
    if r.returncode: stop(f"{command[0]} failed, start of {work / log}:\n" + "\n".join((work / log).read_text().splitlines()[:25]))


def sources(build, root):
    """Files, definitions, folders of includes and parameters of `board` as yosys had them, in the repository `root`."""
    log = build / "yosys.log"
    line = re.search(r"-- Running command `(read_verilog .*?)' --", log.read_text()) if log.exists() else None
    if not line: stop(f"no command of yosys in {log}")
    read, *rest = line[1].split(";"); words = read.split()[1:]
    old = next((w[:-len("/boxes/shared/lattice/rtl/xilinx_parts.v")] for w in words if w.endswith("/boxes/shared/lattice/rtl/xilinx_parts.v")), None)
    here = lambda p: str(root) + p[len(old):] if old and p.startswith(old + "/") else p
    files = [here(w) for w in words if not w.startswith("-")]
    lost = [f for f in files if not Path(f).exists()]
    if lost: stop(f"sources of this build are not in {root}: {', '.join(lost[:3])}")
    set_ = re.findall(r"chparam -set (\w+) (\S+) board", ";".join(rest))
    return files, [w for w in words if w.startswith("-D")], ["-I" + here(w[2:]) for w in words if w.startswith("-I")], set_


def open_models(work):
    """yosys_cells.v: the open models of yosys that are used here, without its delays. The rest of its files is for other chips or not for Verilator."""
    r = subprocess.run(["yosys-config", "--datdir"], capture_output=True, text=True) if shutil.which("yosys-config") else None
    for p in ([Path(r.stdout.strip())] if r and r.returncode == 0 else []) + [Path(shutil.which("yosys") or "/").resolve().parent.parent / "share/yosys"]:
        if (p / "lattice/common_sim.vh").exists(): break
    else: stop("the cell models of yosys (share/yosys/lattice) were not found beside yosys")
    text = "".join((p / "lattice" / f).read_text() for f in ("common_sim.vh", "ccu2c_sim.vh")); out = "`timescale 1ns/1ps\n"
    for name in ("LUT4", "LUT2", "L6MUX21", "PFUMX", "TRELLIS_DPR16X4", "TRELLIS_FF", "CCU2C"):
        m = re.search(rf"^module {name}\s*\(.*?^endmodule", text, re.M | re.S)
        if not m: stop(f"yosys has no model of {name} in {p / 'lattice'}")
        out += re.sub(r"^\s*specify\b.*?^\s*endspecify", "", m[0], flags=re.M | re.S) + "\n"
    (work / "yosys_cells.v").write_text(out)
    return work / "yosys_cells.v"


def modelled(files):
    """The modules that the model files have."""
    return {m.lstrip("\\") for f in files for m in re.findall(r"^\s*(?:\(\*.*?\*\)\s*)?module\s+(\S+?)\s*(?:\(|$|#)", f.read_text(), re.M)}


def only_feedback(cells):
    """Stops when CLKOP of a PLL that has other outputs in use clocks anything but its own feedback, directly or behind a clock buffer. The model in cells.v checks the frequency of the other
    outputs then, and takes that of CLKOP as it comes: it cannot see the wire."""
    for name, c in cells.items():
        p = c["parameters"]
        if c["type"] != "EHXPLLL" or p.get("FEEDBK_PATH", "CLKOP").strip() != "CLKOP" or not any(p.get(f"{o}_ENABLE", "").strip() == "ENABLED" for o in ("CLKOS", "CLKOS2", "CLKOS3")): continue
        nets, wrong = list(c["connections"].get("CLKOP", [])), []
        for net in nets:                                  # grows with the output of each buffer
            for other, d in cells.items():
                for pin, bits in d["connections"].items():
                    if net not in bits or d["port_directions"][pin] == "output" or (other == name and pin == "CLKFB"): continue
                    if d["type"] == "DCCA" and pin == "CLKI": nets += d["connections"]["CLKO"]
                    else: wrong.append(f"{other}.{pin}")
        if wrong: stop(f"CLKOP of {name} is taken as the feedback alone, its frequency is not checked, and it feeds {len(wrong)} pins more: {', '.join(wrong[:3])}")


def finished_netlist(build, work, top_json, models, from_image, makefile, program):
    """netlist.v, the module board_net, with its start values in place. Returns the module as yosys writes it in JSON, and what is to be said about it."""
    steps = f"read_json {top_json}; hierarchy -top board; setattr -mod -unset keep_hierarchy *; setattr -unset keep_hierarchy *; flatten; delete t:$scopeinfo t:$specify2"
    tool(work, "yosys", "-q", "-p", f"{steps}; rename board board_net; write_json flat.json", log="flatten.log")
    whole = json.loads((work / "flat.json").read_text()); net = whole["modules"]["board_net"]; cells = net["cells"]
    kinds = {}
    for name, c in cells.items(): kinds.setdefault(c["type"], []).append(name)
    unknown = sorted(set(kinds) - modelled(models) - {"$buf"})
    if unknown: stop("no model for " + ", ".join(f"{k} ({len(kinds[k])}, first {kinds[k][0]})" for k in unknown))
    only_feedback(cells)
    said = []; undefined = 0
    if from_image:
        held, note = image_values.values(build, makefile, work); said.append(note)
        seen = {"DP16KD": 0, "TRELLIS_FF": 0, "TRELLIS_DPR16X4": 0}; other = []
        for name, c in cells.items():
            if c["type"] not in seen: continue
            if name not in held: stop(f"{c['type']} {name} is in the netlist and not in the image")
            v, p = held[name], c["parameters"]; seen[c["type"]] += 1
            if c["type"] == "TRELLIS_FF":
                other += [name] * (p.get("REGSET", "RESET").strip() != v); p["REGSET"] = v
            elif c["type"] == "TRELLIS_DPR16X4":
                undefined += "x" in p.get("INITVAL", ""); other += [name] * ("1" in p.get("INITVAL", "")); p["INITVAL"] = "0" * 64
            else:
                was = other_program.held(c); undefined += any("x" in x for k, x in p.items() if k.startswith("INITVAL")); other += [name] * (was != v); other_program.put(c, v)
        if other: stop(f"{len(other)} start values or block RAMs in the image are not those of the netlist: {', '.join(other[:5])}")       # no run would read every word
        said.append(image_values.packed(build, work))
        said.append(f"start values out of the .bit: {seen['TRELLIS_FF']} flip-flops, {seen['DP16KD']} block RAMs, {seen['TRELLIS_DPR16X4']} LUT memories, all as in the netlist; "
                    f"{undefined} memories that the netlist leaves open are 0 in the image")
    else:
        for c in cells.values():
            for k, v in c["parameters"].items():
                if k.startswith("INITVAL") and "x" in v: c["parameters"][k] = v.replace("x", "0"); undefined += 1
        said.append(f"start values out of top.json, NOT of the .bit; {undefined} rows of memories that it leaves open are taken as 0")
    found = other_program.find(cells, build)
    said.append(f"the program in the block RAMs is that of the build, word for word: {', '.join(f + ('' if at else ' (empty, no memory)') for f, at in found.items())}")
    if program: said.append(f"the program is another one, in both circuits: {', '.join(other_program.exchange(cells, build, program))} of {Path(program).name}")
    (work / "flat.json").write_text(json.dumps(whole))
    tool(work, "yosys", "-q", "-p", "read_json flat.json; write_verilog -noattr -norename netlist.v", log="write.log")
    return net, said


def registers(net):
    """[(name, width, mask of the bits to compare, mask of those that are constant)] of everything that has kept the name of its source, and the flip-flops without one. A flip-flop is compared under
    each of its names, and so is a bit that the netlist ties to 0 or 1: that yosys took two registers for one, or a register for a constant, shows nowhere else but in what they drive."""
    q = {c["connections"]["Q"][0] for c in net["cells"].values() if c["type"] == "TRELLIS_FF"}
    out, named = [], set()
    for name, n in sorted(net["netnames"].items(), key=lambda x: (len(x[0]), x[0])):
        if n["hide_name"] or MADE_BY_YOSYS.search(name) or not VERILOG_PATH.fullmatch(name) or n.get("offset") or n.get("upto"): continue
        fixed = sum(1 << i for i, b in enumerate(n["bits"]) if b in ("0", "1")); mask = fixed | sum(1 << i for i, b in enumerate(n["bits"]) if b in q)
        if mask: out.append((name, len(n["bits"]), mask, fixed)); named |= {b for b in n["bits"] if b in q}
    return out, [name for name, c in net["cells"].items() if c["type"] == "TRELLIS_FF" and c["connections"]["Q"][0] not in named]


def move(net, name, what):
    """Statements that add to, or set, a counter in both circuits. In the netlist it is a row of flip-flops, whose cells are found by the net."""
    n = net["netnames"].get(name)
    if not n: stop(f"no register {name} in the netlist: the bench needs it ({what}); give its new name in side_by_side.py")
    cell = {c["connections"]["Q"][0]: k for k, c in net["cells"].items() if c["type"] == "TRELLIS_FF"}
    lost = [i for i, b in enumerate(n["bits"]) if b not in cell]
    if lost: stop(f"bits {lost} of {name} are no flip-flops in the netlist: the bench cannot move it ({what})")
    return len(n["bits"]), [f"dut_n.\\{cell[b]} .Q = v[{i}];" for i, b in enumerate(n["bits"])]


def pads(net, set_, chosen):
    """pads.vh: both instances, their outputs in one row each, and the comparison of the registers."""
    out = []; s, n, names, left = [], [], [], set(NEEDED); con = {"s": [], "n": []}; taps = []
    for port, p in net["ports"].items():
        w = len(p["bits"])
        if p["direction"] == "input":
            if port not in INPUTS: stop(f"the board has an input {port} that the bench does not know: add it to INPUTS in side_by_side.py")
            for k in "sn": con[k].append(f".{port}({INPUTS[port].format(n=w)})")
        elif p["direction"] == "inout":
            if port not in BOTH_WAYS: stop(f"the board has a pad {port} for both ways that the bench does not know: add it to BOTH_WAYS in side_by_side.py")
            for k in "sn": con[k].append(f".{port}({BOTH_WAYS[port]}_{k})")
            s.append(f"{BOTH_WAYS[port]}_s"); n.append(f"{BOTH_WAYS[port]}_n"); names.append((port, 1))
        else:
            out.append(f"wire [{w - 1}:0] s_{port}, n_{port};")
            for k in "sn": con[k].append(f".{port}({k}_{port})")
            s.append(f"s_{port}"); n.append(f"n_{port}"); names.append((port, w))
            role = OUTPUTS.get(port)
            if port in SOUND: taps.append(f"always @(s_{port}) sound = sound + 1;")
            if role: taps.append(f"assign {role} = s_{port}{'[0]' if role not in ('a_txd', 'b_txd') else ''};"); left.discard(role)
    if left: stop(f"no output of the board is {', '.join(sorted(left))}: add its name to OUTPUTS in side_by_side.py")
    total = sum(w for _, w in names)
    out += taps + [f"wire [{total - 1}:0] out_s = {{{', '.join(s)}}}, out_n = {{{', '.join(n)}}};"]
    out.append(f"board {'#(' + ', '.join(f'.{a}({b})' for a, b in set_) + ') ' if set_ else ''}dut_s ({', '.join(con['s'])});")
    out.append(f"board_net dut_n ({', '.join(con['n'])});")
    out.append("task pads_differ(input [%d:0] a, input [%d:0] b); begin" % (total - 1, total - 1)); at = total
    for name, w in names:
        at -= w; out.append(f'  if (a[{at} +: {w}] !== b[{at} +: {w}]) differs("pad {name}", a[{at} +: {w}], b[{at} +: {w}]);')
    out.append("end endtask")
    a = next((x for x in ADDRESS if x in net["netnames"]), None)
    if not a: stop(f"no register {' or '.join(ADDRESS)} in the netlist: the address bus of the processor has another name now, change ADDRESS in side_by_side.py")
    out.append(f"wire [{len(net['netnames'][a]['bits']) - 1}:0] address = dut_n.\\{a} ;")
    out.append(f"localparam REGISTERS = {len(chosen)}, REGISTER_BITS = {sum(bin(m).count('1') for _, _, m, _ in chosen)}, FIXED_BITS = {sum(bin(f).count('1') for *_, f in chosen)};")
    # What was 1 and what was 0 at some time, to say afterwards how much of the circuit has moved at all.
    out.append(f"reg [{total - 1}:0] high = 0, low = 0;")
    out += [f"reg [{w - 1}:0] h{i} = 0, l{i} = 0;" for i, (_, w, *_) in enumerate(chosen)]
    out.append("task what_moved; integer i, moved, still; begin moved = 0; still = $fopen(still_file, \"w\");"); at = total
    for name, w in names: at -= w; out.append(f'  if ((high[{at} +: {w}] & low[{at} +: {w}]) == 0) $display("pad {name} stood still");')
    out += [f'  for (i = 0; i < {w}; i = i + 1) if (h{i}[i] & l{i}[i]) moved = moved + 1; else if ({w}\'h{mask:x} >> i & 1) $fdisplay(still, "{name}[%0d]%0s", i, {w}\'h{fixed:x} >> i & 1 ? " is a constant in the netlist" : "");'
            for i, (name, w, mask, fixed) in enumerate(chosen)]
    out.append('  $display("%0d of %0d bits of registers were both 0 and 1, %0d are constant in the netlist, all that stood still are in %0s; %0d changes at the lines that play", moved, REGISTER_BITS, FIXED_BITS, still_file, sound); $fclose(still); end endtask')
    out.append("task registers; begin")
    for i, (name, w, mask, _) in enumerate(chosen):
        full = mask == (1 << w) - 1; m = "" if full else f" & {w}'h{mask:x}"
        x, y = f"dut_s.{name}{m}", f"dut_n.\\{name} {m}"
        out.append(f'  if (({x}) !== ({y})) differs("{name}", {x}, {y});')
        out.append(f"  h{i} = h{i} | ({x}); l{i} = l{i} | (~dut_s.{name}{m});")
    out.append("end endtask")
    w, rows = move(net, MILLISECONDS, "time flies for the program")
    out += [f"task time_flies(input [31:0] k); reg [{w - 1}:0] v; begin v = dut_s.{MILLISECONDS} + k; dut_s.{MILLISECONDS} = v;", *rows, "end endtask"]
    w, rows = move(net, PHY_RESET, "the reset of the PHYs cut short")
    out += [f"reg [{w - 1}:0] v; initial begin #30001.3 v = {{1'b0, {{{w - 1}{{1'b1}}}}}} - 1000; dut_s.{PHY_RESET} = v;", *rows, "end"]
    return "\n".join(out) + "\n"


def side_by_side(a):
    """One run with the options `a` of the command line. Says what was compared and how far it came; returns the exit code."""
    build, root, work = Path(a.build).resolve(), Path(a.source).resolve(), Path(a.work).resolve()
    work.mkdir(parents=True, exist_ok=True)
    top_json = Path(a.netlist).resolve() if a.netlist else build / "top.json"
    if not top_json.exists(): stop(f"no netlist {top_json}")
    models = [open_models(work), HERE / "cells.v"]
    print(f"{build.name}: ", end="")
    if (build / "top.bit").exists(): print(f"top.bit has SHA-256 {hashlib.sha256((build / 'top.bit').read_bytes()).hexdigest()}")
    else: print("no top.bit")
    files, defines, includes, set_ = sources(build, root)
    net, said = finished_netlist(build, work, top_json, models, a.start_values == "image", root / "boxes/shared/lattice/Makefile", a.program)
    chosen, nameless = registers(net)
    if nameless: said.append(f"{len(nameless)} flip-flops have no name of the sources, seen only by what they do: {', '.join(nameless[:6])}")
    for s in said: print("  " + s, flush=True)
    (work / "pads.vh").write_text(pads(net, set_, chosen))
    for h in Path(a.program or build).glob("*.hex"): shutil.copy(h, work)                 # the sources read their program from the files, the netlist has it inside
    t = time.time()
    quiet = ("-Wno-fatal", "-Wno-lint", "-Wno-style", "-Wno-MULTIDRIVEN")
    tool(work, "verilator", "--binary", "--timing", "-j", str(a.jobs), "--threads", "1", "-O3", "--x-assign", "unique", "--x-initial", "unique", "--no-assert", "--default-language", "1364-2005", *quiet,
         "--top-module", "tb", "--Mdir", "obj", "-o", "run", *defines, "-DSYNTHESIS", f"-DWARP={a.warp}", "-I.", *includes, str(HERE / "bench.v"), "netlist.v", *files, *(str(m) for m in models),
         log="verilator.log")
    print(f"  built in {time.time() - t:.0f} s", flush=True); t = time.time()
    args = [str(work / "obj/run"), f"+ms={a.ms}", f"+still={a.still}", f"+verilator+rand+reset+{2 if a.random else 0}", f"+verilator+seed+{a.random or 1}"]
    if a.r0e: args.append(f"+r0e={a.r0e}")
    if a.frames: args.append(f"+frames={Path(a.frames).resolve()}")
    with open(work / "run.log", "w") as log:
        try: subprocess.run(["nice", "-n", "10", *args], cwd=work, stdout=log, stderr=subprocess.STDOUT, timeout=a.limit)
        except subprocess.TimeoutExpired: log.write(f"\nTIME OUT after {a.limit} s\n")
    lines = [x for x in (work / "run.log").read_text().splitlines() if x and not x.startswith("- ")]
    print("  " + "\n  ".join(lines)); print(f"  ran for {time.time() - t:.0f} s")
    verdict = next((x for x in lines if x.startswith("SAME at ")), None)
    if verdict and a.reach and not verdict.endswith(f"reached: {a.reach}"):
        print(f"== {build.name}: no difference, but the run did not get as far as it should: {a.reach}", flush=True)
        return 1
    if verdict and a.frames and any("; 0 changes at the lines that play" in x for x in lines):
        print(f"== {build.name}: no difference, but nothing was played: the way to the outputs was not tried", flush=True)
        return 1
    print(f"== {build.name}: {'SAME' if verdict else 'NOT THE SAME, or not finished'}", flush=True)
    return 0 if verdict else 1


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("build"); p.add_argument("source")
    p.add_argument("--work", required=True, help="folder for what is made here, some 200 MB")
    p.add_argument("--start-values", choices=("image", "netlist"), default="image")
    p.add_argument("--netlist", help="another netlist than top.json of the build, for a test of this program; only with --start-values netlist")
    p.add_argument("--program", help="folder with the fw*.hex of another program for the same box, which both circuits get")
    p.add_argument("--frames", help="file of frames for port A in place of ARP and ping, as boxes/behringer-sd16/aoip/sim/rmii.v plays it")
    p.add_argument("--ms", type=float, default=20, help="end of the run in ms of the circuit, if the ping is not answered before")
    p.add_argument("--warp", type=int, default=500, help="ms added to the clock of the program every 62.5 us")
    p.add_argument("--r0e", help="what the controller writes into register 0x0E, eight hex digits")
    p.add_argument("--random", type=int, default=0, help="seed: what the sources leave open at the start gets random values, not 0")
    p.add_argument("--jobs", type=int, default=2, help="processes of the C++ compiler at once")
    p.add_argument("--reach", help="what the run must have reached at its end, in the words of bench.v, or it does not count as passed")
    p.add_argument("--still", default="still.txt", help="name of the list of register bits that never moved, in the work folder")
    p.add_argument("--limit", type=int, default=3600, help="seconds after which the simulation is stopped")
    a = p.parse_args()
    if a.netlist and a.start_values == "image": p.error("--netlist needs --start-values netlist")
    sys.exit(side_by_side(a))
