# Behringer S32

32 microphone inputs and 16 analog line outputs. The Midas DL32 is another box: this firmware is not for it. All but one part of this page is about the new revision, with the Lattice FPGA.

| | | How known |
|---|---|---|
| Inputs and outputs | 32 analog inputs, 16 analog outputs | One unit with earlier versions of this firmware: sound through input and output 1 and 2. On another kind of this box the outputs of those versions stay silent: [below](#two-kinds-of-the-new-revision) |
| FPGA | Lattice ECP5 25k (`LFE5U-25F`), CABGA381 package | Synthesis project and board tests. The official update also has an image for a Xilinx FPGA, so [two types exist](../../docs/original-updates.md) |
| MCU | GD32F303 Cortex-M3, 48 KB of RAM | On one unit: our programs put their stack at the end of 48 KB, and ran. Another unit [has less](#two-kinds-of-the-new-revision) |
| USB identifiers | Update mode `1397:00f7` (Lattice), `1397:00d6` (Xilinx); diagnostic console `1209:0002` | The first and the last seen on one unit, the second read from the official update |
| How the maker updates it | USB update mode, over the protocol of the SD8 and SD16. Our images begin at `0x08002000`: [memory and image file](docs/usb-image.md) | Seen and tested with a local flash tool |
| Way back to the original firmware | the official update 3.1, with ATSB Flasher or with the updater of Behringer; or a SoundGrid restore set | ATSB Flasher: simulated only. One owner wrote 3.1 back after a SoundGrid build that did not start; with which tool is not said (their word, 2026-12-27). Not tried from the AoIP firmware; the restore set is not in this repository |
| 48 V and outputs at power-on | Inputs 17-32 at relay step 0 (-3 dB), 48 V off; outputs muted until the firmware starts | Software and host tests; physical checks deferred |

Firmware: **S32Flex+**, sources in [s32flex-plus](s32flex-plus/README.md), all at level **Test**:

| In ATSB Flasher | Version | Starts |
|---|---|---|
| ATSB for SoundGrid | 0.2.3 | for Waves LV1, both kinds of the box |
| ATSB for AoIP | 0.4.0 | compatible with Dante, both kinds of the box. Keeps what is set over power-off, and has Redundant or Switched |

**ATSB Flasher** recognises an S32 in its update mode and can write its original firmware and these two,
each as [one image file](docs/usb-image.md): **simulated only, it has never written a real S32.**
The type with the Xilinx FPGA gets [firmware of its own](#old-revision-with-the-xilinx-fpga).

## Two kinds of the new revision

**Both have the Lattice FPGA and say `1397:00f7`, and nothing is known yet that would tell them apart before the write. SoundGrid from 0.2.2 and AoIP from 0.3.3 on are made for both: simulated only, not on a unit of either kind yet.**

The second kind is known from one unit, whose owner (GitHub: Eq-Libre) got SoundGrid and AoIP running on it with changes of their own and reported it on 2026-12-27
([issue 3](https://github.com/riegergogi2001/atsb/issues/3)). None of it was measured by this project.

| | The unit that this firmware was made on | The other one | How known |
|---|---|---|---|
| RAM of the controller | 48 KB | less than 48 KB: a small test program failed only in its test of 48 KB. A SoundGrid build for 32 KB did not start either, one for 20 KB does | each on its unit, by its owner. The type of the chip is not known |
| Outputs | two lines of 8 channels | eight lines of 2 channels; with the first two alone all outputs were silent | the first: sound at outputs 1 and 2. The second: all 16 heard in the right order with their SoundGrid build at 48 kHz |

How one firmware serves both:

- **SoundGrid 0.2.3** (from 0.2.2 on) needs 20 KB of RAM and drives the outputs on two lines of 8 channels and on eight lines of 2 at once, as the official image does. The changes come from Eq-Libre, on whose S32 their own build ran at 48 kHz. This build is simulated only.
- **AoIP 0.4.0** (from 0.3.3 on) stays within 20 KB of RAM, and its outputs leave on the same lines at the same time. Found by Eq-Libre too. Its program ends below 72 KB of flash, where theirs ran. It keeps
  [what somebody has set](s32flex-plus/aoip/README.md#what-is-kept-over-power-off) at the end of the first 128 KB, only if the chip says that it has them, never 48 V. **Simulated, not on a unit of either kind yet.**
- Not known on the second kind: how much flash it has, whether soft mute and relay reach its outputs, the voltage of the 48 V, and 44.1 and 96 kHz.

**Older versions, SoundGrid 0.2.0 and AoIP 0.3.2 of ATSB Flasher 0.13.0 and 0.13.1, are made for the first kind only.** On the other one they very likely do not start: only the power LED, no network, no USB. Then 48 V and the outputs are as the box leaves them at
power-on, which nobody has measured. A version that did start would show levels and stay silent: **do not turn anything up to look for the sound.** Write a newer version, or the official update 3.1: the update mode is separate and not touched, USB in, then power on.

### Why the combined version is gone

ATSB Flasher 0.13.0 and 0.13.1 offered **SoundGrid and AoIP in one box**, version 0.3.2. It is not offered any more. Its AoIP program lies behind the first 116 KB of the flash of the controller, and how much flash the second kind has is not known. What the
update mode does with a block that does not exist is not known either: in the worst case it lands in the update mode itself, and the way back is gone. Nothing tells the kinds apart before the write, so nobody should write it, **also not with an older ATSB Flasher**.
Whoever has it in a box where it runs has the first kind, and can go on or change to one of the two above. The sources stay: [what would solve it](s32flex-plus/docs/multiboot.md#the-second-kind-of-the-s32). How much flash your S32 has, both new versions say at their USB console: SoundGrid with the
key `d` (`kb=`), AoIP with `g` (`memory=`).

A second owner of an S32 with the Lattice FPGA reported on the same day that its inputs work and its outputs are silent ([discussion 2](https://github.com/riegergogi2001/atsb/discussions/2)). Which firmware it was is not known. That it started says
that its RAM was enough for that one, so the outputs may differ between units without the RAM.

With SoundGrid from 0.2.3 on all four LEDs of the ports are lit while the box starts. If only the power LED is, the program has not started.
If your S32 stays dark or silent with one of the new versions, please say so in the issue, with what you wrote. That it runs is as useful to know.

## Old revision, with the Xilinx FPGA

**Not tested on a real one, at your own risk. Flashing is always a risk: in the worst case the box no longer works.** Whether the original firmware comes back after one of ours: nobody has tried.

ATSB for SoundGrid 1.7.0 and ATSB for AoIP 0.3.4, level Test, simulated only; which of them this version of ATSB Flasher has stands in the [table](../README.md). It warns that they are larger than the original. The manufacturer gives this box the FPGA image of the old DL32, byte for byte, so ours is that of the
[DL32](../midas-dl32/README.md#old-revision-what-the-images-do) with another name: 32 inputs, 16 outputs, both sockets, 44.1 and 48 kHz only. Its guesses, limits and steps before a first write hold here too, and so does the size: larger than
the official image. One real DL32 ran an earlier version of that SoundGrid, 1.6.2, and the original came back after it; nobody has tried either on an S32. **The order of the inputs and outputs was measured on that DL32 and is assumed here**: check each by itself.
What changed: the changelogs of the DL32 for [SoundGrid](../midas-dl32/soundgrid/CHANGELOG.md) and [AoIP](../midas-dl32/aoip/CHANGELOG.md). Images of earlier builds, SoundGrid 1.6.0 and AoIP 0.3.2 of this revision, are faulty and must not be used. **The program of the controller stays the original one,** not S32Flex+. It is another program than that of the DL32: that it sets gain and 48 V by the same message follows from the same FPGA image and is not measured.
An image of this revision must never go into the new one, nor into another model.

```sh
make image BOX=s32 REVISION=a KIND=aoip                      # or soundgrid; on the ISE computer
make -C boxes/shared/xilinx test-board BOX=s32a KIND=aoip    # its pads, with its program
```

> **Before the first firmware of ours, write the official update once with ATSB Flasher and check that the box works.**
> It shows that ATSB Flasher can write this unit and that the unit works after a complete write of the original. It does not show the return from our firmware. Unplug everything before a write: 48 V and full-scale audio are real.

One real S32 of the first kind ran both modes at 48 and 96 kHz and swapped between them in both
directions, with AoIP 0.2.0. What is offered now has not been on one yet.

| Read | For |
|---|---|
| [S32Flex+](s32flex-plus/README.md) | gateware, firmware, build and tests |
| [Dual-protocol boot](s32flex-plus/docs/multiboot.md) | layout, image hashes and hardware test results |
| [AoIP](s32flex-plus/aoip/README.md) | two networks, limits |
| [Hardware test](s32flex-plus/aoip/docs/hardware-test.md) | what is to be tested first |
| [The S32 over USB](docs/usb-image.md) | update mode, image file, how a firmware gets into the program, open questions |
| [Original firmware](../../docs/restore-original.md#s32) | the way back |

Licence: the SoundGrid and boot loader sources are `GPL-3.0-only`, see
[s32flex-plus/LICENSE](s32flex-plus/LICENSE). The AoIP sources in
`s32flex-plus/aoip/` keep `PolyForm-Noncommercial-1.0.0` with the MIT USB stub
and Apache-2.0 Inferno notice. Authors: xiaoyu and the S32Flex+ contributors, Eq-Libre (what the second kind needs),
with S32 AoIP port contributors, Rieger Gergő, Norman Alié and the OpenStagebox
contributors, and The RadioFoundry Authors. See
[LICENSES](../../LICENSES/README.md).
