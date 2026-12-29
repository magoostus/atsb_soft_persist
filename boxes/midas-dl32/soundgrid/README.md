# ATSB for SoundGrid: firmware for the Midas DL32

Copyright (c) 2026 Rieger Gergő and the OpenStagebox contributors.

> [!CAUTION]
> **An earlier version, 1.6.2, ran on one real DL32 of the old revision** on 2026-12-28: LV1 at 48 kHz, inputs and outputs in order, gain and 48 V. A test version: an output jumped to full level once at a patch. The likely cause is closed in 1.7.0, in the simulation; no DL32 has run that yet. **So no loudspeakers and no earphones when you patch for the first time, and watch a meter.**
> **The new revision has never run on a DL32.** What is not marked as seen on the box was seen in the simulation only.
>
> 1. **Each revision has its own image**, the new one with the Lattice FPGA and the old one with the Xilinx FPGA. An image for one revision or one box must never go into another.
> 2. **Any input can put out 48 V.** Connect no ribbon microphone, no line output and no output of the box to an input while you test.
> 3. **There is no password.** Whoever is on the network can switch on 48 V with a browser as long as LV1 does not use the unit.
> 4. **Outputs can jump to full scale** when a clock or a bit goes wrong. No loudspeaker and no earphones during tests.

The [SoundGrid firmware of the SD16](../../behringer-sd16/soundgrid/README.md), built for 32 inputs and 16 outputs. The original controller stays in the box with its own program; only the FPGA image is ours.

| | |
|---|---|
| Inputs | 32, gain from -3 to 60 dB in 1 dB steps, 48 V on each, off at start |
| Outputs | 16 |
| Sample rates | **44.1 and 48 kHz**, as clock master or slave. 88.2 and 96 kHz are locked until somebody has measured the converters: on a network at these rates the box follows the clock and stays silent. The simulation has the lock open, and what is said about these rates below is for the day on which it goes (`BOX_RATES` in the board's `dl32.mk.txt`) |
| Ports | A, and B as its backup in the same network |
| Control | LV1 without a driver, a web page and an HTTP interface |
| Safe mode, fixed IP address by a switch | none: this box has no OUT switch |

## How LV1 sees it

As a **DSPro StageGrid 4000 v2**: vendor 19, device 2. An IONIC 16, which the SD16 is for LV1, has 16 inputs. This one has 32 preamps and 16 line outputs, and LV1 has the module for it. The
[S32Flex+](../../behringer-s32/s32flex-plus/README.md) firmware presents a Behringer S32 to LV1 in the same way, on a real unit, at 48 and 96 kHz.

| Item | How sure |
|---|---|
| Vendor, device, version, name, services, the two gateways, the meters, 32 preamps on channels 1 to 32, 16 outputs on 1 to 16 | facts of the [SoundFlex](https://github.com/soundflex-audio/soundflex) project, used by S32Flex+ with LV1. In our words, no code taken. **Not tried with this firmware** |
| 8 streams out and 4 in, 8 to 32 samples a packet | our own limits, announced as the SD16 announces its own. S32Flex+ announces 64 and up to 512. That LV1 keeps to ours with this identity is assumed |
| 44.1 and 88.2 kHz | S32Flex+ offers 48 and 96 kHz only. That LV1 uses the other two with this identity is assumed |
| Power supply A on, B off; no temperature | our choice: one supply, no sensor. How the panel shows it is not known |
| Gain -4 dB, the lowest of the panel | becomes -3 dB: the relays end there |
| Inputs 33 to 64, outputs 17 to 64 | announced, because the identity has them. The inputs are silent, the outputs go nowhere |

The numbers belong to their owners and are not assigned to this project.

## How many inputs fit

100 Mbit/s do not carry 32 inputs at 96 kHz, and not twice 32 at 48 kHz. LV1 comes first, whole streams only, in the order in which it asks for them, beside every clock stream; a recorder gets what is left.
The rest is refused in the answer (`fw/sg_config.c`), and **LV1 may show nothing of that: a refused stream is silent.** With 32 samples a packet, streams of 11 + 11 + 10:

| | LV1 | A recorder beside it |
|---|---|---|
| 44.1, 48 kHz | all 32 | 22 |
| 88.2, 96 kHz | 22: the third stream does not fit. 24 as 3 x 8 fit | none, or 11 if LV1 has 16 |

One stream of all 32 inputs with 8 samples a packet fits at 48 kHz and is refused as a whole at 96 kHz. Right after a change of the rate the first two or three packets of a new
configuration may be missing, 1 ms, as on the SD16. Two cables do not help: B is a backup and carries nothing beside A.

## Outputs

Two kinds of output board exist, and nobody knows which one a box has. Both are driven, as by the original.

| | 44.1, 48 kHz | 88.2, 96 kHz |
|---|---|---|
| Eight lines of 2 channels, converters without settings | sound | sound, if these converters find the rate by themselves: assumed |
| Two lines of 8 channels, converters that the controller sets up | sound | **silent**: they need another setting, and only the controller reaches them (`DAC_SINGLE`) |

The inputs at 88.2 and 96 kHz rely on ADCs that find their speed from the clock, as those of the SD16 do. That the controller of a DL32 gives them the same setting is assumed. These assumptions are why both rates are locked.

## Gain and 48 V

The FPGA has no line to the preamps. A command of LV1 or of the page goes into a message for the original controller, all 32 values in one, which it checks and carries out:
[the notes](../docs/preamps-of-the-old-revision.md). They were made on the old revision; that the controller of the new one takes the same message is likely, not proven.

- At power-on the controller has everything off, and our first message says so again: 48 V off, 0 dB.
- 48 V needs a frame that is whole and names the input, or a request with its confirmation. A damaged frame does nothing.
- **What is weaker than on an SD16:** there the FPGA itself keeps the relays off when our program starts again. Here 48 V that was on stays on until the controller has taken the first message after that, some 40 ms.
  Without a link on the port in use the controller reads no message at all: 48 V stays as it is until the cable is back.

## The way back

The image is an FPGA image in the place of the original, no more, and cannot reach its flash: [what is checked](../../../docs/lineup.md#the-way-back). The update mode belongs to the controller.

Old revision: **done on one real DL32** on 2026-12-28. Its owner wrote the original 3.1 over 1.6.2 with ATSB Flasher; it works and a Midas console sees it, his word. New revision: **not tried on a box.**

## Before the first test on a box

In this order, nothing connected: the way back with the official update; the image starts and the lamps are green; LV1 finds the box; the page shows a PLL of 44,100 or 48,000 Hz (another number: the
controller sets the PLL up in another way than assumed); the counter `ADC link` stays at 0; each input alone; gain; 48 V on one input at a time with a meter on all; then the outputs into a meter.
The [plan for the DL boxes](../../../docs/midas-dl-plan.md#steps) says when to stop.

## Build and test

```sh
make -C boxes/shared/lattice image BOX=dl32 KIND=soundgrid              # the image, checked. UNIT=2 ... for a second unit in the same network
make -C boxes/behringer-sd16/soundgrid test-wide-program                # the program with 32 inputs, on this computer
make -C boxes/behringer-sd16/soundgrid test-audio-wide                  # the audio block with 32 inputs, 16 outputs and 8 streams
make -C boxes/shared/lattice test-box BOX=dl32 KIND=soundgrid           # the complete box. Hours, minutes with SIMULATOR=verilator. TOP_SCENARIOS="ionic" for one part
```

The old revision: `make image BOX=dl32 REVISION=a KIND=soundgrid`, `make -C boxes/shared/xilinx test-board test-box BOX=dl32 KIND=soundgrid`, and the two tests of the program and of the audio block with
`BOX=dl32 BOARD_FWDEFS=-DFEW_BLOCK_RAMS`. It does the same with fewer [block RAMs](../README.md#old-revision-what-the-images-do): the samples lie in both buffers as 24 bits and become floats beside them, which changes no bit on the network.

The complete box is simulated with a controller, 32 inputs, both kinds of output board and two networks, as far as the original image and the notes tell what they do. **The real controller, converters and
LV1 may do something else**: that is what the list above is for.

Nothing here is a copy: the sources are those of the SD16, with the converter link of the S32. What makes a DL32 of them: `boxes/shared/lineup/dl32.h`, `boxes/shared/lattice/boards/dl32.*`, `boxes/shared/xilinx/boards/dl32.*`, and
`fw/sg_stagegrid.c`, the gateways of this identity.
