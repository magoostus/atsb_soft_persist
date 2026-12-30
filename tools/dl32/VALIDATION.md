# DL32 B PLL8 Up 0.3.5.12 validation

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
