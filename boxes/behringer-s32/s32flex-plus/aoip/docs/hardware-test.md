# The first test of 0.3.4 on an S32

Copyright (c) 2026 S32 AoIP port contributors, Rieger Gergő and the OpenStagebox contributors.

For the author of the port, who has the box. The short list; every step with commands and numbers is in the [test plan for agents](agent-test-plan.md), under the same number. Nothing of 0.3 has been on
an S32 yet: it is simulated and tested on the computer.

**Which version:** the numbers below are for the AoIP version alone, the simplest case: begin with it. Then the combined one, test 10.

**Before:** all inputs empty, 48 V off, outputs to a recorder or a meter, no loudspeaker and no headphones. Your last working pair of images (`a5ddeda2...` and `1b313bda...`, [bring-up](bring-up.md), section
3.11) at hand, and the SoundGrid restore set.

| | Do | Right if |
|---|---|---|
| 1 | Write the **gateware without port B** (`make images VERSION=aoip PORT_B=0`) and the new program, both of one build. Never one of them with an old other one | the console says `aoip regs ok`, `s` answers, the page says 0.3.4 |
| 1a | With a voltmeter at inputs 1, 16, 17 and 32, before anything is connected to an input | 0 V. The voltage has never been measured on this box |
| 2 | **Port A alone, as before:** 48 kHz, 96 kHz, back; your loopback on channel 2; then more channels; gain; LEDs | everything as with 0.2.0. If not, stop here: the rest rests on it |
| 3 | With that gateware a cable into **port B**: `d` on the console | bits 21 to 19 of `status` say 6 (100 Mbit/s): the PHY of B is alive |
| 4 | Write the **gateware with port B** (the program stays). First port A alone once more, then B alone: page and ping over B | an address on B. If not: see "Port B" below |
| 5 | **Both cables, two separate networks.** Wait until both are "in use", then patch. Pull A, wait, back; pull B, wait, back; ten times each, at 48 and at 96 kHz, with a recorded tone | `gaps` does not move, no click |
| 6 | Both cables in one switch | B silent, its LED red, A plays on |
| 7 | One hour, then a night | no gap, no restart (`ms` on the console goes on) |
| 8 | **MUTE ALL**, see below | |
| 8a | A steady tone of -60 dBFS at outputs 1 to 16, recorded with a lot of gain. Change the rate ten times to 96 kHz and back, then pull the network cables ten times, so that the clock is lost, and put them back | no click in the recording. A mute that cut a word of such a quiet signal in two gave one sample at up to full level; so far this is mended in the simulation only |
| 10 | **The combined version** (`make images VERSION=combined`, [how](../../README.md#build-and-install)): power on with MUTE ALL held, then without, three times each. Time the change. Then test 2 and 5 once more in AoIP, and your SoundGrid loopback | AoIP, SoundGrid, as chosen; both play as alone |
| 11 | **SoundGrid on two ports** ([what is right](../../README.md#two-ports-in-soundgrid)): both cables in one switch, a tone from input 1 to LV1 and back to output 1, recorded. Pull A, wait 10 s, back, wait a minute; pull B, the same; five times each, at 48 and 96 kHz. `mode` on the console says the port. Then once more with a static LAG, if the switch has it | one short gap at each pull, none when a cable comes back, none in the minutes between |
| 9 | **Last, all inputs empty again, with a meter:** 48 V, one input at a time | that input and no other, and off again |

## On the second kind of S32

[What it is](../README.md#two-kinds-of-s32). Tests 1 to 9 hold for it too. What is special, first of all, still without loudspeaker and headphones:

| | Do | Right if |
|---|---|---|
| S1 | Write both images of one build, power on without USB, 20 s later USB | it starts: the network is there, and `s` on the console answers. Only the power LED: it does not start, go back over the update mode. **Then send what `g` says behind `memory=`**: the RAM and the flash of the controller, which nobody knows of this kind. The combined version needs 256 KB of flash (`....0100`) |
| S2 | A meter or recorder at output 1, nothing patched, power on and off three times | silence, no more click than with the original firmware |
| S3 | A tone of -40 dBFS into one output after the other, 1 to 16, at 48 kHz, then at 96 | it is at that output and at no other |
| S4 | Play, and press MUTE ALL; pull the cable; change the rate; switch off | silence each time, no noise |
| S5 | AES/EBU 1 and 2 into a receiver, a tone in outputs 13 to 16 | locked at the right rate, 13 and 14 on the first, 15 and 16 on the second |
| S6 | Input 1, after ten starts, with a signal at its lowest gain | the same level each time |
| S7 | A meter or recorder at outputs 1 and 16, playing a tone; then pull the power, and power on again. From power-on until the network is there the FPGA is empty and its pins float, the same state as after a crash, which nobody can cause on purpose. If `faults` in `s` is ever above 00, write down what was heard | silence from power-on to the first audio, no hum and no noise |

On the first kind S2, S4 and S7 are worth doing too: the new lines are driven there as well, and S5 is new for both.

**Going back:** write your last pair in the same way, gateware first. The bootloader over USB is always there: USB plugged in, then power on. The other way round to start the program: **power on without USB, plug it in 5 s later.** With USB in at power-on the box stays in its bootloader (`1397:00f7`), which is no fault.

## Port B

Its pins in `../../fpga/board.txt` come from the same source as those of port A, but no frame has ever gone through them. The outputs among them were driven low by 0.2.0, so to switch them on changes the level at
pins that were outputs already. If B gets no address: `crcb` in `GET /d` counts when frames come but cannot be read (receive pins swapped, or the sampling phase); if it stays 0 with a cable in and traffic on the network, nothing
comes at all. If a computer in network B sees no frame of the box, the transmit pins are wrong. Go back to the gateware without port B then and send what you saw.

## MUTE ALL and the lamps

While the red button is held all 16 outputs are silent, and they open some 3 s after the release. The pin, PB11, comes from public documents. Please try: press, all silent; hold for 10 s; release, the audio comes back. If nothing happens, `g` on the console says
which pin moves. Three questions besides:

1. Does the original firmware do the same, or does it silence something else too, the inputs?
2. The lamp beside an input: does it light when 48 V is on for that input, with this firmware too? Does it show anything else with the original one?
3. The AES50 SYNC lamps: are they the four port LEDs that the firmware switches?

## To decide

- After the release of MUTE ALL the outputs wait 3 s, as after a pause of the stream. Is that too long on a stage?
- Should port B be on in the usual gateware, once it has passed?

## Send back

The test ids with right or wrong, the files of `s32_record.py`, the console output of `s` and `d` in each state, the SHA-256 of both images, and what you heard. The form is at the end of the
[test plan](agent-test-plan.md#result-form). No addresses, serial numbers or names.
