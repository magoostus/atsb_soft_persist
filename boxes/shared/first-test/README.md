# Test image without audio

Copyright (c) 2026 Rieger Gergő and the OpenStagebox contributors.

Network and one web page, **no audio**, for a box that nobody has tried. It stands between the original firmware and a full one of ours, and answers what a full one that stays dark cannot: was the image kept and started, do
crystal, PLL and network chips work, does the original controller talk to our gateware? No image is released.

| | Behringer SD8, revision B | Behringer SD16, revision B | Midas DL8 | Behringer S32, revision A | Midas DL32, revision A |
|---|---|---|---|---|---|
| `BOX=` here | `sd8-b` | `sd16-b` | `dl8-b` | `s32-a` | `dl32-a` |
| FPGA | Lattice | Lattice | Lattice | Xilinx | Xilinx |
| Name on the network, page | `sd8-b-test.local` | `sd16-b-test.local` | `dl8-b-test.local` | `s32-a-test.local` | `dl32-a-test.local` |
| Ethernet address begins with, port A and B | `02:53:51`, `:52` | `02:53:55`, `:56` | `02:53:59`, `:5a` | `02:53:31`, `:32` | `02:53:35`, `:36` |
| Tried on a real box | no, simulated only | no, simulated only | no, simulated only | no, simulated only | an older version, on one box on 2026-12-28: address by DHCP, page at port A, PLL 48000 Hz, the controller writes. This version: simulated only |

How to use it on a box: the [test list of the SD8 revision B](../../behringer-sd8/docs/test-list-rev-b.md#t-if-step-8-shows-no-page-the-test-image-without-audio), part T.

## What the gateware does

The sources of the [AoIP firmware](../../behringer-sd16/aoip/README.md) with `NO_AUDIO` in `rtl/top.v`: no audio block, no converters, no preamp chain. In the gateware, whatever the program does:

- the controller reads "not in operation", both links missing and a fault: so it keeps its outputs muted;
- the mailbox through which gain and 48 V would be asked for is always empty;
- every ball towards converters and preamps stands still.

The network starts without the controller: DHCP on each port, and an address of its own if no server answers, `169.254.x.y` on port A and `172.31.x.y` on port B.

### Lattice: SD8, SD16, DL8

[`boards/`](boards) has a module for each board and the levels that it holds. All of them are those of the original image from the end of its configuration until the controller speaks, **read from that image, not measured on a box**. The four data lines of the
DL8 are the exception, their level at the start is not known:

| Line | SD8, SD16 | DL8 | Level |
|---|---|---|---|
| Gain relays and 48 V off | D1 | D1 | high |
| Latch of the preamp chain, active low | E1 | D2 | high |
| Reset of the converters | F1 | E2 | low |
| Selects of the converters' control ports | C1, C2 | C1, C2 | high |
| Their clock, their data | G1, H1 | E1, F2 | high, low |
| Clocks, frames and data of the audio | N1 N2 T1, M1 V1, J1 | L2 N1 N2 V1 K2, M1 K1, J1 G1 H1 F1 | low |
| Held low by the original for good, purpose not known | | T1 | low |

Balls in use that are **not** as in the original, read from the images, not measured. The full images have the same differences:

- R20, clock of the PLL's control port: rests low here, starts high in the original. If the controller's clock rests high, our gate makes one more rising edge when the PLL is selected. A cause to look at if the page does not say 48000.
- B8, clock of the management bus of the network chips: starts low here, high in the original.
- A8 and V2, data of that bus and answer to the controller: let go here while nobody has to be answered or asked, always driven in the original.

[The check of a finished image](../lattice/check/image_check.py) refuses one that does not hold every one of them. The bench watches them at the pads from the first picosecond on, also while everything that the processor
could open is forced open. The network chips are asked in the way that `../lattice/boards/<box>.mk.txt` says, as in a full image.

### Xilinx: old S32 and old DL32

The makers give both boxes the same FPGA image, byte for byte.

| Balls | Here | How sure |
|---|---|---|
| Network, crystal, bus of the controller, PLL | as SD16, the PLL behind register `0x0B` = 2 | ran on a DL32 |
| C7, R1: resets of the converters, bits 28 and 27 of the controller | output, **low** | sure as bits, likely as function |
| T12: held high by the original, INIT_B of the configuration too | input with a **pull-up**, never driven | sure as ball; what reads it is not known |
| All others to the converters, ADAT, AES3, ULTRANET, AES50 | not used, pulled down | nothing driven. A pull-down is weak: what such a line does depends on its other end |

The image is kept smaller than the official one, 250 pages, by an area for the whole design; `make size` refuses a larger one.

## The page

| Row | Says |
|---|---|
| Running for | seconds since the start |
| Port A, Port B | cable, address, frames right and wrong, instant at which the inputs are taken; registers 2 and 3 of its network chip, which name its maker and type, and the address where it answers. No answer from the chip: its link is not known, the port can work all the same |
| PLL | sample rate that comes back from it. 48000 is expected, anything else is a reason to stop |
| Original controller | how often it has written register `0x0E`, and what last |
| Its register 0x0B had | which values it has written there: with whom it wanted to talk |
| Preamp chain | bits of its last word for the preamps: 72 expected on an SD8, 144 on an SD16, not known on a DL8 |

A KSZ8081 names itself `0022 156x`, a LAN8720A `0007 c0fx`.

## Build and test

```sh
make -C ../lattice image BOX=sd8 KIND=first-test    # also sd16, dl8: image and all checks, build/<box>-b-first-test/
make test BOX=sd8-b                                 # the image at its pads, with a network and a controller around it. Any box of the table; SIMULATOR=verilator is faster
make ise BOX=dl32-a                                 # the folder for ISE 14.7, for its build.sh; then make size IMAGE=<file>
```
