# ATSB - All The Stage Boxes

ATSB provides alternative firmware for digital stageboxes and one desktop program, ATSB Flasher, that installs it over USB and restores the
original firmware. For the Mac there is also a virtual sound card for the same audio networks, [ATSB VSC](#atsb-vsc-for-the-mac). The project is open to firmware for any stagebox.

## The goal

**Change what a stagebox can do, quickly and without any programming.** Connect the box over USB, choose the firmware and click: SoundGrid today, a Dante-compatible network
tomorrow, and the original firmware whenever you want it back. No code, no terminal, no special tools.

ATSB is meant to become an open platform for these devices: one simple program for many boxes, to which anybody can add a firmware.

**Every bit of help is appreciated**, and most of it needs no code: try it on your own box and report what happened, lend an ear to the outputs, correct a document, tell us
about a box that is not here yet. [We are looking for testers](#testers-wanted). Let's build something great together!

ATSB is developed by Rieger Gergő as a hobby project for private and other noncommercial use. It is based on
[OpenStagebox](https://github.com/normanalie/OpenStagebox).

> [!CAUTION]
> **Not intended for live events.** Writing firmware can leave a stagebox unusable, any microphone input can supply 48 V, and any output can jump to full
> level. Use is at your own risk: to the extent permitted by law, no liability is accepted for damaged equipment or any other loss. Read the
> [disclaimer](DISCLAIMER.md) first.

![ATSB Flasher with an SD16: SoundGrid, AoIP and the original firmware](docs/images/sd16.png)

*ATSB Flasher with a simulated stagebox and placeholder files.*

## Supported stageboxes

| Stagebox | Firmware | Level | Status |
|---|---|---|---|
| Behringer SD8, revision A | [ATSB for SoundGrid 1.7.0](boxes/behringer-sd8/soundgrid/README.md), for Waves LV1 | **Test** | simulated only, up to 96 kHz. [Testers wanted](boxes/behringer-sd8/docs/test-list.md) |
| Behringer SD8, revision A | [ATSB for AoIP 0.3.4](boxes/behringer-sd8/aoip/README.md), compatible with Dante | **Test** | in development, simulated only, two networks. [The same test list](boxes/behringer-sd8/docs/test-list.md) |
| Behringer SD8, revision A | [SoundGrid 1.1.1](boxes/behringer-sd8/README.md), for Waves LV1 | **Proven** | tested on a real SD8 at 44.1 and 48 kHz. The original was written back on it several times, but nobody has reported yet that the original firmware came back after an ATSB firmware on an SD8 |
| Behringer SD16, revision A | [ATSB for SoundGrid 1.4.0](boxes/behringer-sd16/soundgrid/README.md), for Waves LV1 | **Proven** | tested on a real SD16 with LV1 at 96 kHz, including switchover between ports A and B: [details](#sd16-operating-modes). **An output can jump to full level at the moment of a patch: no loudspeakers while you patch.** The likely cause is found and closed in 1.7.0. Not recommended for large systems |
| Behringer SD16, revision A | [ATSB for SoundGrid 1.7.0](boxes/behringer-sd16/soundgrid/CHANGELOG.md), for Waves LV1 | **Test** | simulated, not on a real SD16 yet. **Closes the likely cause of the jump to full level at a patch.** New: a recorder beside LV1 at 96 kHz, and the outputs wait as long as LV1 asks for, so that boxes play together |
| Behringer SD16, revision A | [ATSB for AoIP 0.3.2](boxes/behringer-sd16/aoip/README.md), compatible with Dante | **Proven** | plays on a real SD16 at 96 kHz, also while patches are changed; 0.3.1 before it on two networks and for a night of music: [details](#sd16-operating-modes). Sound at the inputs, gain and 48 V not reported yet. Still in development |
| Behringer SD16, revision A | [ATSB for AoIP 0.3.4](boxes/behringer-sd16/aoip/README.md), compatible with Dante | **Test** | simulated, not on a real SD16 yet. Ends faults that begin after 24.86 days without a break, and hears port B while port A is flooded |
| Behringer S32, revision B (Lattice) | [ATSB for SoundGrid 0.2.2 or ATSB for AoIP 0.3.4](boxes/behringer-s32/README.md) | **Test** | simulated only, **never written to a real S32 by ATSB Flasher**. Compatible with Waves LV1, or with Dante. **Made for [both kinds of this S32](boxes/behringer-s32/README.md#two-kinds-of-the-new-revision)**, with the findings and changes of Eq-Libre. An older version ran on one real S32 at 48 and 96 kHz. The version with both in one box is not offered any more: [why](boxes/behringer-s32/README.md#why-the-combined-version-is-gone) |
| Behringer S32, revision A (Xilinx) | [ATSB for SoundGrid 1.7.0](boxes/behringer-s32/README.md#old-revision-with-the-xilinx-fpga), for Waves LV1 | **Test** | **simulated only, never written to a real one**, up to 48 kHz. Gain and 48 V are switched by the original controller, never measured. The file is larger than the original firmware: you may not be able to go back |
| Behringer S32, revision A (Xilinx) | [ATSB for AoIP 0.3.4](boxes/behringer-s32/README.md#old-revision-with-the-xilinx-fpga), compatible with Dante | **Test** | **simulated only, never written to a real one**, up to 48 kHz. Gain and 48 V as above. The file is larger than the original firmware: you may not be able to go back |
| Behringer SD8 and SD16, revision B (Lattice) | [ATSB for SoundGrid 1.7.0 or ATSB for AoIP 0.3.4](boxes/README.md) | **Test** | **simulated only, never written to a real one**, up to 48 kHz. **Gain and 48 V are meant to be locked off; the lock was read from the original firmware, not measured: measure 0 V at every input first**. [Testers wanted](boxes/behringer-sd8/docs/test-list-rev-b.md) |
| Midas DL32, revision A (Xilinx) | [ATSB for SoundGrid 1.7.0](boxes/midas-dl32/README.md#old-revision-what-the-images-do), for Waves LV1 | **Test** | **this version is simulated only.** An earlier one, 1.6.2, ran on one real DL32 with LV1 at 48 kHz: inputs, outputs, gain and 48 V in order, and the original firmware came back after it. With 1.6.1 an output jumped to full level once at a patch; the likely cause is closed, in the simulation: **no loudspeakers when you patch for the first time, watch a meter** |
| Midas DL32, revision A (Xilinx) | [ATSB for AoIP 0.3.4](boxes/midas-dl32/README.md#old-revision-what-the-images-do), compatible with Dante | **Test** | **simulated only, never written to a real one**, up to 48 kHz. The file is larger than the original firmware: you may not be able to go back |
| Midas DL32, revision B (Lattice) | [ATSB for SoundGrid 1.7.0 or ATSB for AoIP 0.3.4](boxes/midas-dl32/README.md) | **Test** | **simulated only, never written to a real one**, up to 48 kHz. Gain and 48 V are switched by the original controller; which input gets it was never measured |
| Behringer S16, revision A (Xilinx) | [ATSB for SoundGrid 1.7.0](boxes/behringer-s16/README.md), for Waves LV1 | **Test** | **simulated only, never written to a real one**, up to 48 kHz. No gain and no 48 V from us. The file is larger than the original firmware: you may not be able to go back |
| Behringer S16, revision A (Xilinx) | [ATSB for AoIP 0.3.4](boxes/behringer-s16/README.md), compatible with Dante | **Test** | **simulated only, never written to a real one**, up to 48 kHz. No gain and no 48 V from us. The file is larger than the original firmware: you may not be able to go back |
| Behringer S16 and Midas DL16, revision B (Lattice) | [S16](boxes/behringer-s16/README.md), [DL16](boxes/midas-dl16/README.md): ATSB for SoundGrid 1.7.0 or ATSB for AoIP 0.3.4 | **Test** | **simulated only, never written to a real one**, up to 48 kHz. No gain and no 48 V from us |
| Midas DL16, revision A (Xilinx) | [ATSB for SoundGrid 1.7.0](boxes/midas-dl16/README.md#old-revision-what-the-image-does), for Waves LV1 | **Test** | **simulated only, never written to a real one**, up to 48 kHz. No gain and no 48 V from us. The file is larger than the original firmware: you may not be able to go back |
| Midas DL16, revision A (Xilinx) | [ATSB for AoIP 0.3.4](boxes/midas-dl16/README.md#old-revision-what-the-image-does), compatible with Dante | **Test** | **simulated only, never written to a real one**, up to 48 kHz. No gain and no 48 V from us. The file is larger than the original firmware: you may not be able to go back |
| Midas DL8 | [ATSB for SoundGrid 1.7.0 or ATSB for AoIP 0.3.4](boxes/midas-dl8/README.md) | **Test** | **simulated only, never written to a real one**, up to 48 kHz. **Gain and 48 V are meant to be locked off; the lock was read from the original firmware, not measured: measure 0 V at every input first** |
| Midas touring boxes (DL231, DL251, DL15x, DL431 and others) | none | Not supported | an idea for later: [plan](docs/midas-touring-plan.md) |

The original firmware came back after an ATSB firmware on a real SD16 of revision A, and on a real DL32 of revision A after SoundGrid 1.6.2. From every other box nobody has reported it yet, and ATSB Flasher says so before it writes. [What the official updates say about each box](docs/original-updates.md).

**An output can jump to full level at a patch with every ATSB for SoundGrid before 1.7.0.** It was seen on a real DL32 with 1.6.1. The likely cause is found and closed, shown in the simulation, not on a box. So with 1.7.0 too: no loudspeakers and no earphones when you patch for the first time, and watch a meter. That of the S32 of revision B, 0.2.2, has other gateware without this fault.

**Proven** means that this exact firmware has run on a real unit of the same model and revision. **Test** is everything else that can be written. Neither is a statement of
suitability for live events. See
[all stageboxes and levels](boxes/README.md). ATSB Flasher displays the hardware revision, so the stagebox does not need to be opened.

## Testers wanted

**Every box and every revision counts**, including those that have no firmware yet. Untested firmware is published here too: it is marked **Test**, and ATSB Flasher says so before it writes.

| Box | What we need |
|---|---|
| Behringer SD8, revision A | The first run of SoundGrid 1.7.0 and AoIP 0.3.4 on a real box: [test list](boxes/behringer-sd8/docs/test-list.md) |
| Behringer SD16, revision A | The first run of SoundGrid 1.7.0, with the [test of a patch](boxes/behringer-sd16/soundgrid/docs/hardware-checklist.md#test-of-a-patch), and of AoIP 0.3.4. AoIP 0.3.2 with other Dante devices, best with a genuine redundant one: inputs, gain, 48 V, long runs |
| Behringer SD8 and SD16, revision B | **The first write of a real one**: the original first, then one of ours, then the original again: [test list](boxes/behringer-sd8/docs/test-list-rev-b.md) |
| Behringer S32, revision B (Lattice) | **The first run from ATSB Flasher, on either kind of this S32, and the way back to the original**: nobody has reported any of it yet. Write the original first, then ours, then the original again: [what to look at](boxes/behringer-s32/docs/usb-image.md#open-questions-for-somebody-with-a-real-s32), [hardware test](boxes/behringer-s32/s32flex-plus/aoip/docs/hardware-test.md) |
| Behringer S32, revision A (Xilinx) | The first write of a real one, the original first: [what is known](boxes/behringer-s32/README.md#old-revision-with-the-xilinx-fpga) |
| Midas DL32, both revisions | Revision A: the first run of SoundGrid 1.7.0, with the [test of a patch](boxes/behringer-sd16/soundgrid/docs/hardware-checklist.md#test-of-a-patch). Revision B: the first write of a real one, the original first. [What is known](boxes/midas-dl32/README.md) |
| Behringer [S16](boxes/behringer-s16/README.md), Midas [DL8](boxes/midas-dl8/README.md), [DL16](boxes/midas-dl16/README.md) | The first write of a real one, the original first, with a box that you can afford to lose |
| ATSB VSC, the Mac sound card | Intel Macs, and more than 16 channels |
| ATSB Flasher | Windows and Intel Macs |

ATSB Flasher shows the revision of your box without opening it. **Do not open a stagebox for this: there is mains voltage inside.** Never write a firmware to a box or revision it was not made
for. [Send a result or tell us about a box](https://github.com/riegergogi2001/atsb/issues/new/choose).

## SD16 operating modes

Each mode is a separate firmware. ATSB Flasher switches between them over USB.

| Mode | Status |
|---|---|
| **SoundGrid**, for Waves LV1 | **Tested and working on a real SD16** with versions 1.2.0, 1.3.0 and 1.4.0: inputs and outputs, gain and 48 V control from LV1, 96 kHz, one hour without errors (1.2.0). **Port B is a backup for port A**: with both cables connected, removing either one costs 2 or 3 packets per stream (1.4.0) |
| **AoIP**, compatible with Dante | **In development, optimization ongoing.** Version 0.3.2 plays on a real SD16 at 96 kHz, also while patches are changed, on one network so far; 0.3.1 did with all 12 outputs, multicast in both directions and two networks, and played a night of music. **Port B is the secondary network**: either cable can be removed without an interruption, tested with 0.3.1 and our own software as the sender, not yet with a genuine redundant device. Not tested yet: audio at the inputs, gain, 48 V, a genuine device as the clock leader, a long run with the gaps counted. [Sources and status](boxes/behringer-sd16/aoip/README.md), [porting to another FPGA](boxes/behringer-sd16/aoip/docs/porting.md) |

![The web page of an SD16 in SoundGrid mode: gain and meters of 16 inputs, levels of the outputs, network, clock](docs/images/sd16-web-page.png)

*The web page of a real SD16 with ATSB for SoundGrid 1.4.0, controlled by Waves LV1 at 96 kHz. Addresses are masked. [Features of the page](boxes/behringer-sd16/soundgrid/docs/web-page.md).*

## Latency

What the box itself adds, in milliseconds. **Calculated, not measured on a real box:** from our firmware and simulation, and the data sheets of the converter chips.

| Box and firmware | Sample rate | Microphone input to digital | Waiting before the output | Digital to line output | **Box in total** |
|---|---|---|---|---|---|
| SD8, SD16: ATSB for SoundGrid | 48 kHz | 0.25 | 1.67 | 0.22 | **2.1** |
| | 96 kHz | 0.09 | 1.67 | 0.06 | **1.8** |
| SD8, SD16: ATSB for AoIP (Dante compatible) | 48 kHz | 0.25 | 1.04 | 0.22 | **1.5** |
| | 96 kHz | 0.09 | 1.02 | 0.06 | **1.2** |
| S32: ATSB for SoundGrid | 48 kHz | 0.25 | up to 2.25 | 0.58 | **up to 3.1** |
| | 96 kHz | 0.09 | up to 1.13 | 0.29 | **up to 1.5** |
| S32: ATSB for AoIP (Dante compatible) | 48 kHz | 0.25 | 1.04 | 0.58 | **1.9** |
| | 96 kHz | 0.09 | 1.02 | 0.29 | **1.4** |

- **SoundGrid:** the network buffer and the processing of LV1 come on top; LV1 shows them. Up to version 1.5.0 the SD8 and SD16 always wait the same time before the output; from 1.7.0 as long as LV1 asks for, and the table shows the time without a wish. On the S32, LV1 sets this time for each stream, and 108 samples are the most.
- **AoIP:** the total is from the input of one box to the output of another, **with the network in it**, at the latency of 1 ms that the box starts with. More can be chosen in the controller. A computer as sender needs about 4 ms.
- The converter chips of the SD8 and SD16 are identified by how they behave, not by their print. Digital outputs have no converter, so they are a little faster.

Can you measure it? Record the signal that goes into the box and the one that comes out on two tracks of another recorder: [send us the result](https://github.com/riegergogi2001/atsb/issues/new/choose).

## The Dante-compatible part

This was the hardest part of the project, because we found nothing ready that a stagebox could use. The protocol is not published. The closest project, [Inferno-FPGA](https://github.com/Nickster90s/Inferno-FPGA)
by Nick, showed that an FPGA can do it, and parts of our control code come from there. But it works in one direction: it sends audio from a computer to the network, at 48 kHz. A stagebox has to do more:

- **send and receive at the same time**: the inputs go to the network, and the outputs play what comes back
- **96 kHz**
- **two networks at once**, so that a cable can fail without a gap
- all of it in the small FPGA that the box already has, next to gain, 48 V and a web page

So the audio part for both directions, the clock and the second network were written new for ATSB.

**It works.** On a real SD16 at 96 kHz all 12 outputs played from both networks, and either cable could be pulled without a counted gap or an audible click. The sender was our own software. Still to be tested: sound
at the inputs, gain, 48 V, a genuine redundant device and a long run with the gaps counted. That was version 0.3.1. Version 0.3.2 mends a fault that could make the outputs cut in and out after a patch was changed; it plays on a real SD16 too, the fault itself was only simulated. [Help with testing](#testers-wanted) is welcome.

## ATSB VSC for the Mac

A virtual sound card: any program on the Mac plays into the audio network and records from it. 1 to 64 channels in each direction, 48 and 96 kHz, two networks at the same time, compatible with
Dante. It is installed from ATSB Flasher under **This Mac**, or [built](mac-aoip/README.md) from the sources.

**In development.** It ran on one Mac with Apple silicon: 16 inputs and 16 outputs at 96 kHz with a real SD16 over both networks. More channels with real devices and Macs with an Intel
processor have not been tested. [What was tested](mac-aoip/README.md).

## Getting started

**New versions** of the app and of the firmware appear in ATSB Flasher from 0.12.1 on: it looks for them at its start, downloads them on a click, and takes only what is signed.

ATSB Flasher has written one real SD16, from the command line and from its window, and one real Midas DL32 of revision A. A real SD8 was written with the program that it comes from. No other box has been written with it, as far as we know: those were only simulated. See
[validation](flasher/docs/validation.md).

1. **Download ATSB Flasher** from [Releases](https://github.com/riegergogi2001/atsb/releases) (macOS 14.4 or newer): `ATSB-Flasher-macos.zip` for Apple silicon,
   `ATSB-Flasher-macos-intel.zip` for an Intel Mac, not tried on a real one yet. For Windows it must be [built](flasher/README.md#build) on that platform. From 0.12.0 on it is not signed with an Apple
   certificate: macOS blocks it at the first start until you [allow it](flasher/docs/user-guide.md#first-start-on-a-mac).
2. All ATSB firmware is included in the release; for the S32 of revision B the program also asks once for its original firmware (step 3). A build without images asks for the `.bit` files: for the SoundGrid 1.1.1 of the SD8 the file of the
   [OpenStagebox release 1.1.1](https://github.com/normanalie/OpenStagebox/releases/tag/v1.1.1), for the others an image that you [build](boxes/behringer-sd16/soundgrid/docs/build-and-test.md) with
   Xilinx ISE 14.7.
3. **Download the original firmware**: the official update 3.1 of exactly your model, from behringer.com, or from midasconsoles.com for a DL box. The SD8 and SD16 share one file. Do this before writing anything.
4. **Follow the safety instructions** below.
5. Power off the stagebox, connect USB to the computer, and power it on with the cable connected. **S16 and DL16: hold CONFIG while you switch it on.** ATSB Flasher detects it automatically.
6. Select the firmware, then click the button: **Write …**, or **Check …** if it is not proven. To use a custom image: **File > Add firmware…**. It
   needs a unique version number, such as 1.4.0.1.
7. Keep power and USB connected until ATSB Flasher reports **written**, then follow the instructions shown. In normal use, always power on the stagebox **without** USB: with USB
   connected it starts in update mode and passes no audio.

Detailed instructions: [user guide](flasher/docs/user-guide.md). In case of problems: [troubleshooting](flasher/docs/troubleshooting.md).

## Safety

- **Switch off amplifiers and powered speakers.** Do not use headphones or in-ear monitors during tests.
- **Disconnect all XLRs** before writing. Start with nothing connected afterwards.
- **48 V:** check it in the mixer before connecting anything. A saved LV1 session can enable it automatically. Do not connect ribbon microphones, line outputs or the
  stagebox's own outputs to an input during tests.
- **SD16: leave the ULTRANET sockets unconnected** and use a dedicated network: there is no password, so any device on it can change gain and 48 V.
- The stagebox contains mains voltage. Only qualified persons may open it.

## Restoring the original firmware

Two ways, with the same file: the official update 3.1 of exactly your model, from its page at behringer.com, or at midasconsoles.com for a DL box.

| Way | Computer | |
|---|---|---|
| **The updater of the manufacturer**, inside that `.zip` | Windows | **The safest way**, made for these boxes. If ours ever fails, use this one |
| **ATSB Flasher** | Mac | Start the box in update mode as in step 5, choose **Original Behringer**, select the `.zip` once and write it. Done on a real SD8, SD16 and older DL32, also after our firmware on the SD16 and the DL32. **On an S32 only simulated so far** |

Both use the update mode of the box, which our firmware never touches. If a write breaks off, bring the box into the update mode again and repeat it. The original of a DL box is called **Original Midas**, and an S16 or DL16 needs CONFIG held while you switch it on. Step by step:
[SD8 and SD16](docs/restore-original.md), [S32](docs/restore-original.md#s32), [all other boxes](docs/restore-original.md#all-other-boxes).

## Contributing

**Anybody can open a pull request.** Fork the repository, make the change, send it. Merging and releases are done by Rieger Gergő only.

**Please send proof from a real box.** I do not own every stagebox and cannot test them all myself, so a firmware change needs a photo, video or screenshot of it running on yours before it is merged
or released as proven: [what to send](CONTRIBUTING.md#proof-from-a-real-box). No box? Send it anyway as a draft, and somebody who has one can test it.

If you already have a tool or firmware of your own for one of these boxes, bring it here: the aim is one app for all of them, and your name stays on your work.

Firmware for a listed stagebox requires a folder and a short manifest, without changes to the program.
Start with the [guide and template](docs/add-a-box-or-firmware.md), then read the [contribution rules](CONTRIBUTING.md). The developer and everybody whose work is included are listed in
ATSB Flasher under **About**.

| Folder | Content |
|---|---|
| [`boxes/`](boxes/README.md) | one folder per stagebox, with one subfolder per firmware |
| [`flasher/`](flasher/README.md) | ATSB Flasher |
| [`mac-aoip/`](mac-aoip/README.md) | ATSB VSC, the virtual sound card for the Mac |
| `docs/` | general documentation |
| `tools/`, `toolchains/` | diagnostics, notes on the compilers |
| `third_party/` | unmodified third-party code |

`make help` lists the commands. What is new: [changelog](CHANGELOG.md).

## Licence

[PolyForm Noncommercial 1.0.0](LICENSE), unless a [folder says otherwise](LICENSES/README.md). This is a summary; the licence text prevails:

- You may use, change and share it for any noncommercial purpose. Pass on the licence and the lines that begin with "Required Notice".
- Charities, schools, public research, public safety, health and environmental organisations and government institutions may use it too.
- **Paid events need permission.** We treat paid events, rental, installation for customers and the sale of modified boxes as commercial. That needs the written permission of
  all rights holders of the parts used, including OpenStagebox. ATSB cannot grant it on their behalf.
- The source can be read and changed, but this is not an "open source" licence, because commercial use is not allowed.

The repository holds no firmware, updater, manual, logo or picture of a manufacturer, and no built image.

## Contributors

Who made which part is in the head of each file and in the README of each firmware.

- **Rieger Gergő**: ATSB, the SD16 and SD8 firmwares, ATSB Flasher
- **xiaoyu (xytoki), TMG0U5BY and the S32Flex+ contributors**: the Behringer S32
- **Eq-Libre**: found the second kind of the S32 and what it needs, and made the changes for it
- **Norman Alié and the OpenStagebox contributors**: the SD8 firmware and the program that all this began with
- **Julian Ruppel**: how the [old Midas DL32](boxes/midas-dl32/README.md) takes gain and 48 V, from his own working port

## Based on

- [OpenStagebox](https://github.com/normanalie/OpenStagebox): the SD8 firmware, the desktop program and the USB protocol.
- [WavesProtocol](https://github.com/shaneyake/WavesProtocol): the basis of the SoundGrid control part.
- [Inferno-FPGA](THIRD_PARTY_NOTICES.md): parts of the AoIP firmware and of ATSB VSC.
- [SoundFlex](https://github.com/soundflex-audio/soundflex): the facts of the identity by which LV1 knows a DL32 with our SoundGrid firmware. None of its code is in that one.
- [fake_d-C-](https://github.com/djludovice/fake_d-C-): a C++ implementation of the same protocol, used as a reference.

**No affiliation.** ATSB is not made, approved or supported by Behringer, Midas, Music Tribe, Waves Audio or any other company or project named here. Names
are used only to identify compatible devices and systems.
