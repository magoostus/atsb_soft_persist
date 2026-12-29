# Behringer SD8

8 microphone inputs, 8 line outputs. ATSB Flasher shows which hardware revision you have.

**Revision B** (Lattice FPGA): ATSB for SoundGrid 1.7.0 and ATSB for AoIP 0.3.4, level Test, up to 48 kHz, gain and 48 V meant to be locked off, not measured. Simulated only, never written to a real one: start with its
[test list](docs/test-list-rev-b.md).

**Revision A** (Xilinx FPGA) has three firmwares. Which image of the first two is ready stands in the [table](../README.md).

- **[ATSB for SoundGrid](soundgrid/README.md) 1.7.0**, the first choice in ATSB Flasher: up to 96 kHz, two ports. Simulated only: the [test list](docs/test-list.md) says what a real SD8 has to show.
- **[ATSB for AoIP](aoip/README.md) 0.3.4**, compatible with Dante, two networks: in development. Simulated only, the same test list.
- **OpenStagebox 1.1.1**, shown as **SoundGrid 48 kHz**: proven on a real SD8.

The rest of this page is about the last one. The sources, the image and the driver for Waves LV1 are in
[its project](https://github.com/normanalie/OpenStagebox), not here. This folder holds only what ATSB Flasher needs to
recognise and write the image of release 1.1.1.

The released ATSB Flasher has it inside. One that was made without images asks for the `.bit` file of
[release v1.1.1](https://github.com/normanalie/OpenStagebox/releases/tag/v1.1.1), and accepts it by its SHA-256 only. The
[notices](../../LICENSES/OpenStagebox-THIRD_PARTY_NOTICES.md) of that project go with the image.

ATSB Flasher does not install the LV1 driver. Use the Manager of that project for it, or set the OUT switch to A17-24, where
the box needs none.

| Read | For |
|---|---|
| [Hardware](docs/hardware.md) | board, controller, USB, JTAG |
| [FPGA pinout](docs/fpga-pinout.md), [clocking](docs/clocking.md), [converters and preamps](docs/audio-converters-and-preamps.md), [flash memory](docs/flash-memory.md) | details. The SD16 has the same main board |
| [Original firmware](../../docs/restore-original.md) | the way back |

Licence of this folder: `PolyForm-Noncommercial-1.0.0`, © 2026 Norman Alié and the OpenStagebox contributors. The hardware
documents come from OpenStagebox, commit `2a363a0`, with changes.
