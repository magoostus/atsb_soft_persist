# The finished circuit of a Lattice image against its sources

An image is checked for its balls and levels in [`../check`](../check), and the sources are simulated in every firmware. Between the two stands the compiler. For the boxes with the
older FPGA this comparison found a memory that the compiler had built wrongly. Here is the same question for the boxes with the Lattice FPGA: does the finished
circuit do what its sources say?

```sh
make test                                                   # without a finished build, some minutes
make compare BUILD=../build/sd8-b-aoip SOURCE=../../../..   # one image: two runs, 5 to 25 minutes
make compare-start BUILD=... SOURCE=...                     # the first run alone, for an image without audio (first test)
```

`SOURCE` is the repository at the commit of the build. It may lie elsewhere than it did then. Exit code 0 means that no difference was found.

## What it does

`side_by_side.py` puts the module `board` of the sources and the netlist of the build (`top.json`) into one simulation. Both get the same signals at the same instants. Compared are

- every output pad after each of its changes. The two pads that also listen (`mdio`, `spi_miso`) are compared a second time with their pull resistors turned round for an instant, once in
  each period of the 16 MHz clock: that shows whether the pad is driven, not only at which level it is;
- every register that has kept its name in the netlist, which is nearly all of them, at each edge of the 16 MHz clock. Each name is compared, also where yosys made one register of two, and each
  bit that the netlist ties to 0 or 1.

The first difference ends the run, with its time and its name. Sources, definitions and parameters are read from the log of yosys in `BUILD`, the pads and registers from the netlist, so nothing
here is made for one box or one build. A pad or register that the bench needs and does not find ends the run with a message that says which one and where to add it.

| Run | Program | What happens |
|---|---|---|
| start | that of the image | start, the first words of the original controller, the way to an address, ARP and one ping at port A |
| audio | a test program of the same firmware, put into both circuits | noise at the inputs, audio packets to the network and from it, the lines to the output converters |

The waits of the real program take seconds, so in the first run its millisecond counter gets 500 more every 62.5 µs, in both circuits at the same instant, and the 42 ms reset of the network
chips is cut short. For the second run only the contents of the program memory change. That memory is found by its contents: the program of the build must be there first, bit for bit.

### Taken from the image, not from the netlist

`image_values.py` places and routes the netlist again. If the configuration is that of the build, byte for byte, the place of each cell in the image is known, and from the unpacked `.bit` come

- the start value of every flip-flop, the contents of every block RAM and LUT memory, which must be those of the netlist: the simulation starts with them;
- the table of every LUT, which must be that of the netlist but for the order of its inputs.

And the image must be, byte for byte behind its comments, what ecppack makes of the configuration that nextpnr wrote. So no wire and no setting changed on that last step. A setting that the
build itself adds before it packs (`marked.config`) is named in the output of the run, and no more: nothing here checks it.

The program in the block RAMs must be that of the `fw*.hex` files, word for word. A run reads only a part of it, and would not see a wrong word elsewhere.

**The wires between the cells and the settings of the cells are those of the netlist.** That nextpnr connected the same pins is not checked, nor that it wrote the same settings: width, WRITEMODE and
clock edge of the block RAMs, clock, enable and reset of the flip-flops, the numbers of the PLL, the settings of multipliers and input cells.

## What a passed run does not say

A passed run is **simulated**. It is no proof that a box starts.

- Not in the simulation: levels and strength of the pads, routing delays, the lock and jitter of the PLL, what happens when two clocks meet, the board itself.
- The models in `cells.v` rest on the same documents as yosys and nextpnr. A misreading that they share stays hidden. Which halves of a 36 bit memory leave on which pins, and
  which address pins count, is taken from what those two tools do.
- What never moved was not tested. Each run says how many bits of registers were both 0 and 1; the others are in `still-start.txt` and `still-audio.txt`, those that are
  constant in the netlist with a note. Port B gets no frames and has no link. Not reached: 1 s of measuring the PLL, the web page, 44.1 kHz, more than 48 kHz.
- A few flip-flops have no name of the sources. They are counted, and seen only by what they do. The other way round, a register that yosys left out as a whole has no name in the netlist, and is
  seen only by what it does in the sources.

Start values: Verilator, which runs all this, knows no x. What the sources leave open is 0 here, as it is in the image, where every start value was read. With `--random 7` it is random, and the
run ends at once and names what lies behind it: today only registers that are read out of memories without a start value in the sources (`level.v`, `cut_watch.v`, `rx_stat.v`).

A block RAM cell that one port reads while the other one writes it at the same edge of one clock is unknown in the chip. The model gives a wrong value on purpose, so a circuit that counts on it differs.
The same for a memory of 4 bits in the mode READBEFOREWRITE, which the guide of Lattice (FPGA-TN-02204, A.4) promises for 9, 18 and 36 bits only: what its port reads while it writes is wrong here.
So a passed run says that nothing in it counted on such a value. The DL32 has memories of 4 bits, with parts of its program in them. Up to SoundGrid 1.7.0 and AoIP 0.3.4 they had that mode; since then the
build gives such ports NORMAL, and `../check/image_check.py` refuses an image without. That the start values of 4 bits lie where yosys and nextpnr put them, no simulation can say.

## Files

| File | Has |
|---|---|
| `side_by_side.py` | the comparison: `--help` lists its options |
| `bench.v` | controller, network chips, converters and a computer around both circuits |
| `cells.v`, `cells_tb.v` | models of DP16KD, MULT18X18D, IDDRX1F, EHXPLLL, DCCA, and their cases. A setting without a model ends the run, and so does a PLL that does not give 100 MHz. With several outputs, `side_by_side.py` sees to it that CLKOP is the feedback alone |
| `image_values.py` | what a finished image holds, cell by cell; it unpacks with `../check/ecp5_image.py` |
| `other_program.py` | finds the program in the block RAMs of a netlist, and puts another one there |
| `soundgrid_frames.py` | the frames of the audio run for ATSB for SoundGrid; those for ATSB for AoIP come from its own test |
| `small_board.v`, `test_side_by_side.py` | a board of some hundred cells, on which each kind of fault has to be found |
| `converter_link_tb.v` | the converter link with `IDDR2` and `ODDR2` of `../rtl/xilinx_parts.v`, at both speeds |

## What it needs

yosys, nextpnr-ecp5, ecppack, ecpunpack, Icarus Verilog and Verilator, all in the
[OSS CAD Suite](https://github.com/YosysHQ/oss-cad-suite-build), first in `PATH`; the same version that made the build, or its routing comes out differently and the run stops. The RISC-V compiler of the
firmware for the second run. A C++ compiler and `make`. The models of LUT4, TRELLIS_FF, CCU2C, PFUMX, L6MUX21 and TRELLIS_DPR16X4 are read from yosys, not copied here.

Copyright (c) 2026 Rieger Gergő and the OpenStagebox contributors. Terms: [LICENSES](../../../../LICENSES/README.md).
