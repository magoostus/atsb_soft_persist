# The first test of 0.4.0 on an S32

Copyright (c) 2026 S32 AoIP port contributors, Rieger Gergő and the OpenStagebox contributors.

For the author of the port, who has the box. The short list; every step with commands and numbers is in the [test plan for agents](agent-test-plan.md), under the same number. Nothing of 0.3 or 0.4 has been on
an S32 yet: it is simulated and tested on the computer.

**Which version:** the numbers below are for the AoIP version alone, the simplest case: begin with it. Then the combined one, test 10.

**Before:** all inputs empty, 48 V off, outputs to a recorder or a meter, no loudspeaker and no headphones. Your last working pair of images (`a5ddeda2...` and `1b313bda...`, [bring-up](bring-up.md), section
3.11) at hand, and the SoundGrid restore set.

| | Do | Right if |
|---|---|---|
| 1 | Write the **gateware without port B** (`make images VERSION=aoip PORT_B=0`) and the new program, both of one build. Never one of them with an old other one | the console says `aoip regs ok`, `s` answers, the page says 0.4.0 |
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

## What is kept, and Switched

New in 0.4.0. After tests 1 to 5, with nothing connected to the outputs. **K0 to K8 once on a unit of each kind, K0 and K4 before all others:** on the first kind no program of anybody has written into the flash of the controller yet; that of Eq-Libre ran on the second.
**With a computer at the USB socket nothing is kept**, so the cable is out but where a test wants it. The console works all the same when it goes in later than 5 s after power-on.

| | Do | Right if |
|---|---|---|
| K0 | `g` on the console, before anything is set | `memory=....0100` or `....0080`: 256 or 128 KB. With another number nothing is kept, and the page says so. `open=0`: the update mode has locked the flash; with 1 our program has done it, please write it down |
| K1 | A name, two patches, a gain, 48 V on at one input with nothing connected; wait until the page says "kept", 20 s. Power off for a minute, on | all of it is back, the patches play, **48 V is off** |
| K2 | The same with the rate at 96 kHz | starts at 96 kHz, no click |
| K3 | Power on with MUTE ALL held until all four LEDs light up, 10 s; leave the power on until they are back to normal; power off and on | they are lit for some 11 s; then everything as in a new box |
| K3a | The same, but the power off while they are still lit; on again | everything is still there |
| K3b | The same with the USB cable put in 5 s after power-on, the button held all the time | the LEDs blink, and go back to normal soon after the cable is out |
| K4 | **Set something again, then USB in, power on, and write the original firmware. Then ours again** | the update mode is there and takes both writes, and nothing of the settings comes back |
| K5 | Change one gain and pull the power 10.0 s after it, then 10.1 s and so on up to 12.5 s: the write begins some 10 s after the change and takes 1 to 3. All of it twice | after each start the old gain or the new one, all else unchanged, never a new box and never a mixture |
| K6 | How long an erase takes. `s` and `d` on the console, right behind each other: write down `ms=` of both, the time of the program and that of the gateware, both hexadecimal ms. Cable out, three changes with half a minute after each, cable in, both once more | the time of the gateware has gained on that of the program by what the flash took: the third write has three erases of 1 KB, two of 2 KB or one of 4 KB. **Send the numbers.** For one erase the maker says 45 ms as a rule and 800 at most (GD32F303xB and GD32F303xx); the program was tested with 800, on the computer, and bears some 950 |
| K7 | A computer at the USB socket, its console open; change a gain; wait a minute; power off, cable out, on | the page says that it waits for the USB cable, and the change is gone. The same without the cable is kept |
| K8 | In Switched, joined, a computer behind port B with a `ping` ten times a second to another one behind A; change a gain three times, half a minute apart | no more than some answers late at each write, and `chain=3` all the time |
| N1 | Switched in Dante Controller, restart. One cable in A to the network, a computer at B, **a network of its own, nothing of a show in it** | the computer is reached after 3 to 7 s, at latest 44 s; audio of the box goes on. Both port LEDs go dark for a moment in every second |
| N1a | Then the clock and the audio in Switched: a second unit behind port B, patched both ways with the box and with one behind A; the box as follower and then as leader of the clock; an hour | everybody locked, `gaps` does not move |
| N2 | In that network: both cables into the same switch, with a computer that counts broadcasts (`tcpdump -n broadcast`) | the page says "both cables lead into one network", LED of B red, and not one broadcast more than before |
| N3 | N1 again; then a cable from the far end back into the network | the same, and at most a short burst. Take that cable out: B stays closed until one of the two cables of the box was out |
| N4 | Redundant again, restart, test 5 | as before |

The next four show what only a real network can. **Each in a network of its own, with nothing of a show in it.** Count with a computer how often one and the same frame comes (`tcpdump -n -e -xx`, equal lines), and write down what the page says of the ports.

| | Do | Right if |
|---|---|---|
| N5 | Two boxes, both Switched, each with A in one switch and B in another one that is not connected with the first. Power both on together, ten times, with multicast audio in one of the networks | one of them says "joined", the other one "both cables lead into one network"; no frame comes more than a few times. The two networks are one then: that is what Switched does |
| N6 | N3 while a multicast flow runs, the more channels the better, and nobody says anything else | the row is cut within a quarter of a second, and quiet from then on. Until then a packet can come many times, the more the faster the switch. Write down the type of the switch and how long it took. Not cut at all: the switch may drop the question of the box, type 0x88B5; please say so |
| N7 | N2 and N3 with a switch that has spanning tree on and holds new ports back for 30 s | never joined in N2; in N3 cut as soon as the port opens |
| N8 | A large network, 200 channels and more, a row of units behind port B; start Dante Controller on a computer behind A and let it look at everything, ten times. Wake a computer over the network, if somebody does that there. Then the same with a light desk or a media server in that network that sends Art-Net by broadcast, levels standing still, at its highest rate | the row stays joined. The same frame 9 times, each less than 10.5 ms behind the one before, is taken for a ring. If the page says "a loop, or too many broadcasts", the limits are too low: please send a recording of that moment |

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
