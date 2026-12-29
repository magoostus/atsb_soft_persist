# What the official updates say about each box

For whoever brings a firmware of ours to another box. Read from the official 3.1 updates of the manufacturer on 2026-12-26, without running them. The updates themselves are **not** in this
repository: get them from the support pages of Behringer and Midas, and compare the checksums below.

| Box | Xilinx image | Lattice image | USB in update mode |
|---|---|---|---|
| Behringer SD8, SD16 | XC3S1400A, revision A | LFE5U-25F, revision B | `1397:00d5` (A), `1397:00f5` (B, also read on a real SD8 by its owner) |
| Behringer S32 | XC3S1400A | LFE5U-25F | `1397:00d6`, `1397:00f7` |
| Behringer S16 | XC3S1400A | LFE5U-25F | `1397:00d2`, `1397:00f6` |
| Midas DL32 | XC3S1400A | LFE5U-25F | `26a0:0006`, `26a0:000d` |
| Midas DL16 | XC3S1400A | LFE5U-25F | `26a0:0005`, `26a0:000c` |
| Midas DL8 | none | LFE5U-25F | `26a0:df02` |

ATSB Flasher recognises all of them by the hashes in [`boxes/originals/`](../boxes/originals/), and writes each to its own box only.

Our own images for the Lattice FPGA carry the name of their box, and ATSB Flasher refuses one that names another. Those for the Xilinx FPGA carry no name, and six boxes have that FPGA: there the program knows the
box only from the manifest, or from the answer of whoever adds the file.

**Proven** from the files:

- There are two FPGA types only. IDCODE `0x02230093` for the Xilinx, `0x41111043` for the Lattice, whose full type is LFE5U-25F-8CABGA381.
- **The S32 and the DL32 get the same FPGA images**, byte for byte. Only the image of their controller differs.
- The SD8 and the SD16 get the same images.
- **The S16 and the DL16 get the same FPGA images**, byte for byte, with the design name `S16_impl1`. Their controller images differ.
- **The DL8 is not an SD8.** It has a controller program of its own (10,240 bytes, the SD8 and SD16 have 12,288) and an FPGA image of its own (`DL8_impl1`, not `SD8_impl1`). Ball **K1 is an input on the SD8 and an
  output on the DL8**, and the DL8 drives five more balls: D2, E2, F2, K2 and L2. An image of the one in the other can let two chips drive against each other. **Never write an SD8 or SD16 image to a DL8**, not that of revision B either.
- Where two USB numbers stand in the table, the first unit gets the Xilinx image and the second the Lattice one.
- All six updaters are built alike: images for the FPGA and the controller, sent in blocks of 2 KB over USB HID. Only that of the DL8 sends the FPGA image without its length in front.
- In the updater of the S32 the Lattice image goes to the unit `1397:00f7`, the Xilinx image to `1397:00d6`. First the FPGA is written, then the controller, then comes the restart command. It takes a unit only
  if its USB text number 4 begins with `FW`.
- The Lattice image of the S32 has 582,691 bytes. The symbol table gives only its start; the next symbol follows after 582,720. The size is a constant in the program of the updater, right beside that of the Xilinx image, which is how
  the 510,716 bytes for the SD8 and SD16 are confirmed too. The bitstream agrees: it ends with its closing word `FF FF FF FF` at that byte, and 29 zeros follow up to the next multiple of 32.
- **The Lattice image of the SD8 and SD16 has 582,690 bytes, one less.** The constant stands at the same place of its updater, the closing word ends at that byte, and 30 zeros follow. The difference is one letter in the text at the start of the
  bitstream: the design is called `DL32_impl1` there and `SD8_impl1` here. An owner of an SD8 revision B found the same size and the same SHA-256 independently ([issue 4](https://github.com/riegergogi2001/atsb/issues/4)).
- Change log of 3.1, the same for all: "support for new PLL" and "delayed phantom power-on (to avoid psu overload)".

### How the six updaters write a box

Read from the machine code of the six updaters 3.1 on 2026-12-27, without running them. The routine that sends a page, the one that waits for its answer and the check sum are the same in all six, instruction for instruction.

| | SD8, SD16 | S32 | DL32 | S16 | DL16 | DL8 |
|---|---|---|---|---|---|---|
| USB, old type | `1397:00d5` | `1397:00d6` | `26a0:0006` | `1397:00d2` | `26a0:0005` | none |
| USB, new type | `1397:00f5` | `1397:00f7` | `26a0:000d` | `1397:00f6` | `26a0:000c` | `26a0:df02` |
| Length said, old | 510,716 | 511,752 | 511,752 | 510,008 | 510,008 | |
| Length said, new | 582,690 | 582,691 | 582,691 | 582,690 | 582,690 | not sent |
| Update mode, by the text of the updater | USB in, then power on | the same | the same | CONFIG held while switching on | the same | USB in, then power on |
| Controller part, bytes | 12,288 | 12,288 | 12,288 | 16,384 | 16,384 | 10,240 |

- One loop for the old and the new type of a box. Only the image and its length are chosen by the USB number.
- **FPGA image first:** pages of 2,048 bytes, numbers from `0x1000` upwards, one after the other in ascending order, up to 285 of them. In front of the image, inside the first page, its length: 4 bytes, highest first. The image goes as it is,
  neither encrypted nor scrambled by the updater. No other page order and no smaller length for an image of more than 250 pages: the updater does not have the [rules that the old SD8 needs](../boxes/behringer-sd8/docs/flash-memory.md) for larger images of others.
- **The DL8 is the exception:** its image begins at the first byte of page `0x1000`, without a length. The same program has the code for the length and passes it over.
- **Then the controller part,** always, for either type: pages from 4 upwards, as it lies in the updater.
- **Then the restart command,** `F*G`, `00`, `FF`, for all six. A page that is not confirmed is sent four times at most; after that the updater stops without the command.

So no official updater shows a write of the FPGA image alone. On the old SD8 and SD16 that is proven with images of ours; on the others the way is likely the same and not shown by this.

**Inferred**, to be checked on an opened box:

- The DL32 has the board of the S32, and the DL16 that of the S16. So the same gateware is built for both of a pair, each with its own name; never write the image of the one to the other: the controllers differ.
- The board of the DL8 is related to that of the SD8 revision B: 64 of the 65 pads that both images use have the same direction. It is not the same board.
- One model can have one of two PLL chips.

**Not known** from them: what each pin does, the length of the preamp chain, which input a 48 V bit belongs to. A wrong guess puts 48 V on the wrong input.
All boxes of one FPGA type have the same IDCODE, so the IDCODE never tells which box it is. Never write the image of one box to another one because of this page.

A firmware of ours should not switch 48 V on at all inputs in the same moment.

## Checksums

SHA-256 of the archives as downloaded:

| File | SHA-256 |
|---|---|
| `Behringer_S16_Firmware_3_1.zip` | `21f7e41676321a73f48b70d573717c2cb130ac76d36d445f1b137757158da725` |
| `Behringer_S32_Firmware_3_1.zip` | `0da797a1bc230c4f71ccfba2ad5aed07c6fedc93af448686583c7493c69ba616` |
| `Behringer_SD8_SD16_Firmware_3_1.zip` | `8ffdc9ab3b38a04a4b4e8c351e04a8710bbdbb3c1b378a5b6ddfbcd25aad8e52` |
| `Midas_DL16_Firmware_3_1.zip` | `ae6937fbe2638f2414eb6bf79194134eb538d5c2d0f39b4d01dc435427f455b0` |
| `Midas_DL32_Firmware_3_1.zip` | `fd6693ce3e063473ca7b0b18d93a3d1ee7bfcf5570c031ddea2d15d3015d18e4` |
| `Midas_DL8_Firmware_3_1.zip` | `494f239800442e126d01e9b8e7cf97f78e377d73bbb1e61c73cca81eecf5dcf7` |

Copyright (c) 2026 Rieger Gergő and the ATSB contributors. Product names are used only to say what this is compatible with.
