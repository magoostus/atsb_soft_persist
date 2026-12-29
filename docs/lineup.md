# One source for the whole lineup

Copyright (c) 2026 Rieger Gergő and the ATSB contributors.

A box is a **description**, not a copy. Everything else is one set of sources, used where it lies, so a bug that is fixed once is fixed in every box.
In all of these boxes but the new S32 the original controller stays in, with its own program, and only the FPGA image is ours.

```sh
make image BOX=sd8 REVISION=b KIND=aoip     # any box: sd16, sd8, dl32 ...; a: the older revision with the Xilinx FPGA, on the ISE computer; b: Lattice, here; aoip or soundgrid
make test-lineup                            # the programs, tested for every box that has a board
make -C boxes/shared/lineup                 # more commands
```

## Which boxes

| Box | Description | Board, Xilinx (a) | Board, Lattice (b) | Kinds |
|---|---|---|---|---|
| SD16, SD8 | `sd16.h`, `sd8.h` | `boxes/behringer-sd16/*/rtl/top.v` itself. In use | `sd_rev_b`, one for both. **Simulated only** | AoIP, SoundGrid |
| DL8 | `dl8.h` | does not exist | `dl8`. **Simulated only** | AoIP, SoundGrid |
| DL16 | `dl16.h` | [`dl16`](../boxes/midas-dl16/README.md). **Simulated only** | [`dl16`](../boxes/midas-dl16/README.md#new-revision-what-the-image-does), the same module at other balls. **Simulated only** | AoIP, SoundGrid |
| DL32 | `dl32.h` | [`dl32`](../boxes/midas-dl32/README.md#old-revision-what-the-images-do), the same board file on other balls. SoundGrid 1.6.2 ran on one real DL32, all else **simulated only** | [`dl32`](../boxes/midas-dl32/README.md). **Simulated only** | AoIP, [SoundGrid](../boxes/midas-dl32/soundgrid/README.md) |
| S16 | `s16.h` | that of the DL16: the manufacturer gives both boxes the same FPGA images. **Simulated only** | that of the DL16. **Simulated only** | AoIP, SoundGrid |
| S32, old revision | `s32a.h` | that of the DL32, for the same reason. **Simulated only** | | AoIP, SoundGrid |
| S32, new revision | `s32.h` | | its own: [S32Flex+](../boxes/behringer-s32/s32flex-plus/README.md), where our program replaces that of the controller | AoIP shares the network program |

A description without a board builds and tests nothing on its own.

## Which file holds what

| File | Holds | How many |
|---|---|---|
| `boxes/shared/lineup/<box>.h` | what the box is: names, inputs, outputs, how its preamps are reached, stereo converter lines, its part of the web page | one a box, for both revisions and both kinds. Two for the S32, whose new revision runs another program in its controller: `BOX_REVISION` |
| `boxes/shared/lineup/box.mk.txt`, `lineup.py`, `fw/box.h` of each firmware | read it: for make, for the scripts, for the program | one a reader. No number of a box stands anywhere else |
| `boxes/behringer-sd16/aoip/tests/box.py` | the same numbers a second time, on purpose: a wrong one in a description must fail a test | one |
| `boxes/shared/lattice/boards/<board>.v`, `.lpf.txt` | the pads of a board, and its balls. AoIP and SoundGrid use the same two | one a board |
| `.../main_board.lpf.txt` | the balls that SD8, SD16 and DL8 have in common; a board names it with `BOARD_MAIN` | one |
| `.../<box>.mk.txt` | which board, whose module where the older one has the same (`BOARD_V`), and what is locked there because nobody has measured it | one a box, a line when the board is shared |
| `.../<board>.original.txt` | which balls the original image uses, and how | one a board |
| `boxes/shared/xilinx/boards/<box>.v`, `.ucf`, `.pads.txt`, `.mk.txt` | the same for an older board that is not that of the SD16: pads, balls, pads with a checked delay, settings and locks. `on_board.py` beside them puts them around the gateware of either firmware. No `.v` where the new revision has the same lines: `BOARD_FILE` names that one. `BOARD`: the box whose board this one has; then the `.mk.txt` is all | one a box |
| `boxes/behringer-sd16/aoip`, `soundgrid` | program and gateware of every box, and their tests | one a kind |
| `boxes/shared/lattice/rtl` | what the ECP5 does in another way than the Spartan-3A; each file is tested against the one it replaces | one a chip |
| `boxes/shared/xilinx/rtl` | memories of the Spartan-3A for `FEW_BLOCK_RAMS`: single bytes written in a block RAM, and the RAM of the processor half in LUTs | one a chip |
| `boxes/shared/bench/<board>_lines.v` | the board in the simulation of the whole box: its module around `top`, and what is watched at its lines. Both kinds and both revisions use the same; `main_board.v` has what SD8, SD16 and DL8 share | one a board |
| `boxes/shared/audio/stereo_out.v` | lines to stereo converters, for the boxes that have them; both chips | one |

### The lines of a description

`BOX_PREAMPS` says how gain and 48 V are reached, `BOX_CHAIN` how long a chain at the FPGA is:

| Value | Means | Boxes |
|---|---|---|
| `chain` | the controller hands the word to the FPGA, which shifts it to the preamps: `BOX_CHAIN` bits, any other length switches nothing | SD16, SD8, DL8 |
| `controller` | the controller drives them itself when our message asks for it | DL32, old S32 |
| `line` | the controller drives them over a serial line that the FPGA passes on unchanged | DL16, S16 |
| `own` | our own program in the controller | new S32 |

`BOX_STEREO_LINES`: lines to stereo converters, 0 if the outputs are on lines of 8 channels only. `BOX_STEREO_ORDER`: which outputs share a line, if not 1 and 2, 3 and 4 ... (`stereo_out.v`).
`BOX_BUS_VERSION`: register 0x10, by which the controller knows its gateware, if it is not that of the SD8 and SD16. `BOX_PAGE_AOIP`, `BOX_PAGE_SOUNDGRID`: a file with what only this box shows on its web page; two boxes may name
the same one. `BOX_NO_SWITCH`: no OUT switch at the front, so the box begins like an SD16 on 1-8 and its page does not speak of one. `BOX_FAULT_MUTES`: the status word of a controller like that of the DL32,
where bit 0 mutes the box and bit 2 keeps it from our messages. `BOX_FOLDER`: its folder in `boxes/`, and the first part of the name of its image. The others say what they are in the file.

`BOX_NO_ANSWER_MS`, `BOX_LIFE_ON_BOTH`, `BOX_RENAME`: what the AoIP program of a box has before the others. Today the new S32 alone: the old boxes with 32 inputs have no room for it. `BOX_KEEPS` (settings over power-off), `BOX_JOINS_PORTS` (one network on both ports, with a
switch between them) and `BOX_COUNTS_ANSWERS` are of the same kind; the first two need a processor and a gateware of our own. `BOX_AOIP_MINOR` and `BOX_AOIP_PATCH`: the version of a box that has more than the others. They go away when
the program of all boxes has it: [what each does](../boxes/shared/lineup/s32.h).

32 inputs (`BOX_INPUTS`) make the wide gateware: `WIDE_AUDIO` and `LARGE_MEMORY` for Verilog, `BOX_WIDE` for the SoundGrid program. SoundGrid has one audio block for both sizes, AoIP two.
One value a line and no expressions, because three languages read it.

### What a board locks

What nobody has measured is locked by the board, not by the box, and goes away in one place. `BOARD_FWDEFS` in its file of settings tells the program of either kind:

| Setting | Effect | Now |
|---|---|---|
| `-DBOX_RATES=2` | 44.1 and 48 kHz only: no other rate is announced or taken, and the page says so. On a SoundGrid network at 88.2 or 96 kHz the box follows the clock and stays silent | SD8 and SD16 revision B, DL8: which of three or four balls is the master clock is not known. Old DL16: the FPGA has no line to the control port of the DACs. New DL16: both. DL32: the converters need another setting above 48 kHz, and only the controller reaches them |
| `-DBOX_PREAMPS_OFF=1` | no message to the controller ever asks for gain or 48 V. The gateware of the board has a lock of its own beside it (`NO_PREAMPS`, the enable ball at a fixed level; `MAIL_LOCKED` where the controller alone switches them) | the same |
| `OUTPUTS_OFF`, in `BOARD_DEFINES` | the data of the output converters has no ball: the outputs are silent, whatever the network plays | no box. The new DL16 plays on M19, which is likely and not measured |
| `DAC_SINGLE`, in `BOARD_DEFINES` | zeros above 48 kHz on the lines to converters that only the controller can set up | DL32 |

## How a fix reaches every box

1. Fix it in the shared file. Never in a copy, never for one box with a condition on its name: if boxes differ there, the difference is a line of the description.
2. `make test-lineup`: every box, not only the one that showed the bug.
   The whole box, hours, minutes with `SIMULATOR=verilator`: `make -C boxes/shared/lattice test-box BOX=sd8 KIND=soundgrid`, and `test-box-locked` for the box as its image has it.
   The old DL16 and DL32: the same two in `boxes/shared/xilinx`. See [below](#the-whole-box-in-simulation).
3. `make -C boxes/shared/lineup images`, and the older revisions with `REVISION=a`: each image is built again from the same files, and each needs its own word on what was tested.

The sources of SD16 and SD8 revision A are in use on real units. A change that is meant for another box only must leave their preprocessed text as it was: put it behind a definition that they do not have, as
`STEREO_LINES` and `BUS_VERSION` are. The gateware knows these: `BUS_VERSION` and `MCU_PLL` (what the controller expects in register 0x10, and with what it selects the PLL),
`MAIL_LOCKED`, `DAC_CARD` (a second board of converters with clocks and a reset of its own), `SMI_OFF`, `STEREO_LINES`, `AES_PINS_OFF`, `WIDE_AUDIO` (32 inputs, 16 outputs), `LARGE_MEMORY`, `FAULT_MUTES`, `KSZ_PHYS`.
For the old DL32: `FEW_BLOCK_RAMS` (32 inputs with 32 block RAMs; the program knows it too), `SPARTAN_PADS` (`adda_s32.v` with the pads of Xilinx), `NO_JTAG`.

Two pairs of files are not one, and a fix has to go into both: `boxes/behringer-sd16/aoip/base` is a snapshot of the SoundGrid sources that the AoIP firmware was built on, with
[its own list of differences](../boxes/behringer-sd16/aoip/README.md), and `audio_s32.v` and its memories are the 32 x 16 version of the AoIP audio block. `adda_s32.v`, the converter link of the S32 and the DL32, serves both kinds.

## A new box or board

1. Its description, `boxes/shared/lineup/<box>.h`, and its line in `tests/box.py`.
2. Lattice: `boards/<box>.mk.txt`, `<board>.v`, `.lpf.txt`, `.original.txt`. The last one comes from the official image, which stays outside of the repository:
   `python3 boxes/shared/lattice/check/ecp5_image.py <image>`. What each setting means is at the head of the Makefile there.
   Xilinx: the four files in `boxes/shared/xilinx/boards`, and a bench of the board as `sim/dl16_tb.v`, with what all boards must do from `sim/controller_bus.v`. `make -C boxes/shared/xilinx stage`, `test-board`, `test-box`,
   `test-box-locked`.
   Either: `boxes/shared/bench/<board>_lines.v`, named after the file of the board.
3. Only what exists in this box or chip alone may be a new file, and its header says why it cannot be shared.
4. `make image`, `make test-lineup`, then the [steps for a real unit](midas-dl-plan.md#steps).

## The whole box in simulation

The bench of a firmware, `sim/tb_top.v`, is the same for every box: controller, network, PLL and converters around `top`. With `BOARD_FILE` the board stands between them, and
`boxes/shared/bench/<board>_lines.v` connects it. The Makefiles of the two FPGAs hand it on; nothing else puts a board there. A wrong line ends the run with `BOARD at ... ns` and an error.

| Board | Watched all the time |
|---|---|
| SD8 and SD16 revision B, DL8 | `preamp_off` high and `preamp_latch` low from the first ps; all copies of the bit clock and of the frame clock alike; no rate above 48 kHz |
| DL16 | the serial lines of the controller come out at once; both boards of converters have the same clocks. New revision: the bus copies, five equal fast clocks, six balls low |
| DL32 | both boards of converters have the same bit and frame clock, and up to 48 kHz the same master clock |

| Command | Board | Locks |
|---|---|---|
| `test-box` | DL16 and DL32: yes. SD8, SD16 revision B and DL8: `top` alone, because gain, 48 V and more than 48 kHz have no balls there | open |
| `test-box-locked` | every one | as in the image: `BOARD_FWDEFS` and all of `BOARD_DEFINES`. Audio both ways at 48 kHz; gain and 48 V asked for, which arrive on the DL32 only, where nothing locks them |

SD8 and SD16 revision A are tested by the Makefiles of the firmware, without a board file.

## The way back

The original firmware must always be restorable over USB, whatever our image does. The update mode belongs to the controller, which writes the flash of the FPGA by itself. So an image of ours is an FPGA image in the place
of the original one, no more. `boxes/shared/lattice/check/image_check.py` reads every finished Lattice image back and refuses it, and it gets no name, unless

- every ball has the direction of its board file, all others do nothing, and none is driven that the original only reads or does not use;
- the balls that keep 48 V off stand at a fixed level;
- nothing is in it that reaches the flash, the configuration or JTAG or starts another image, and the settings of the flash ports are those of the original;
- the pull resistors are those of the original: none on a ball in use, pull-down on all others;
- it is not larger than the original, 582,690 bytes, with the same start.

It is compressed, which the original is not: the FPGA reads both, and with the program in its memories a plain one would be larger than the original.
**Not tried on a box:** that the controller takes and starts such an image, and the way back afterwards. With the Xilinx FPGA both were done on one real DL32, with SoundGrid 1.6.2.

## Whose image is it

The FPGA of every box is the same, and the SD8 and SD16 share their USB numbers and their board, so nothing in the hardware stops the image of another box. `boxes/shared/lattice/check/whose_image.py` reads it from
the finished file, and no image gets its name unless both agree: a mark in the text at the start of the file, where the originals have their design name (`ATSB midas-dl8 revision B aoip unit 1`), and the name that the
program in the block RAMs gives itself (`DL8-...` on an AoIP network, `dl8-soundgrid`). With a manifest it compares `device`, `revisions`, `id` and `path` too:

```sh
python3 boxes/shared/lattice/check/whose_image.py <image>                     # what it says
python3 boxes/shared/lattice/check/whose_image.py <image> <manifest>.json     # refused for another box, revision or kind
```

The controller has a mark of its own, register 0x10: `80020000` in the original images of SD8 and SD16, `80020002` in that of the DL8. What a controller does with a wrong one is not known.

## The network address

The Ethernet address comes from the number of the Spartan-3A in the older boxes. The ECP5 has none that its gateware can read, and the other places for one are no use: the flash is part of the way back and stays
untouched, the controller never says its number, and an address drawn at every start would make the box a stranger to the controller each time. So **every Lattice image has the same address, unless it is built with a number**:

```sh
make -C boxes/shared/lattice image BOX=sd16 KIND=aoip UNIT=2     # 1 to 255. 1 without it. The name of the image says it
```

Two such boxes in one network need two images. With the same number they disturb each other, whatever box they are.
