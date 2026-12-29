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

**Version 0.4.0 in these sources has not been on an S32 yet, it is simulated.** 0.2.0, with port A only, ran on one, and a build of 0.3.2 with changes of its owner on one of the [second kind](#two-kinds-of-s32). The list for the first tests: [hardware test](docs/hardware-test.md), and for somebody who has an
AI agent beside the box: [test plan for agents](docs/agent-test-plan.md).

| Function | State |
|---|---|
| Audio at 48 and 96 kHz over port A | Hardware with 0.2.0: loopback on channel 2, 2026-12-26. Now: simulated from pin to pin, all 32 inputs and 16 outputs |
| Audio at 44.1 and 88.2 kHz | Simulated |
| The 16 outputs on eight stereo lines, for the [second kind of S32](#two-kinds-of-s32) | Simulated from pin to pin at all four rates, each output at its place, and silent when it has to be |
| AES/EBU 1 and 2: copies of outputs 13 and 14, 15 and 16 | Simulated at all four rates, with a receiver written from the standard. Never measured with an AoIP firmware |
| Two networks: the same audio on A and B, either cable may go | Simulated, program and gateware each. No frame of this gateware has gone through port B yet; its pins are those of the SoundGrid gateware of this box. `PORT_B=0` builds the gateware without it |
| Settings kept over power-off, without 48 V | Software, on a model of the flash: [below](#what-is-kept-over-power-off) |
| Redundant or Switched, chosen in Dante Controller | Simulated, program and gateware each, with a ring and a storm: [below](#redundant-or-switched) |
| Latency tab: delay and late packets of each flow | Software |
| Gain and 48 V, all 32 inputs | Software. 0.2.0 passed a live on/off check of the state; voltage and preamps have not been measured. Inputs 17 to 32 start at relay step 0 (-3 dB), 48 V off |
| Mute of the outputs until a stream has settled under a locked clock | Software: the order of the start is the one of 0.2.0. At a change of the rate soft mute and relay close before the converters go into reset; in 0.2.0 they came some 40 ms after it |
| MUTE ALL | Software. All outputs are silent while the red button is held; they open 3 s after the release, as after a pause of the stream. In the combined version the same button, held at power-on, chooses AoIP; the outputs stay silent until it is released. The page says so. Its pin, PB11, low when pressed, and what it does come from public documents of the S32Flex projects: not tried on a box yet |
| Port LEDs | Software. A: green link, red none. B without a cable: flashes with what A receives, and red once B has been in use. B with a cable: green in use, green with a short red while it looks for an address or has another clock, red when both cables lead into one network. **Green with a short dark in every second: the box is [Switched](#redundant-or-switched)** |
| Web page | Software. 0.2.0: read on one unit |
| Going back to the original firmware: [bring-up, section 5](docs/bring-up.md#5-rollback). ATSB Flasher can write the official update to an S32, simulated only | Not tested from this firmware. A SoundGrid restore set is required before any flash; it is not in this repository |

## Known gaps

- **A clock leader that does not answer** the requests for the delay (Delay_Resp) is followed, but 20 s later than another one, and our time is behind by the way through the network. Seen by Eq-Libre with a WING Rack and its
  Dante card as leader; why no answer came is not known.
- A sender that takes only the request itself for a sign of life on network B, and not the message made for it, stops every 4 s while A is out and is asked again: holes of some 0.2 s, simulated. None is known; a WING wants the
  opposite.
- The lamp beside each input is not driven by this firmware. It may hang on the 48 V itself: not confirmed.
- The AES50 SYNC lamps A and B are taken for the four port LEDs that the firmware drives: not confirmed.
- P16 (ULTRANET), ADAT and the clock pairs of AES50 are not served. The gateware keeps their outputs low and their receivers off. They are possible later features.
- A program that crashes starts again by itself, 3 s later, with soft mute and relay closed, the FPGA empty and 48 V off, and in the combined version as AoIP again: the crash is tested on an emulated processor and the choice of the loader on the computer, the whole not on a box. With USB plugged in it stays in the stock bootloader. One that hangs without a crash is not noticed, there is no watchdog. If neither page nor
  console answers: pull the power.

## Two kinds of S32

[What is known of them](../../README.md#two-kinds-of-the-new-revision). USB shows the same numbers for both, so one pair of images serves both:

| | First kind | Second kind | This firmware |
|---|---|---|---|
| RAM of the controller | 48 KB | less than 48 KB. A program linked for 32 KB did not start either, one for 20 KB did (its owner) | stays within 20 KB: 11,360 bytes, 4,096 kept for the stack, which takes some 750 at most |
| Flash of the controller | 256 KB | not read by anybody. A program of 65,036 bytes ran there (its owner), so more than 71 KB, and this family has 128 KB then | the program ends below 72 KB, in the blocks that were written there; the settings lie at the end of the first 128 KB, and only if the chip says that it has them |
| Outputs | two lines of 8 channels | eight lines of 2 channels, order found by its owner | both, all the time |
| D2, E2, F2, E19 | not known what they do | with them high it plays | high |

**Does it harm the first kind?** All 63 balls that the gateware drives are outputs in the official image 3.1 too, and there is one such image for both kinds. The build checks that
([`check_balls.py`](tools/check_balls.py)). The 15 new ones are never released there. The four pins are at a fixed level there: nothing drives them inside of the FPGA, and such an input counts as high, so they were read as high, by the owner of the second kind and
again here. That is read from the image, not measured on a unit of the first kind.

**When the outputs are silent**, on either kind of lines: until the program has the converters running; without `R_MCU_RUN`, which the program withdraws at each change of the clock; and without the clock of the converters. While no stream has settled and while MUTE ALL is held the samples themselves are zero. Whether soft mute and relay (PA8, PB10) reach the outputs of the second kind is not known, so nothing relies on them there.

**After a crash** soft mute and relay close first, then 48 V goes off, and some 2 ms later the FPGA is emptied: it no longer drives any line until the program loads it again. Its pins float then, as at every power-on. The order is
tested on an emulated processor; that the outputs are silent in that state has not been measured on a unit of either kind.

## What is kept over power-off

Simulated and tested on the computer, never on an S32. Subscriptions, names, latency, rate and preferred leader were kept by the version of Eq-Libre on their own unit, whose way this follows.

| | |
|---|---|
| Kept | names of the unit and of the channels, subscriptions of the outputs, multicast flows, latency, sample rate, preferred leader, fixed addresses, Redundant or Switched, gain of the inputs, full scale of the outputs |
| **Never kept** | **48 V: off after every start.** The outputs open as after any start: under a locked clock, 3 s after a stream has settled |
| When it is written | 10 s after the last change, only what has changed, 6 times an hour at most, 20 s after power-on at the earliest, only with a locked clock and with **no computer at the USB socket**. The page says at "Settings" what it waits for |
| Clear everything | "Forget settings" on the page, or **MUTE ALL held for 10 s from power-on**, which needs no network: all four port LEDs light up. **Leave the power on until they are back to normal**, some 21 s after power-on: only then the flash is empty, and whoever switches off before finds everything again. If they blink it cannot be cleared: take the USB cable out, or the flash does not take it. 48 V goes off, and all is as in a new box. "Clear" in Dante Controller sets back what belongs to the network, and that is kept then |
| After a write over USB | nothing of before is taken, also when the same file was written again: ATSB Flasher gives each write of this firmware a number, from 0.14.1 on, and an older one is not offered it. Another tool clears only with another file |
| After three crashes since power-on, however far apart | not used, until the power goes, because it may be the reason. It stays in the flash: "Forget settings" and MUTE ALL held from the start of the program clear it then too. After the first and the second crash the button does not clear |

**It cannot reach the update mode.** That one lies in the same flash, below `0x08002000`, and is the only way to another firmware. So:

- One function erases and writes, [`s32_flash.c`](fw/s32_flash.c), and takes no address outside of the 8 KB from `0x0801E000` to `0x0801FFFF`. It asks that anew right before each erase and each word, and gives the controller no other order than one for a page or a word. The build looks for the two keys of the flash and for the addresses of its controller, in the machine code and in every byte of the tables ([`check_flash_alone.py`](fw/check_flash_alone.py)): the keys are in no other place, and the addresses only where the controller is locked and, the first one alone, where the speed of the flash is set. A key or an address that a program puts together from other numbers would not be found.
- Pages of this family have 1, 2 or 4 KB, and which one the second kind has is not known. Each of the two copies has 4 KB and begins at a multiple of it, so an erase never reaches out of the area.
- If the chip gives a size that is none, or less than 128 KB, nothing is kept, and page and console say so. If a smaller chip said 128 KB and repeated itself behind its end, the area would fall onto our own program and not onto the update mode.
- The two copies are written in turns, each with a number and a check sum that comes last. Tested on a model of the flash controller with the power gone in the middle of each of 12,408 steps: the settings of before or the new ones, never a part.
- Nothing is written in a crash. Locking the flash is the first thing that the program does, whatever the update mode has left, and it does it again after each erase and each word.

**An erase holds the processor up**, not the audio, which is the matter of the gateware. The maker says 45 ms as a rule and 800 ms at most, the same for the controllers with 128 KB (data sheet GD32F303xB, Rev 1.3) and with 256 KB (GD32F303xx, Rev 3.5). Nobody has measured it on an S32. There are up to four in a write, or eight in a
clearing, never two without 0.1 s between them, in which the program does all else. With 800 ms for each the simulated program is silent for 820 ms at most; the gateware waits 1,000 before it takes the program for dead and parts the sockets of a box that is Switched. An erase that does not end is given up after some 4 s.

## Redundant or Switched

Dante Controller offers it for this box, in "Network Config". The choice comes into force with the restart that Dante Controller asks for, and is kept. **Redundant, two separate networks, is the state of a new box and after a clearing.**

**Switched is kept over power-off.** A box that was left in it joins its two sockets again at every power-on, until somebody sets Redundant or clears everything. The port LEDs show it only with a cable in: that socket goes dark for a moment
in every second. Without a cable A is red and B dark, as in Redundant.

**Switched is one network on both sockets**, with a small switch between them in the gateware, for boxes in a row. Simulated only. The version of Eq-Libre, whose switch this is, ran on their unit; what follows is new.

> [!WARNING]
> **Both cables into one network is a ring**, in which every broadcast goes round for ever and can stop every device of a show. The box looks for that before it joins the sockets, but a switch in the way that holds messages back can hide a ring.
> Use Switched only for boxes in a row, never to be safe against a broken cable. That is Redundant.
>
> **A box that is Switched joins what its two cables lead to.** With A in the primary and B in the secondary network at the next job, it makes one of them, over a line of 100 Mbit/s. So before a box is used with two networks: put one cable in and look at its LED, which goes dark for a
> moment in every second when the box is Switched, and set Redundant again, or hold MUTE ALL for 10 s from power-on.

- With two cables the sockets start apart. The box sends a broadcast out of both twice a second. If one comes back at the other socket, both lead into one network, and one of them **stays closed**. No group frame of others has passed until then.
- They are joined 3 s after somebody else was heard at both, or after 40 s if nobody was: a switch with spanning tree lets nothing through a new port for half a minute. Each box adds a time of its own to that, up to 4 s, and asks once more out of both sockets right before it joins them, and
  again right after it. So of two boxes that make a ring only together, because each has A in one network and B in another, the second one hears its question come back through the first and stays apart. Only if both join within some 40 ms, about one time in 50, both are joined for the moment
  that the question behind it takes, less than a millisecond.
- Joined, the box goes on asking, ten times a second. A ring that is closed later cuts it at the first frame of ours that comes back, or as soon as any frame for everybody, for a group or for an address that nobody has been heard with has come in again 8 times, each time within 10.5 ms. In simulations
  with these values and a stream of audio that takes 10 to 20 ms behind a switch with short queues. Behind one with deep queues a frame needs longer than that for its way round, and equal ones are not noticed: then it is the question that cuts the ring, within 0.1 to 0.25 s (143 ms in `make sim-switch`, closed right behind a question),
  **and only if the question gets through.** A network that drops frames of an unknown type (0x88B5) leaves such a ring standing as long as the stream runs.
- **What cuts a row that has no ring:** the same frame nine times, byte for byte, each less than 10.5 ms behind the one before, if it is for everybody, for a group or for a device that has not spoken since a cable of the box was moved. Some tools send such a burst to wake a
  computer, and lighting or video data can be like that: Art-Net with levels that stand still and no running number, from a sender faster than some 96 frames a second. Or 4,096 group frames within 84 ms without multicast audio, a third of the line at least. Both are chosen by reckoning, not measured in a real network. Until a cable is moved the boxes behind are silent then.
- **It does not try again by itself**, only after one of its two cables was out, or after Redundant and back. The page says which port is closed, its LED is red, and the box goes on over the other one.
- Port B is the closed one. When B has been in use alone and a cable comes to A, then A is, so that nothing stops.
- If the program stands still for a second, the sockets are parted.
- **A row whose two ends both go into the network is a ring too.** Each box in it closes a socket then, and one in the middle may be cut off.
- Every box in a row adds its part to the way of a packet: up to 0.03 ms for one of audio, more behind others. A line has 100 Mbit/s for all boxes behind it together.

Whoever chooses Switched with both cables in one switch keeps the audio of one of them, and only of one.

## Left out

| From the packages of Eq-Libre | Why not |
|---|---|
| The next try 40 s after a ring was found | each one lets group frames go round again: see above |
| A restart of the whole box for another choice | with USB plugged in the box would stay in its bootloader, and 48 V would go off. The network part alone begins again |
| Counters of the clock in the fields of port B on the page | the page would say something else than its rows. They are on the console: `c` |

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
until the page says "in use" for both, then patch; "Switched" is [another mode](#redundant-or-switched); both networks need the same clock leader; both cables in one switch: B stays silent.

## Folder layout

| Path | Content |
|---|---|
| `rtl/` | gateware of the board: top level, clocks, SPI bridge, MDIO, converters, sequence of a sample, memories |
| `fw/` | program of the GD32: start and main loop, board, converters, preamps, LEDs, console, settings in the flash, the two ports as one network. `fw/tests/`: its tests |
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
make sim-switch sim-chain   # Switched: the switch alone, with a ring and a storm, then the whole gateware
make test-networks       # what a controller sees and does: Redundant, Switched, and after power-off
make -C fw fw LOG=1      # a program that remembers what it says about flows, for GET /l: to look for a fault, never for a release
make test-fault          # a crash, on an emulated processor: needs qemu-system-arm
```

| | 0.2.0 | 0.3.1, both ports | 0.3.3, both ports | 0.4.0, both ports | There is |
|---|---|---|---|---|---|
| LUTs | 7,502 | 10,388 | 11,016 | 14,634 | 24,288 |
| Block RAMs | 15 | 16 | 16 | 30 | 56 |
| 100 MHz clock reaches | 109.8 MHz | 121.2 MHz | 113.0 MHz | 116.2 MHz | |
| Program, flash | 46,036 bytes | 53,152 bytes | 53,724 bytes | 59,344 bytes | 65,536: the blocks that were written to the second kind and ran. 141,312 in the combined version |
| Program, RAM without the stack | 9,752 bytes | 11,000 bytes | 11,136 bytes | 11,360 bytes | 16,384 |

## Authors and licence

Copyright (c) 2026 S32 AoIP port contributors: the port, its gateware and program of the board, and what one S32 showed. The default licence is
`PolyForm-Noncommercial-1.0.0`; see the repository
[LICENSES](../../../../LICENSES/README.md) and [LICENSE](../../../../LICENSE).

The second kind of S32, the start of the registers, the leader without answers, the signs of life on both networks and the renaming: found by Eq-Libre on a unit of their own, with changes that
were published for use under the licence of this folder. From 0.4.0 on what is kept over power-off, the switch between the sockets, the choice in Dante Controller, the order of its clock
record and the log of the flows too: taken over, some of it rewritten for this source.

Parts of ATSB AoIP, Copyright (c) 2026 Rieger Gergő, Norman Alié and the
OpenStagebox contributors, are in adapted S32 modules and are built from `boxes/behringer-sd16/aoip`, under the same PolyForm Noncommercial 1.0.0 licence with its Required
Notice. `fw/arc.c`, `fw/info.c` and `fw/mdns.c` there are adapted from Inferno-FPGA (Apache-2.0): [notice](../../../../LICENSES/Inferno-FPGA-NOTICE.txt).
`fw/s32_usb.c` is adapted from the RadioFoundry GD32F30x USB stub under
the MIT licence; see [LICENSES/MIT-RadioFoundry.txt](LICENSES/MIT-RadioFoundry.txt)
and the repository [third-party notices](../../../../THIRD_PARTY_NOTICES.md).
