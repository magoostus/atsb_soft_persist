# ATSB for SoundGrid: firmware for the Behringer SD8

> [!CAUTION]
> **Never run on a real SD8. Not for live use.** Everything below was seen in the simulation only. The firmware that is proven on an SD8 is
> [version 1.1.1](../README.md).
>
> 1. **Any input can put out 48 V.** Connect no ribbon microphone, no line output and no output of the SD8 to an input while you test.
> 2. **Plug nothing into the ULTRANET sockets.** They carry a supply that nobody has [measured](../../behringer-sd16/docs/ultranet-measurements.md).
> 3. **There is no password.** Whoever is on the network can switch on 48 V with a browser as long as LV1 does not use the unit. Safe mode, OUT switch on 17-24, is the only lock.
> 4. **Outputs can jump to full scale** when a clock or a bit goes wrong. No loudspeaker and no earphones during tests. With 1.6.1 of the same sources an output of a real DL32 jumped to full level at the moment of a patch, and the likely cause is closed in 1.7.0, in the simulation only: **keep loudspeakers and earphones off when you patch.**
> 5. **This page is for an SD8 revision A, and only for an image with `sd8` in its name.** [Revision B](../docs/test-list-rev-b.md) has an image of its own, with `sd8-b`. An SD16 has the same FPGA, and a bare image does not say which box it is for.

The [SoundGrid firmware of the SD16](../../behringer-sd16/soundgrid/README.md) 1.7.0, built for the SD8. Both boxes have the same main board, so everything but the
number of inputs is the same, and what the documents there say holds here too.

| | |
|---|---|
| Inputs | 8, gain from -3 to 60 dB in 1 dB steps, 48 V on each |
| Outputs | 8 analogue; 9 to 12 as two AES3 pairs, not to be used yet |
| Sample rates | 44.1, 48, 88.2 and 96 kHz, as clock master or slave |
| Ports | A, and B as its backup in the same network |
| Control | LV1 without a driver, a web page and an HTTP interface |
| OUT switch | 1-8 normal; 9-16 also with the fixed address 192.168.10.100; 17-24 safe mode, gain and 48 V locked off |

## How LV1 sees it

As a Waves **IONIC 16**: LV1 already has the module for it. Inputs 1 to 8 and outputs 1 to 8 are those of the SD8. Inputs 9 to 16 stay in the list and are silent; their
gain and 48 V are accepted by LV1 and do nothing.

| Module of LV1 | Inputs, outputs | Why, or why not |
|---|---|---|
| **IONIC 16** | 16, 12 | known in full from the SD16, where it runs with LV1: 1 dB steps, four sample rates, port B |
| DiGiGrid IOS | 8, 8 | the right numbers, but how LV1 controls it is not known here, and nobody has tried it |
| DiGiGrid IOX | 12, 6 | used by 1.1.1 on A17-24: outputs 7 and 8 become a headphone pair |
| Module of OpenStagebox | 8, 8 | used by 1.1.1 on A1-8: must be installed on every LV1 |

## What differs from the SD16

| | SD16 | SD8 | Where |
|---|---|---|---|
| Preamp chain | 144 bits | 72 bits. A word of any other length switches nothing | `boxes/shared/lineup/sd8.h`, `CHAIN` in `rtl/top.v` |
| Inputs with gain and 48 V | 16 | 8. A command for a higher one is refused | `boxes/shared/lineup/sd8.h` |
| Web page | 16 inputs | 8 inputs | [`web.txt`](web.txt) |
| Name in the list of the router | SD16 | SD-8 | `boxes/shared/lineup/sd8.h` |

## Before it is called proven

On a real SD8, in this order, with nothing connected to the outputs: it starts and LV1 finds it; the length of the preamp chain, which LV1 shows as the temperature, is 7.2; each
input alone on its own channel; gain on each input; 48 V on each input, with a multimeter, and on no other; safe mode; 96 kHz; the change between ports A and B; the way back to the
original firmware. The [checklist of the SD16](../../behringer-sd16/soundgrid/docs/hardware-checklist.md) says how.

## Build and test

The sources are those of the SD16. From the root of the repository:

```sh
make -C boxes/behringer-sd16/soundgrid test-top-sd8      # the complete system with 8 inputs, simulated
make firmware BOX=behringer-sd8 FIRMWARE=soundgrid       # the image, needs ISE 14.7
```

Licence: `PolyForm-Noncommercial-1.0.0 AND MIT`, as [the sources](../../behringer-sd16/soundgrid/README.md).

<!-- Copyright (c) 2026 Rieger Gergő and the OpenStagebox contributors -->
