# Test list for a real SD8 revision B

For the newer SD8 with the Lattice FPGA, and ATSB Flasher 0.14.0 or newer. Older versions refuse this box. Revision A has [a list of its own](test-list.md).

**What is known.** One owner connected an SD8 revision B to ATSB Flasher 0.13.1: it was recognised as `1397:00f5`, `SD8  03.00`, and nothing was written. All else is read from the official update or simulated.
**Nobody has written a real one with ATSB Flasher yet, neither the original firmware nor ours.** You may be the first. Use only a box that you can afford to lose.

> [!CAUTION]
> - **Nothing on the XLRs**, inputs and outputs, unless a step says so. No loudspeaker and no earphones in the whole list: outputs can jump to full level.
> - **Nothing in the ULTRANET sockets.** Do not open the box: there is mains voltage inside.
> - Our firmware is meant to keep gain and 48 V off. Which level of the FPGA does that was read from the original firmware, **not measured**. So measure (step 7) before anything touches an input.
> - One step after the other. **At the first result that is not as written: stop, go no further, and tell us what you saw.**

**You need** for steps 1 to 5: a USB cable without a hub, the official `Behringer_SD8_SD16_Firmware_3_1.zip`, and **a Windows computer that you can get at**. The updater of Behringer in that file runs on Windows only. If
ATSB Flasher cannot write your box back, it is the only other way that we know. Without one, do steps 1 to 3 and stop there. An X32 or M32 console shows most in steps 1 and 5.
For steps 6 to 9 also a multimeter and a network switch.

## A. Before anything is written

| | Do | Go on if | Stop if |
|---|---|---|---|
| 1 | USB out, power on. Write down what the LEDs of ports A and B do, with nothing in the ports. If you have an X32 or M32: AES50 port A to it, one input and one output | you know how your box behaves today. Without a console you have only the LEDs, and step 5 says less | it does not work as it should already now |
| 2 | Power off, USB in, power on. Start ATSB Flasher | it shows an **SD8** and **Rev B** | it shows another box or revision, or refuses it |
| 3 | Command line, writes nothing: `ATSB-Flasher restore-factory --check-only <the official .zip or .exe>` | `Official Behringer 3.1`, `Revision B (Lattice FPGA)`, `Controller update: Not needed, already 03.00`, and at the end `Checks passed. Nothing was modified.` | any line says `STOP` |

## B. The original firmware

This is the first write, and the most useful result of the whole list, also if you do nothing after it. It sends the FPGA part of the official update only, because the controller already says 03.00. The updater of Behringer always
sends both parts, so nobody has seen yet that the FPGA part alone is enough on this type.

| | Do | Go on if | Stop if |
|---|---|---|---|
| 4 | All XLRs out. Choose **Original Behringer**, select the official file, check, read, write. Leave power and USB alone until it is done | it says **written**; the command line says `the stagebox confirmed all 285 blocks` | it breaks off or reports an error. Power off, USB in, power on, and write the original **once** more. If that fails too: the updater of Behringer on Windows |
| 5 | Power off, **USB out**, power on. It does not restart by itself. Compare with step 1 | LEDs as in step 1, and the console finds it and passes sound as before | anything is different. Write the original once more, then use the updater of Behringer on Windows |

**Please report here, before you go on.**

## C. One firmware of ours, and the way back

Take **AoIP** if you have Dante devices or none of both, **SoundGrid** if you have Waves LV1. One of them is enough.

| | Do | Go on if | Stop if |
|---|---|---|---|
| 6 | All XLRs out. Update mode as in step 2. Choose **ATSB for AoIP** 0.3.4 or **ATSB for SoundGrid** 1.7.0, check, read, write | it says **written** | as in step 4 |
| 7 | OUT switch on **17-24** for AoIP, on **9-16** for SoundGrid. Power off, USB out, power on, nothing plugged in. Multimeter on DC volts: measure **all 8 inputs**, pin 2 to pin 1 and pin 3 to pin 1 | **0 V on all 8**, now and after a minute | **about 48 V, or any other clear voltage, on any input: power off at once.** Go to step 9. This would be the most important result of all |
| 8 | Port A and the computer to the same network switch. Open `http://192.168.11.99` (AoIP) or `http://192.168.10.100` (SoundGrid). The computer needs a fixed address that begins with the same three numbers and ends with another one, such as 50, mask `255.255.255.0` | the port has a link, the page opens, says SD8, shows 8 inputs, and **Gain and 48 V locked**. Take a picture of it | no link or no page after a minute: note what the LEDs do, and go to step 9 |
| 9 | **The way back.** Steps 4 and 5 again | the box works as in step 1 | as in steps 4 and 5 |

**Please report here.** Nobody has reported step 9 yet, the original after an ATSB firmware, but from an SD16 and a DL32, both of revision A.

## D. Sound, only after step 9 was right

Write the firmware of step 6 again and repeat step 7. 44.1 and 48 kHz only, and without gain: microphones do not work with it. Only one such box on the network.

| | Do | Right if |
|---|---|---|
| 10 | OUT on **1-8**, power off and on, 48 kHz. Look for it in Dante Controller, or in LV1, where it is an IONIC 16 with inputs 9 to 16 silent | it appears |
| 11 | A line signal, such as that of a mixer or an interface, to input 1, then 2 to 8 | each on its own channel, clean |
| 12 | A quiet sine to output 1, then 2 to 8, into a recorder or a meter, not a loudspeaker | each at its own XLR, clean |
| 13 | SoundGrid only: the [test of a patch](../../behringer-sd16/soundgrid/docs/hardware-checklist.md#test-of-a-patch), at 48 kHz, on a recorder or a meter | no output and no meter ever jumps to full level |

## What to send back

For each step: right, wrong or not done, and what you saw. Say which file you wrote, and at which position the OUT switch stood. Leave out serial numbers and addresses of your own network.

<!-- Copyright (c) 2026 Rieger Gergő and the ATSB contributors -->
