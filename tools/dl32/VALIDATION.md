# DL32 B PLL8 0.3.5.17 validation

**Hardware pending.** Experimental Lattice LFE5U-25F, DL32 revision B, unit 1. No physical device was contacted or programmed. The Midas controller is unchanged.

The image SHA-256 is `3e747984c322204550dd40911f64a09d88f7b1a9c00148ff1872a81bf0019a5d`. The patch is cumulative from 988c819 (0.3.5.14). The firmware carries stamp 988c819+ and uses the standard placement seed 1.

## Resource checks

| Resource | 0.3.5.16 | 0.3.5.17 | Capacity |
|---|---:|---:|---:|
| Bitstream bytes | 446,689 | 446,689 | 582,690 |
| USB pages | 219 | 219 | 285 |
| RISC-V binary bytes | 46,742 | 47,268 | 49,152 |
| Combinational cells | 14,783 | 14,783 | 24,288 |
| Flip-flops | 10,533 | 10,533 | 24,288 |
| Block RAMs | 47 | 47 | 56 |
| Estimated stack bytes | 960 | 960 | 1,280 |
| Packed web page bytes | 6,586 | 6,626 | — |

The firmware uses 526 additional binary bytes. There are 1,884 bytes available. Timing passed with 107.00 MHz for the 100 MHz audio domain, 69.35 MHz for the 16 MHz domain and 60.11 MHz for the 49.15 MHz PLL constraint.

## Software

- Flasher 0.14.2 and 0.14.5 accepted the local package offline, verified the exact payload and refused a wrong device and revision A. Target ID 0x41111043. The image check passed 59 pins, four held outputs and seven banks. The clean rebuild matched the program binary, packed page and six memory files byte for byte.
- The real packed page script passed 36 simulated polls including four flow panels. The tests checked all 16 active RX delay and FPP fields, idle outputs, 44.1 kHz rounding, 4/8/16 FPP TX displays and per-path PTP counters. The HTTP bench checked exact lengths, the removed controls, Flasher Live parsing and preamp interlocks. The status tool decoded simulated failures, output masks, raw results and advertised minima.
- All 36 companion tests passed on Python 3.9.6 and 3.15.3. A separate offline integration check sent the discovery question through the firmware C mDNS handler and passed the reply back to the companion via simulated sockets. No real multicast LAN, LXC installation or systemd boot was tested.

## Simulated

- The FPGA board checks passed converter clock loss and recovery, 44.1/48 kHz, trim and the 320,000-cycle ADC release guard. The locked system simulation ran for 431 ms at 48 kHz. All four groups sent 1,185 packets each. Outputs 1, 8, 9 and 16 played. The controller model received gain and phantom commands. A 96 kHz request was rejected. The bench reduces bridge listening to 28 ms. Production uses 3,100 ms.
- The bitstream configuration and program memories matched the routed build. A dedicated audio test program in both circuits matched to 33.531 ms, with all frames played.
- Host tests covered PTP acquisition, excessive delay, matched and duplicate responses, counter rollover, v2 standby, bridge election and failover. A refused flow retained output 16, sender code, assigned flow, network and time after recovery. A full RX table reported output 10 without a flow ID. The routing, analog gain, unity outputs, Controller device name and latency, unicast sizes, bandwidth and multicast tests passed.
- The two-port bench exercised 80 randomized scenes and 120 failover cases at the supported rates. Normal and restart-on-request transmitters showed zero gap at the model's millisecond resolution. A simulated sender that requires a fresh start on B had up to 224 ms of interruption. This is unchanged from .16. Real senders may differ.

## Hardware

Follow PLL8-TEST.md. Verify the name and routing in Controller, both paths, clock lock, converter signals, FPP and actual latencies. Keep the previous package available. Verify phantom separately using a suitable tester with no audio gear attached. The companion verifies commanded state only.
