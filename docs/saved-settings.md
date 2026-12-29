# Settings that survive power-off

Copyright (c) 2026 Rieger Gergő and the ATSB contributors.

**Built for one box: AoIP 0.4.0 of the [S32 with the Lattice FPGA](../boxes/behringer-s32/s32flex-plus/aoip/README.md#what-is-kept-over-power-off), simulated, never on a real one. For all others this is a plan.**
They forget everything at power-off. With SoundGrid, LV1 brings gain back from its session; with AoIP nothing does. In future the box keeps **everything
that somebody set**:

| What | SoundGrid | AoIP |
|---|---|---|
| Address of each port: **automatic (DHCP) or fixed**, with mask and gateway | yes | yes, for both networks |
| Name of the box, names of the channels | name of the box | yes |
| Gain and digital trim of each input | until LV1 sets its own | yes |
| Patches: which sender feeds which output | LV1 does this | yes, as other devices on such a network do |
| Sample rate, clock leader or follower, latency | LV1 does this | yes |
| Mute and level of the outputs | yes | yes |
| **48 V** | **never** | **never** |

All of it together takes less than 4 KB.

**48 V never comes back by itself.** It stays off after every start, whatever was saved.

## What must still work with a wrong setting

- **A wrong fixed address must not lock anybody out.** On the S32, which has no OUT switch: MUTE ALL held for 10 s from power-on clears everything, if the power then stays on until the port LEDs are back to normal. On the others one position of the OUT switch at power-on ignores what is saved and starts as today, as 9-16 does now for SoundGrid with its known address. The web page and
  ATSB Flasher say which one.
- **Clear everything** is one button on the web page, and writing a firmware or the original one clears it too.
- **Outputs stay muted** until the clock is locked and the audio has settled, also with saved patches: nothing starts by surprise.
- Settings of another version are used only as far as they are understood. A damaged copy is ignored, and the box starts as today.
- The web page shows what is saved and what is only set until power-off.

## Two ways, for the SD8 and SD16 of revision A

| | A. The flash memory that is there | B. A small processor on the connector X4 |
|---|---|---|
| Who can use it | everybody, as a normal firmware | only somebody who may open the box: there is mains voltage inside |
| Hardware | none | for example an RP2040, 3.3 V, with its own supply. No radio beside the microphone inputs |
| Room | the flash has 1 MB, the largest image takes about 0.6 MB (**Verified**). Settings need less than 4 KB | plenty |
| Also possible | nothing else | logs, and the web page outside the FPGA, whose program memory is nearly full. Too slow for audio |
| Difficulty | the original controller drives the same bus while the box runs. Two drivers at once can spoil a write, or the image | JTAG is slow, and what it writes needs the same checks as the web page |

**A comes first.** B only if A cannot be made safe. How the memory and the bus are wired: [flash memory](../boxes/behringer-sd8/docs/flash-memory.md), [balls of the controller](../boxes/behringer-sd8/docs/fpga-pinout.md#controller).

## Steps for A

Each one ends with a result that is written down. Without it the next one does not begin.

1. **Only listen.** Count on a real SD16 when the controller uses the bus: at the start, in quiet, when gain and 48 V change. Nothing is driven.
2. **Read** the identifier of the flash in a gap, and compare. Still nothing is written.
3. **Simulate** the bus with both drivers, and power lost at every moment of a write.
4. **Write one page** far behind the image, on a unit whose owner agrees, with the original firmware at hand. The update mode over USB is separate, so a spoiled image can be written again.
5. **Two copies with a number and a check sum**, written in turns, so that a power loss never loses both. A page is written only some seconds after the last change, because flash wears out.

Before step 4: does a write of ATSB Flasher touch these pages? The update mode of revision A also writes to [a second page](../boxes/behringer-sd8/docs/flash-memory.md#2-the-second-write).

## The S32

It has a processor with flash of its own, and our program runs there. So what is kept lies behind the program, and no other controller is in the way. The danger is another one: the update mode lies in the same flash. How that is kept out, what is kept and
when it is written: [its README](../boxes/behringer-s32/s32flex-plus/aoip/README.md#what-is-kept-over-power-off). Of the list above it does all of the column AoIP but the mute of the outputs, which this firmware does not have as a setting.

**Switched is kept over power-off too:** a box that was left in it joins its two sockets again at every power-on, until somebody sets Redundant or clears everything. The port LEDs show it only with a cable in, dark for a moment in every second.
[What that means with two networks](../boxes/behringer-s32/s32flex-plus/aoip/README.md#redundant-or-switched).

| Rule | How on the S32 |
|---|---|
| Never 48 V | it is not among what is kept, and a test looks for it |
| Outputs muted until the clock is locked | the start is the same with and without settings |
| A damaged or foreign copy is ignored | a check sum over all of it, two copies, and the older one counts then |
| Writing a firmware clears it | each copy names the check sum of the program that made it. ATSB Flasher puts a number of its own into each write of a program that asks for it, so that the same file written again clears it too. Whether the original was in the box in between does not matter |
| Settings of another version | ignored: simpler than to understand a part of them |
| Clear everything | "Forget settings" on the page; MUTE ALL held for 10 s from power-on. Both are in force at once and in the flash 20 s after power-on at the earliest: the port LEDs, or the page, say when it is done, and the power must stay on until then |
| Settings that make the program crash | after three crashes since power-on they are not used, but they stay in the flash. The page and MUTE ALL clear them then too |
| Wear | 10 s after the last change, only when something has changed, 6 times an hour |

SoundGrid of the S32 keeps nothing: LV1 brings its settings back.
