# DL32 B PLL8 0.3.5.16 validation

**Hardware pending.** This experimental build targets Midas DL32 revision B with a Lattice LFE5U-25F, unit 1. The Midas controller is unchanged. Tests ran offline with simulated equipment. No physical USB flash or hardware clock, audio or failover measurement was performed.

The FPGA image SHA-256 is `41745edb86c1a3a39f0e1c3b27ee854a923d956754cc195597e0f1d603f917e7`. The source stamp is `988c819+` and the standard placement seed is 1. The source patch includes all changes since 0.3.5.14, including the previous 0.3.5.15 build.

## Resource checks

| Resource | 0.3.5.15 | 0.3.5.16 | Capacity |
|---|---:|---:|---:|
| Bitstream bytes | 454,964 | 446,689 | 582,690 |
| USB pages | 223 | 219 | 285 |
| RISC-V binary bytes | 47,555 | 46,742 | 49,152 |
| Combinational cells | 15,198 | 14,783 | 24,288 |
| Flip-flops | 11,469 | 10,533 | 24,288 |
| Block RAMs | 47 | 47 | 56 |
| Estimated stack bytes | 960 | 960 | 1,280 |
| Compressed web page bytes | 7,297 | 6,586 | — |

The changes freed 936 flip-flops, 415 combinational cells and 813 bytes of program space. There are 2,410 program bytes and nine block RAMs left. The bitstream shrank by 8,275 bytes. All timing constraints passed, including 107.00 MHz for the 100 MHz audio processing domain, 69.35 MHz for the 16 MHz domain and 60.11 MHz for the 49.15 MHz PLL constraint.

## Simulated

- The 20 ms guard and PLL8 module source match 0.3.5.15. The synthesized design retains the guard, ADC-started gate and PLL speed check. Bank and timing observer signals are absent. The board bench checked 320,000 cycles after PLL speed qualification, interrupted qualification, later MCU resets, missing-clock mute and recovery. The FPGA no longer timestamps startup events.
- The 32-input / 16-output system simulation ran for 425 ms at 48 kHz. It checked 4,655 packets across the four startup multicast groups and playback at outputs 1, 8, 9 and 16. Other outputs remained silent. Gain and phantom messages and rejection of 96 kHz were checked. The bench shortens bridge listening to 28 ms. The production image uses 3,100 ms.
- The bitstream configuration and firmware memories matched the routed build. The routed and source circuits then ran a dedicated audio test program and agreed through playback at 33.531 ms.
- The two-network regression passed the strict sender tests, repeated routing changes and 80 randomized scenes. A separate 120-case test covered A loss and restoration at 44.1 and 48 kHz. Both ordinary transmitters and transmitters that restart on duplicate requests showed zero gap at the simulated millisecond resolution. A hypothetical transmitter requiring a fresh start on B had a maximum 224 ms gap. These are packet arrivals in a model. Verify your transmitters on the bench.

## Software

- Flasher 0.14.2 and 0.14.5 accepted the local package offline, reproduced the exact payload and rejected an incorrect device and revision A. The target FPGA ID is 0x41111043. The image check passed 59 pin assignments, four held pins and seven bank settings. A clean source rebuild reproduced the RISC-V binary, packed page data and all six firmware memory files byte for byte.
- The packed web interface passed 36 simulated refreshes and the 16 per-output delay checks. The removed panels and controls are absent. The retired keepalive write returns HTTP 404. The read-only dual flag is 1. The /e body dropped from 396 to 227 bytes. The status utility and Flasher Live parser read the new results. The six latency settings passed API and controller-protocol checks. All 24 companion tests passed.
- Further regression coverage included analog-only gain, phantom interlocks, unity outputs, the four startup groups, transmit limits, 4/8/16 unicast packet sizes, flow reuse and recovery, independent delays, rename, redundant network reporting, PTP reference selection, failover and uptime.

## Pending on hardware

Follow PLL8-TEST.md. Verify cold starts, input activity across all four banks, real clock and signal quality, A/B failover, Controller latency changes and companion recall. Keep a known working package available for rollback.
