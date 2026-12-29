# S32Flex+ AoIP for the Behringer S32

The AoIP version of [S32Flex+](../README.md), and the AoIP mode of the combined one. How to build images, pack and write them is there.

> [!CAUTION]
> Not for live use. A wrong image, a 48 V setting or a clock fault can damage a box,
> a microphone or a loudspeaker. This folder has no image and no manifest. ATSB Flasher
> can write an S32, [simulated only](../../docs/usb-image.md).
>
> **There is no password.** Whoever is on the network can switch on 48 V with a browser. It is off at every start and needs a second, confirmed step.

> **For the Behringer S32 only, not for a Midas DL32.** A DL32 is not simply an S32: its original gateware drives eight more output lines, and it has another controller program. Nobody has tried this firmware on one.

AoIP gateware and firmware for the Behringer S32: 32 microphone inputs, 16 analog outputs, and Dante-compatible audio over two networks, port A and port B. With a web page for gain, 48 V and
output levels. This project has nothing to do with Audinate, Behringer or Waves, and none of them has approved it. "Dante" is a trademark of Audinate and stands here only for what the firmware
works with.

**Version 0.3.4 in these sources has not been on an S32 yet.** 0.2.0, with port A only, ran on one, and a build of 0.3.2 with changes of its owner on one of the [second kind](#two-kinds-of-s32). The list for the first tests: [hardware test](docs/hardware-test.md), and for somebody who has an
AI agent beside the box: [test plan for agents](docs/agent-test-plan.md).

| Function | State |
|---|---|
| Audio at 48 and 96 kHz over port A | Hardware with 0.2.0: loopback on channel 2, 2026-12-26. Now: simulated from pin to pin, all 32 inputs and 16 outputs |
| Audio at 44.1 and 88.2 kHz | Simulated |
| The 16 outputs on eight stereo lines, for the [second kind of S32](#two-kinds-of-s32) | Simulated from pin to pin at all four rates, each output at its place, and silent when it has to be |
| AES/EBU 1 and 2: copies of outputs 13 and 14, 15 and 16 | Simulated at all four rates, with a receiver written from the standard. Never measured with an AoIP firmware |
| Two networks: the same audio on A and B, either cable may go | Simulated, program and gateware each. No frame of this gateware has gone through port B yet; its pins are those of the SoundGrid gateware of this box. `PORT_B=0` builds the gateware without it |
| Latency tab: delay and late packets of each flow | Software |
| Gain and 48 V, all 32 inputs | Software. 0.2.0 passed a live on/off check of the state; voltage and preamps have not been measured. Inputs 17 to 32 start at relay step 0 (-3 dB), 48 V off |
| Mute of the outputs until a stream has settled under a locked clock | Software: the order of the start is the one of 0.2.0. At a change of the rate soft mute and relay close before the converters go into reset; in 0.2.0 they came some 40 ms after it |
| MUTE ALL | Software. All outputs are silent while the red button is held; they open 3 s after the release, as after a pause of the stream. In the combined version the same button, held at power-on, chooses AoIP; the outputs stay silent until it is released. The page says so. Its pin, PB11, low when pressed, and what it does come from public documents of the S32Flex projects: not tried on a box yet |
| Port LEDs | Software. A: green link, red none. B without a cable: flashes with what A receives, and red once B has been in use. B with a cable: green in use, green with a short red while it looks for an address or has another clock, red when both cables lead into one network |
| Web page | Software. 0.2.0: read on one unit |
| Going back to the original firmware: [bring-up, section 5](docs/bring-up.md#5-rollback). ATSB Flasher can write the official update to an S32, simulated only | Not tested from this firmware. A SoundGrid restore set is required before any flash; it is not in this repository |

## Known gaps

- **A clock leader that does not answer** the requests for the delay (Delay_Resp) is followed, but 20 s later than another one, and our time is behind by the way through the network. Seen by Eq-Libre with a WING Rack and its
  Dante card as leader; why no answer came is not known.
- A sender that takes only the request itself for a sign of life on network B, and not the message made for it, stops every 4 s while A is out and is asked again: holes of some 0.2 s, simulated. None is known; a WING wants the
  opposite.
- Patches, names, latency and sample rate are lost at power-off: a controller has to set them again.
- The lamp beside each input is not driven by this firmware. It may hang on the 48 V itself: not confirmed.
- The AES50 SYNC lamps A and B are taken for the four port LEDs that the firmware drives: not confirmed.
- P16 (ULTRANET), ADAT and the clock pairs of AES50 are not served. The gateware keeps their outputs low and their receivers off. They are possible later features.
- A program that crashes starts again by itself, 3 s later, with soft mute and relay closed, the FPGA empty and 48 V off, and in the combined version as AoIP again: the crash is tested on an emulated processor and the choice of the loader on the computer, the whole not on a box. With USB plugged in it stays in the stock bootloader. One that hangs without a crash is not noticed, there is no watchdog. If neither page nor
  console answers: pull the power.

## Two kinds of S32

[What is known of them](../../README.md#two-kinds-of-the-new-revision). USB shows the same numbers for both, so one pair of images serves both:

| | First kind | Second kind | This firmware |
|---|---|---|---|
| RAM of the controller | 48 KB | less than 48 KB. A program linked for 32 KB did not start either, one for 20 KB did (its owner) | stays within 20 KB: 11,136 bytes, 4,096 kept for the stack, which takes some 750 at most |
| Outputs | two lines of 8 channels | eight lines of 2 channels, order found by its owner | both, all the time |
| D2, E2, F2, E19 | not known what they do | with them high it plays | high |

**Does it harm the first kind?** All 63 balls that the gateware drives are outputs in the official image 3.1 too, and there is one such image for both kinds. The build checks that
([`check_balls.py`](tools/check_balls.py)). The 15 new ones are never released there. The four pins are at a fixed level there: nothing drives them inside of the FPGA, and such an input counts as high, so they were read as high, by the owner of the second kind and
again here. That is read from the image, not measured on a unit of the first kind.

**When the outputs are silent**, on either kind of lines: until the program has the converters running; without `R_MCU_RUN`, which the program withdraws at each change of the clock; and without the clock of the converters. While no stream has settled and while MUTE ALL is held the samples themselves are zero. Whether soft mute and relay (PA8, PB10) reach the outputs of the second kind is not known, so nothing relies on them there.

**After a crash** soft mute and relay close first, then 48 V goes off, and some 2 ms later the FPGA is emptied: it no longer drives any line until the program loads it again. Its pins float then, as at every power-on. The order is
tested on an emulated processor; that the outputs are silent in that state has not been measured on a unit of either kind.

## Left out

Two parts of the same source are not in this version. They ran on the unit of their author, as reported there.

| | Why not now |
|---|---|
| "Switched" or "Redundant" chosen in Dante Controller | It puts an Ethernet switch into the way of every packet, also with two networks. With both cables in one network it finds the ring by a frame of ours that comes back, one a second, cuts port B off for 40 s and tries again: each time groups can go round for up to a second, which can disturb the whole network. The choice has to outlive the power, see below. And it changes what the other boxes say to a controller, which broke a test |
| Subscriptions, names, latency and rate kept over power-off | The program would erase and write the flash of the controller, where the update mode lies too, and there is no other way back than that one. Which chip the second kind has, and so the size of a page, is not known. Its tests write to an array, not to a flash. What a kept setting must not do, and how it is cleared, is [planned](../../../../docs/saved-settings.md) for all boxes |

Sending the preamp settings again some seconds after the start is left out too: the reason of the silent input was found later, and it was another one.

## Known limit: a computer as clock leader

A computer that leads the clock behind a USB network adapter sends its times up to 0.45 ms late and unevenly. The box follows such a leader without ever locking, and its outputs stay silent.
Let the box lead then, or connect the computer with a real network port: over a Thunderbolt adapter the same computer was followed within 10 s (**Hardware**).

## What fits on the line

A port has 100 Mbit/s. A packet takes 75 bytes and 3 for each sample on it. The limits are those of 0.2.0:

| | Up to 48 kHz | Above |
|---|---|---|
| To others | 32 channels in all flows together: all 32 inputs once, 8 flows of 4 channels, 51 Mbit/s at 48 kHz | 1,300 bytes in the time of 16 samples, 62 Mbit/s at 96 kHz: 16 inputs in two flows of 8 (44 Mbit/s) and 6 channels more. **All 32 inputs at 96 kHz would take 88 Mbit/s and are refused**, "no room" |
| From others | 8 flows for the 16 outputs, asked for with 4 channels each | the same, 44 Mbit/s for 16 outputs at 96 kHz |

Every channel sent to a second receiver counts twice, unless it is a multicast flow. Port B carries the same packets as port A, so it needs the same and gives no room.

## Two networks

What it does and what not: the [SD16 firmware](../../../behringer-sd16/aoip/README.md#two-networks), whose program and network gateware this is. In short: a cable of each network into A and B, wait
until the page says "in use" for both, then patch; no "switched" mode; both networks need the same clock leader; both cables in one switch: B stays silent.

## Folder layout

| Path | Content |
|---|---|
| `rtl/` | gateware of the board: top level, clocks, SPI bridge, MDIO, converters, sequence of a sample, memories |
| `fw/` | program of the GD32: start and main loop, board, converters, preamps, LEDs, console. `fw/tests/`: its tests |
| `sim/` | benches of the whole gateware at its pins |
| `second_kind.lpf.txt` | balls of the stereo lines. The others are in `../fpga` |
| `tools/` | [`s32_record.py`](tools/s32_record.py), which records what the box says during a test; [`check_balls.py`](tools/check_balls.py), which balls the finished gateware drives |
| `docs/` | [how the port is built](docs/port-plan.md), [hardware test](docs/hardware-test.md), [test plan for agents](docs/agent-test-plan.md), [bring-up of 0.2.0](docs/bring-up.md), [its review](docs/review-0.2.0.md), [SoundGrid study](docs/soundgrid-study.md) |
| `LICENSES/` | MIT text for `fw/s32_usb.c` |

Everything about the network, in program, gateware and web page, is in [`boxes/behringer-sd16/aoip`](../../../behringer-sd16/aoip/README.md) and is built from there.

The S32 has a Lattice ECP5 25k FPGA and a GD32F303 Cortex-M3 processor. The
firmware uses the stock USB bootloader entry. The program lies at `0x08002000` when it is alone in the
box, and at `0x0801D000` behind the loader (`SLOT=shared`). Packing it needs a key that is not in this repository.

## Build and test

Needed: Python 3.11 or newer, a C compiler, Icarus Verilog, Yosys, nextpnr-ecp5 and ecppack (OSS CAD Suite has them), `arm-none-eabi-gcc`; no C library for it. No target writes to a unit.

```sh
make synth               # gateware with both ports
make synth PORT_B=0      # gateware, port A alone
make fw                  # program alone in the box: build/fw/fw.bin, not packed
make fw SLOT=shared      # program for the combined version: build/fw-shared/fw.bin
make test-fw sim-top     # the usual tests, some 30 minutes; `make help` has all of them
make sim-bridge          # the start of the SPI bridge
make sim-audio           # the outputs of both kinds, and all else that carries audio, at four rates: some 10 minutes
make test-fault          # a crash, on an emulated processor: needs qemu-system-arm
```

| | 0.2.0 | 0.3.1, both ports | 0.3.3, both ports | There is |
|---|---|---|---|---|
| LUTs | 7,502 | 10,388 | 11,016 | 24,288 |
| Block RAMs | 15 | 16 | 16 | 56 |
| 100 MHz clock reaches | 109.8 MHz | 121.2 MHz | 113.0 MHz | |
| Program, flash | 46,036 bytes | 53,152 bytes | 53,724 bytes | 57,344, so that it ends below 64 KB: how much the second kind has is not known, the first one has 256 KB. 141,312 in the combined version |
| Program, RAM without the stack | 9,752 bytes | 11,000 bytes | 11,136 bytes | 16,384 |

## Authors and licence

Copyright (c) 2026 S32 AoIP port contributors: the port, its gateware and program of the board, and what one S32 showed. The default licence is
`PolyForm-Noncommercial-1.0.0`; see the repository
[LICENSES](../../../../LICENSES/README.md) and [LICENSE](../../../../LICENSE).

The second kind of S32, the start of the registers, the leader without answers, the signs of life on both networks and the renaming: found by Eq-Libre on a unit of their own, with changes that
were published for use under the licence of this folder and are taken over in part, rewritten for this source.

Parts of ATSB AoIP, Copyright (c) 2026 Rieger Gergő, Norman Alié and the
OpenStagebox contributors, are in adapted S32 modules and are built from `boxes/behringer-sd16/aoip`, under the same PolyForm Noncommercial 1.0.0 licence with its Required
Notice. `fw/arc.c`, `fw/info.c` and `fw/mdns.c` there are adapted from Inferno-FPGA (Apache-2.0): [notice](../../../../LICENSES/Inferno-FPGA-NOTICE.txt).
`fw/s32_usb.c` is adapted from the RadioFoundry GD32F30x USB stub under
the MIT licence; see [LICENSES/MIT-RadioFoundry.txt](LICENSES/MIT-RadioFoundry.txt)
and the repository [third-party notices](../../../../THIRD_PARTY_NOTICES.md).
