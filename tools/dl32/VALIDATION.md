# DL32 B PLL8 ADC 0.3.5.14 validation

**Hardware pending.** This experimental FPGA image targets the Midas DL32 revision B with a Lattice LFE5U-25F, unit 1. No physical stagebox was flashed or configured. The first-release change tests a possible cause of the missing inputs. Only repeated cold starts on hardware can establish whether it helps.

The bitstream has SHA-256 `79da054ac3c0c6cafc31230573833d80bfca8ebc2ee4cc9edf54357e43180f78`. The build used source stamp `c30db5f+` and the standard placement seed of 1.

## Image checks

| Resource | 0.3.5.13 | 0.3.5.14 | Capacity |
|---|---:|---:|---:|
| FPGA image bytes | 460,137 | 460,036 | 582,690 |
| USB pages | 225 | 225 | 285 |
| RISC-V binary bytes | 46,824 | 46,913 | 49,152 |
| Combinational cells | 15,406 | 15,433 | 24,288 |
| Flip-flops | 11,515 | 11,567 | 24,288 |
| Block RAMs | 47 | 47 | 56 |
| Estimated stack bytes | 976 | 976 | 1,280 |

- The Flasher 0.14.2 local importer and Lattice backend accepted the package for a simulated DL32 B, IDCODE `0x41111043`. The two checksums matched the build and the payload was byte-identical. A wrong device and revision A were rejected. There is no controller image. The board check passed all 59 pin assignments and four held outputs.
- All four routed clock estimates met their constraints. Audio reached 108.35 MHz against 100 MHz, the 16 MHz domain reached 63.26 MHz, the incoming PLL domain reached 81.90 MHz against 49.15 MHz and the auxiliary 100 MHz domain reached 651.89 MHz. These are static estimates.
- Wiring, 13,712 LUT tables, register and memory initialization, and all six program memory files were checked against the final image. The logic comparison ran with a common test program in both the routed model and source model. The original 4.856 ms test ended in reset and produced no audio. Extending both streams through sample 1536 without changing the image or comparison criteria gave a match through 33.531 ms with 111 transmitted frames and 19,036 changes on output lines.

## Simulated

- The 16 MHz startup test verified a complete 320,000-cycle delay after a one-cycle dropout at the last qualifying edge. It covered a withdrawn request, a late request, subsequent speed loss and later MCU resets. The observer passed rolling windows, raw versus captured activity, coherent snapshot, reset, late events and timer rollover.
- With the built program, the board test checked PLL programming, ADC held with DAC released, RUN gating, clock-loss mute, automatic clock recovery and a later explicit MCU reset without a repeated delay. The separate PLL test covered 44.1 and 48 kHz, signed trim and rejection of invalid frequencies.
- A full 48 kHz simulation ran for 432 ms. The simulated MCU requested release at 0 ms. PLL qualification appeared at 5 ms and actual release at 25 ms. Each bank reported 6,144 of 6,144 frames with nonzero data. The simulation checked 4,736 packets across four multicast groups, playback on outputs 1, 8, 9 and 16, gain and phantom messaging, and rejection of 96 kHz. This network simulation used a 28 ms bridge listening interval. The image keeps 3,100 ms.
- Three fault runs held the sampled input for 1–8, 9–16 or both low. In every run only the affected banks had no sampled edges, zero of 6,144 nonzero frames and no first-data timestamps. The outgoing payloads agreed across 739 packets per group per run. This verifies fault detection. It does not model the cause of a real converter failure.

## Software

- The packed web UI passed 36 simulated refreshes and checks of the first MCU request, held state and elapsed delay. The new `/e` body is 389 bytes. The command-line reader decoded all three simulated faults, a 33 ms request delay, missing and saturated events, and the earlier 0.3.5.13 format.
- Regression checks covered analog-only gain, phantom interlocks, unity outputs, independent receive delays, 4/8/16 FPP, 48 transmit slots, bandwidth checks, multicast defaults, network reporting, clock bridging, priority, Preferred Leader, failover and uptime. All 24 companion unit tests passed. The existing `/s` label remains `PLL8 Up 12` for compatibility.

## Pending on hardware

Use the included bench plan. Keep the companion stopped, keep the test setup constant at 48 kHz and record the first five cold starts, stopping at the first failure. Compare the first MCU request and PLL qualification with the actual release and first sustained data on all four banks. An MCU converter command could arrive during the new hold interval. The internal event timestamps cannot measure the physical pins, verify analog levels or prove PLL lock. Keep the previous working image available. There is no automatic retry.

---

# Prior DL32 B PLL8 ADC 0.3.5.13 validation

**Hardware pending.** This experimental unit 1 image was built for Midas DL32 revision B, Lattice LFE5U-25F. No stagebox was flashed, reset or configured during the build. These results apply to the FPGA file with SHA-256 `fdba3fe31e65e00a32a274d972ff916633bc19eb60e595b35766ed14898cab04` and source stamp `c30db5f+`.

## Image checks

| Resource | 0.3.5.12 | 0.3.5.13 | Capacity |
|---|---:|---:|---:|
| FPGA image bytes | 444,636 | 460,137 | 582,690 |
| USB pages | 218 | 225 | 285 |
| RISC-V binary bytes | 46,380 | 46,824 | 49,152 |
| Combinational cells | 14,593 | 15,406 | 24,288 |
| Flip-flops | 10,611 | 11,515 | 24,288 |
| Block RAMs | 47 | 47 | 56 |
| Estimated stack bytes | 976 | 976 | 1,280 |

- The Flasher 0.14.2 local importer accepted the manifest for Midas DL32 B, reproduced the FPGA payload byte for byte and matched IDCODE `0x41111043`. No MCU payload is included. The board checker verified all 59 pins and the four constant outputs.
- Using the default placement seed, final routed estimates passed all four constraints. Audio reached 103.11 MHz against 100 MHz, the 16 MHz domain reached 66.23 MHz, the incoming clock reached 64.34 MHz against 49.15 MHz, and the auxiliary 100 MHz domain reached 605.33 MHz. The 100 MHz audio margin is narrower than in .12. These are static estimates.
- The bitstream comparison found the routed wiring, lookup tables, register initialization and six program memory files matched the build. With a common test program loaded into its two models, the audio comparison reported SAME through 4.856 ms and 25 frames.

## Simulation

- The normal 48 kHz board simulation checked 4,524 packets across four eight-channel transmit groups. Outputs 1, 8, 9 and 16 played. Gain and phantom commands reached the simulated controller and 96 kHz was refused. The ADC window reported 6,144 frames and 6,144 nonzero frames on each bank.
- Two separate runs held the modeled ADC input line for channels 1–8 or 9–16 low. In each run the selected bank showed no sampled edges, no first data and 0/6,144 frames with nonzero data. The other three each showed 6,144/6,144. We checked 789 packets per bank per run against the injected condition.
- The observer test also covered changing pin data with no captured samples, static nonzero data, repeated release, clock loss, snapshot consistency, saturation and timer wrap. The PLL and board checks covered 44.1/48 kHz clock generation, signed trim, startup, SPI ownership, clock-loss mute and recovery. Network tests used shortened waits.
- **Interpretation** — The healthy model released ADC reset before PLL frequency qualification. That event by itself cannot identify a failed bank. The real clock and Midas controller timing may differ. The tests establish detection of simulated faults and leave the physical cause open.

## Software

- Host tests covered analog-only steps, 48 V interlocks, unity outputs, receive delays, 4/8/16 FPP, multicast creation, 48 slots, bandwidth limits, network reporting, Preferred Leader, PTPv2 priority, clock bridging, failover and uptime rollover.
- The packed web code passed the control tests and 36 simulated refreshes with four detailed panels. The `/e` response length is 374 bytes. The command-line reader decoded both simulated faults. The companion's 24 offline unit tests passed. Existing `/s` fields and the API identity label are preserved.
- A physical bench test must confirm the startup order, signal paths, performance under traffic, real controller compatibility and recovery. No automatic fault recovery has been added.

---

# Prior DL32 B PLL8 Up 0.3.5.12 validation

**Original bench image, built with the source stamp `fc774bb+`.** The numbers and hash below describe that exact image. Rebuilds from this Git history have a different source stamp and need their own checks. Tested in software and simulation. No physical DL32 was connected, programmed or reset. The real converter clock, audio, routing, Pi service, USB operation and hardware recovery require a bench test. Use only Midas DL32 B with the Lattice LFE5U-25F, unit 1.

## Resource comparison

Both builds used the same device and standard routing parameters. Counts come from the finished image and the final route reports. The flash page figures come from the ATSB 0.14.2 backend.

| Resource | 0.3.5.11 | 0.3.5.12 | Capacity |
|---|---:|---:|---:|
| FPGA image bytes | 488,539 | 444,636 | 582,690 |
| USB pages | 239 | 218 | 285 |
| RISC-V binary bytes | 46,925 | 46,380 | 49,152 |
| Combinational cells | 17,325 | 14,593 | 24,288 |
| Flip-flops | 14,337 | 10,611 | 24,288 |
| Block RAMs | 47 | 47 | 56 |
| Stack estimate in bytes | 976 | 976 | 1,280 |

The new seconds counter and millisecond base take eight bytes of data RAM. The board keeps 6,272 bytes free above the reserved stack. All four estimated timing checks passed. The 100 MHz audio domain reached 110.46 MHz, the 16 MHz domain 65.55 MHz and the auxiliary 100 MHz domain 711.24 MHz. The incoming clock path reached 54.92 MHz against 49.15 MHz, down from 78.70 MHz on 0.3.5.11. Check PLL stability and packet errors during hardware testing.

## Uptime and companion

- Source and synthesized-design checks found no passive observer, wide register bank or monitor read path. Normal MCU and PLL control are retained. The firmware checks all 59 board pin assignments, held levels and seven bank voltages and excludes runtime flash control.
- The firmware host bench exercised the production timer and HTTP serializer with the existing clock, including 999 ms, 1,000 ms, the 32-bit millisecond wrap and 10,000,000 seconds. A rollover from 4,294,967,295 ms to zero retained 4,294,967 seconds, advancing to 4,294,968 after the next 704 ms. No PTP or web client is required to maintain time.
- The web page and Flasher Live parser checks passed. The packed UI displayed day boundaries, long uptime and the maximum representable value correctly. The retired GET /i request returned 404. The web panel uses GET /s.
- Companion 0.1.1 passed 24 offline tests on Python 3.9 and 3.15. In local loopback tests against host builds of the firmware handlers, the 0.3.5.12 run used 112 HTTP requests and 229 UDP exchanges with zero GET /i requests. The compatibility run against 0.3.5.11 used 141 HTTP requests and 229 UDP exchanges. Tests included enrollment, save, recall, history, gain, group changes, rates, clock settings, routing and a simulated reboot. These checks establish control behavior only.

## Regression checks

- The Verilator board model ran 386 ms at 48 kHz with accelerated bridge listening. It sent 4,380 packets across the four eight-channel boot groups and played outputs 1, 8, 9 and 16. It rejected 96 kHz and handled simulated gain and phantom control commands. The board test checks initial uptime. The long-duration rollover test uses the separate host bench.
- Host and HDL tests covered 640 gain steps across 32 channels, unity outputs, independent receive offsets, 4/8/16 frames per packet, the 48-slot TX ceiling, dual network reports, bridge handoff, Preferred Leader and v2 priority. The PLL tests covered 44.1 and 48 kHz, signed trim, wrong clock, loss and recovery.
- Flasher 0.14.2 accepted the local manifest and matching FPGA-only payload for DL32 B, IDCODE 0x41111043. A simulated SD8 and a revision A mismatch were rejected. No MCU payload is included.
- A clean checkout of ATSB fc774bb932593b94b53e808a46ec1ec838c14f73 plus the cumulative firmware changes produced an identical image. The finished-image comparison matched the routed design and all six program memory files. The separate audio comparison loaded the same test program into both models and reported SAME at 4.856 ms across 25 transmitted frames.

FPGA SHA-256 `9a97357efb643864f05db5aab5ae1c88c7bc4c995a941550c5e7b3d062a56cb3`.
