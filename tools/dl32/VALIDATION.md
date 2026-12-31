# DL32 revision B · PLL8 ADC 0.3.5.15 validation

**Hardware pending.** This is an experimental FPGA-only build for the Midas DL32 Rev B Lattice LFE5U-25F, unit 1. No physical DL32, USB connection, network transmitter or Dante Controller was used in these tests. The Midas MCU is unchanged.

The bitstream SHA-256 is `676f19a6bed1966d36b24bb6699b1558bb2cb46c4e312efc89be589a39d53aeb`. Source stamp `988c819+`, standard placement seed 1. Base AoIP version 0.3.5 with the reference arithmetic and clock test adapted from upstream 0.3.6.

## Image checks

| Resource | 0.3.5.14 | 0.3.5.15 | Capacity |
|---|---:|---:|---:|
| FPGA bytes | 460,036 | 454,964 | 582,690 |
| USB pages | 225 | 223 | 285 |
| RISC-V binary bytes | 46,913 | 47,555 | 49,152 |
| Combinational cells | 15,433 | 15,198 | 24,288 |
| Flip-flops | 11,567 | 11,469 | 24,288 |
| Block RAMs | 47 | 47 | 56 |
| Estimated stack bytes | 976 | 960 | 1,280 |

ATSB Flasher 0.14.2 and 0.14.5 independently accepted the local JSON and reproduced the exact payload for a simulated DL32 B with IDCODE 0x41111043. Both rejected an incorrect model and Rev A. The package contains no controller image. The image check passed 59 pin assignments, four held outputs and all seven bank settings. The clock constraints passed, including 103.46 MHz for the 100 MHz system clock, 66.51 MHz for the 16 MHz domain and 58.71 MHz for the 49.15 MHz PLL constraint.

## Simulated

- The clock bench checked 44.1 and 48 kHz with zero trim and signed trim changes against sample_clock. SPI programming, missing clock, incorrect speed, doubled return, rejection of 96 kHz and clock recovery passed. The board test verified a 320,000-cycle first ADC release guard, mute on clock loss and recovery without another ADC reset.
- The bitstream and the route agreed on configuration, memories and the RISC-V program. The routed and source circuits then used the same dedicated audio test program. They agreed through playback at 33.531 ms in a comparison of 134,003 processor addresses, 4,177,199 pad changes and 889 registers.
- A 427 ms full-system DL32 bench run at 48 kHz checked all four banks active (6,144/6,144 frames each), all 4,676 outgoing audio packets across four multicast groups, playback on outputs 1, 8, 9 and 16, silence on unpatched outputs, gain and phantom messages, and rejection of 96 kHz. Simulated startup used shortened timeouts including 28 ms for bridge listening. The shipped image retains 3,100 ms. An initial host run defaulted to SD16 channel counts. These results are from the corrected DL32 run.
- Fault injection held the sampled ADC data for 1–8, 9–16 or both at zero. Only the affected banks lacked edges and nonzero frames. Each test checked 740 payloads per group. These runs model the symptoms and do not establish a physical cause.
- The adapted two-network receiver suite passed for both keepalive settings, including the previously failing sequence of 16-output route changes and 80 randomized scenes per setting. A separate test filled all eight receive slots, reused a matching channel, counted a ninth incompatible allocation, preserved the eight existing delays and verified recovery after freeing a slot.

### Keepalive compatibility

In 240 additional simulated cases, the setting was changed on an active subscription before disconnecting A for 15 seconds. The maximum intervals without packet arrivals, in the model's millisecond resolution, were the same at both rates. These are simulated gaps, not end-to-end audio latency measurements.

| Sender model | Default | Keepalive A+B |
|---|---:|---:|
| Ordinary redundant source | 0 ms | 0 ms |
| Restarts on a second request | 480 ms | 0 ms |
| Requires a new start request via B | 0 ms | 224 ms |

## Software

- Clock tests covered bridging and handover, A and B request/reply counters, duplicate and mismatched responses, priority, leader preference, holdover and loss of sync. The controller protocol tests exercised unit rename capability 0x0031, a rename write and two-interface status.
- HTTP and packed web tests covered 36 refresh cycles, ADC timing, separate receive latency readback, the new counters and keepalive control, malformed writes and uptime. The ADC and transmit response is 396 bytes before headers. Flasher 0.14.5 Live parsed the generated state and identified the DL32 before and after a simulated rename.
- Regression checks covered analog relay steps, phantom interlocks, unity outputs, 48 TX slots, 4/8/16 frames per unicast packet, independent receive delays, multicast startup and bandwidth checks. All 24 Companion tests passed. An independent checkout with the source patch reproduced the processor binary, packed web page data and six memory files byte for byte. The status reader supports the ADC formats from 0.3.5.13 to 0.3.5.15.

## Pending on hardware

Follow PLL8-TEST.md. Compare multiple cold boots and both rates, long-running converter stability, the analog path, routing changes with real senders, Controller rename and network failover with both keepalive policies. Verify companion rediscovery and recall after a rename. Keep the last working package available.
