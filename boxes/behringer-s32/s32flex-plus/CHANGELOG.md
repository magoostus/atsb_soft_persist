# Changelog

Copyright (c) 2026 xiaoyu and the S32Flex+ contributors.

## 2026-12-29, SoundGrid 0.2.3: to see where a box stops

Simulated, not on an S32 of either kind. The packages of Eq-Libre were compared with 0.2.2 once more. What was still missing is for a box that stays dark or silent; the audio and the gateware are those of 0.2.2.

- **All four LEDs of the ports are lit from the start of the program until the gateware runs.** With the power LED alone the program has not started. Eq-Libre lit them for a second; here the start takes no longer.
- The key `m` of the USB console says the peak of every input and output and the pins that silence the outputs. LV1 misses these peaks once.
- Left out: their key `t`, which tries nine ways to start the output converters while something is connected, with the soft mute and the relay the wrong way round in two of them.

## 2026-12-29, SoundGrid 0.2.2 and the loader: for both kinds of the S32

What the second kind of the S32 with the Lattice FPGA needs was found by [Eq-Libre](https://github.com/Eq-Libre) on a real one, with images of their own made from an earlier version of
these sources: [issue 3](https://github.com/riegergogi2001/atsb/issues/3). Their changes are taken over here, some in another form. **These images have not been on any S32, of either kind:** simulated only.

- **The programs and the loader need no more than 20 KB of RAM**, in place of 48. The SoundGrid program uses 16,924 bytes, and 1,932 of the 3,556 left are the most that its stack can need: every build checks that
  (`tools/stack_check.py`).
- **The price: a patch may have 16 streams for each direction, in place of 32.** Only 8 play in either version. With 9 to 16 it is as before: the first 8 play. With 17 to 32 the first 8 played; now the whole patch is
  not taken, and the one before it goes on. All 32 inputs in one stream and all outputs in another one are not touched by this.
- **The 16 outputs leave on eight stereo lines too**, beside the two lines of 8 channels, at 48 and 96 kHz. The official image, the same for both kinds, drives all these pins as well. The new lines carry zeros until the
  program opens them together with its mute pins, on a fault, while the converters are in reset, and a third of a second after the program has come to a stop. They open and
  close between two words, so that no word is cut in two: the rest of one can be as loud as full scale.
- The box silences its outputs before it starts again by **Mute All** held for 5 s, as it does on a fault.
- **AES/EBU:** LV1 numbers its 28 outputs without gaps, and channels 17 to 28 were thrown away. Now the two sockets carry channels 17/18 and 19/20 of LV1, and ADAT 17 to 24. The four of the phones, 25 to 28, have no socket on
  an S32. Four pins that the official image holds at a fixed level are held high, and byte 0 of the channel status is `0x85`: the `0x91` of before carried a reserved code for the emphasis.
- The key `d` of the USB console says the type of the controller and the size of its memories, `chip=` and `kb=` (flash in the last four digits, hexadecimal): both are still unknown for the second kind.
- The converters get 1 microsecond between two messages.
- **At a change of the rate the outputs are muted, and their relay is open, before the converters go into reset.** The mute came last.
- **The relay of the outputs closes 20 ms before the soft mute lets go.** Both moved at once when a box that follows a clock found it. Neither was heard or measured on a box.
- **The loader shows that it works:** the LED of the mode is on from the choice on, and blinks while the bitstreams change places. All LEDs were off for all of that time, half a minute or more, and whoever switched
  off then lost both bitstreams.
- **The loader starts only programs for 20 KB of RAM**, and reads the size of the flash from the controller before it looks at a program. With 128 KB it starts SoundGrid and refuses AoIP, whose place goes on behind that.
  This does not make it right to write the combined version to such a box: [why](docs/multiboot.md#the-second-kind-of-the-s32).
- Gateware and program belong together (`REG_ID` is new).

## 2026-12-27, SoundGrid 0.2.1: how long the outputs wait

Simulated, not on an S32 yet.

- **A computer beside LV1 is heard with every buffer.** With a driver buffer of 1024 its stream was dropped, with 288 and 512 it played: the value 896 was taken for a
  mark, and is only [the time to wait](../../behringer-sd16/soundgrid/docs/architecture.md#how-long-the-outputs-wait).
- The outputs still wait as long as the host asks for, but no longer less than a packet needs: its own samples and 0.67 ms. Without a wish
  80 samples, 1.7 ms, in place of 64: the SD8 and SD16 [do the same](../../behringer-sd16/soundgrid/docs/architecture.md#how-long-the-outputs-wait), so that boxes play together.
  Above 50 kHz the S32 cannot hold those 1.7 ms: its memory ends at about 1.1 ms.

## 2026-12-26, a record of each build

- `make images` writes `BUILD`: commit, uncommitted changes, version, port B and the raw files. `make pack`
  checks these files, then writes `PACKED`. The script that makes the
  [one image file for ATSB Flasher](../docs/usb-image.md) reads `BUILD` and the raw files.
- `make pack` writes `SHA256SUMS` again, with the packed programs in it.

## 2026-12-26, two ports in SoundGrid

Simulated, not on an S32 yet. Gateware and program belong together (`REG_ID` is new).

- The port in use stays in use when the other cable comes back. All streams went back to port A
  at once, where the switch port can still be blocked for half a minute, and a loose cable made
  them swing to and fro.
- The gateware reads the links, 0.18 ms at most. The processor did it every 100 ms, some 10 ms
  each time, in which it did nothing else.
- Streams that change the port cost the others no packet, and none of their own while both
  cables are in. A swap emptied all queues.
- With both cables in a switch without LAG, the look for one every 10 s swapped the tables
  twice, for nothing and with lost packets. It does not any more, and broadcasts that arrive
  a second time meanwhile are left out.
- A reply that waited for a port when that lost its link kept the buffer, and nothing could be
  answered at the other port either. It is dropped now.
- Port B alone after power-on: used after 4 s. A port without SoundGrid is left once.

## 2026-12-26, three versions, AoIP 0.3.1

Not on an S32 yet. What to test: [aoip/docs/hardware-test.md](aoip/docs/hardware-test.md).

- Three versions from one set of sources: SoundGrid, AoIP, and both with the loader:
  `make images VERSION=soundgrid|aoip|combined`.
- The AoIP mode is 0.3.1 in place of 0.2.0: two networks, the Latency tab, every fix since
  0.2.0, MUTE ALL, and the handling of a crash. Its network part is built from
  `boxes/behringer-sd16/aoip`; the copy of 0.2.0 is gone.
- A crash of the AoIP program comes back as AoIP. The loader would have started SoundGrid.
- The loader takes the lengths and check sums of the bitstreams from the files it is built
  with, and the installer reads them out of the loader. They were typed into both, and a
  bitstream from another version of the tools was refused.
- `tools/relink_sg.py` is gone: `make images` and `make pack` do its work.

## 2026-12-26, AoIP label hardware check

- Flashed the rebuilt AoIP MCU with the `AoIP mode` label on one S32 (23/23 blocks
  OK).
- AoIP channel 1 loopback passed at 48 and 96 kHz; meters returned to -94 dB after
  the tone. Results are in `docs/multiboot.md`.

## 2026-12-26, all-in-one source drop

- Replaced the AoIP-only S32Flex+ 0.3.1 source package with S32Flex+ all-in-one:
  one firmware set for SoundGrid and AoIP, selected with Mute All at power-on.
- Both modes support 48 kHz and 96 kHz.
- Added the dual-protocol loader, two MCU slots and the in-place external flash
  bitstream swap.
- Included the AoIP mode sources under `aoip/`; the mode is called AoIP.
- Hardware on one S32: SoundGrid 48/96 kHz loopback, AoIP channel 1 loopback at
  48/96 kHz, and swap in both directions.
- Source only: no image, no manifest and no key. ATSB Flasher does not write an S32.
