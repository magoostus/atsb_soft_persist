# Rebuilding the DL32 revision B test image

This fork builds on [ATSB flasher-0.14.2](https://github.com/riegergogi2001/atsb/tree/flasher-0.14.2), commit `fc774bb932593b94b53e808a46ec1ec838c14f73`. It reuses the S32 AoIP helper already included in ATSB. Prior to the clock-enable change, that file matched [S32Flex+](https://github.com/TMG0U5BY/s32flex-plus/blob/b4503e618bbf12595b91cce55dfc35691713d2ee/aoip/rtl/s32_clock.v) byte for byte. The S32 instantiation keeps the default 50 MHz behavior.

## Tools used

- macOS arm64, RISC-V GCC 16.2.0, riscv64-elf binutils 2.47
- [OSS CAD Suite 2026-12-29](https://github.com/YosysHQ/oss-cad-suite-build/releases/tag/2026-12-29) for macOS arm64
- Yosys 0.72+148 ad144c706, nextpnr-ecp5 0.11.1-254 ga746d13b, Trellis 1.4-94 g8e1feb3
- Icarus Verilog 14 development, Verilator 5.055 development, Python 3.15.3, GNU Make

Put the tools in PATH. Use a fresh checkout and the standard placement seed. Do not copy binaries into the source repository or replace its release manifests.

```sh
git clone https://github.com/magoostus/atsb_soft_persist.git
cd atsb_soft_persist
export PACKAGE_SOURCE="$PWD/tools/dl32"
cd boxes/shared/lattice
make image BOX=dl32 KIND=aoip
shasum -a 256 build/dl32-b-aoip/midas-dl32-b-aoip.bit
```

### Generate a Flasher package

From `boxes/shared/lattice`, use Python 3.11 or newer. The helper imports the package into a temporary Flasher data directory and checks the target and payload. It never connects to USB. It writes a local manifest, bitstream, bench plan and licenses under `build/dl32/<digest-prefix>/` at the repository root. It leaves upstream packages unchanged.

```sh
(
    cd ../../..
    python3 -B tools/dl32/package.py
)
```

Use the JSON path printed by the helper and keep its matching bitstream beside it. Each build contains a source revision and date. Tools and the Git stamp can change the hash and timing. Repeat the checks below on the build you intend to test. Read the [hardware plan](../../boxes/midas-dl32/aoip/PLL8-TEST.md) before connecting a unit.

### Check the image and simulation

Continue from `boxes/shared/lattice`.

```sh
sh sim/test_dl32_pll8.sh
sh sim/test_dl32_pll8_board.sh
make test-check test-stereo_out BOX=dl32 KIND=aoip
export BOARD_FWDEFS="$(cut -d ' ' -f2- build/dl32-b-aoip/fw/built_with.txt)"
make test-box AS_BUILT=1 BOX_LOCKS="$BOARD_FWDEFS -DBR_LISTEN_MS=28" BOX_TESTS=test-locked TEST_B=build/test/auto-final-locked BOX=dl32 KIND=aoip SIMULATOR=verilator
make -C netlist compare-audio BUILD="$PWD/build/dl32-b-aoip" SOURCE="$(git rev-parse --show-toplevel)" JOBS=5
```

The DL32_PLL8 define is set only in the Lattice DL32 AoIP board makefile. A synchronous request and acknowledgment transfer complete NCO steps between the 16 MHz and 100 MHz domains. The oscillator continues through normal signed trim changes. The speed check counts PLL output divided by 256 for 16,000 crystal cycles. At 48 kHz it accepts 95–97 edges, and at 44.1 kHz it accepts 87–89. The web monitor retains the original divide-by-512 measurement over a second. The speed check offers coarse protection against large errors and cannot verify physical lock.

For DL32 PLL8 the routed audio comparison continues the two test streams through sample 1536 at 48 kHz. This exercises the output pins after the initial 20 ms guard. The original comparison stopped after 4.856 ms.

The simulation adds independent SPI checks, derives the modeled return from the changed reference, and uses the simulator stdout descriptor so transmitted frames reach the test harness on macOS. Board tests use simulated signals only. No command above programs hardware.

## Reference, routing and ADC checks for 0.3.5.15

The distributed patch applies to fork commit `988c819133ff56d71a55048b682e16e379ff72dc`. Before building, use a clean checkout of that commit and run `git apply /path/to/dl32-adc15.patch`. Leave changes uncommitted to retain the `988c819+` stamp. If the changes are already present, skip the patch.

The clock reference and its second simulation are adapted from [clock_chip.v](https://github.com/riegergogi2001/atsb/blob/flasher-0.14.5/boxes/shared/lattice/rtl/clock_chip.v) and [clock_chip_tb.v](https://github.com/riegergogi2001/atsb/blob/flasher-0.14.5/boxes/shared/lattice/sim/clock_chip_tb.v). Both the reference and the sample clock use the rate in Hz plus trim divided by 16,384. The reference toggles at 128 times that rate. The SPI and ADC sequence are specific to this fork.

Run the observer and startup guard tests and all three simulated faults from `boxes/shared/lattice` after building the image. Start with a clean build/test/adc-injection folder. The quiet lane option exists only in the simulation.

```sh
export PACKAGE_SOURCE="$(git rev-parse --show-toplevel)/tools/dl32"
export BOARD_FWDEFS="$(cut -d ' ' -f2- build/dl32-b-aoip/fw/built_with.txt)"
export BOX=dl32
mkdir -p build/test
iverilog -g2005 -s dl32_adc_tb -o build/test/adc13 rtl/dl32_adc.v sim/dl32_adc_tb.v
vvp -N build/test/adc13
iverilog -g2005 -s dl32_adc_start_tb -o build/test/adc14 rtl/dl32_adc.v sim/dl32_adc_start_tb.v
vvp -N build/test/adc14
make test-box AS_BUILT=1 BOX_LOCKS="$BOARD_FWDEFS -DBR_LISTEN_MS=28" BOX_TESTS=locked-bench TEST_B=build/test/adc-injection BOX=dl32 KIND=aoip SIMULATOR=verilator
(
    cd ../../behringer-sd16/aoip
    sd=../../shared/lattice/build/test/adc-injection/gateware/system/locked
    python3 -Bu sim/test_locked.py "$sd"
    for i in 0 1 pair
    do
        python3 -Bu "$PACKAGE_SOURCE/analog-tests/adc_board.py" "$sd" "$sd/bank$i" "$i"
    done
)
```

The 28 ms bridge listening interval accelerates the simulation while allowing a full 20 ms reset guard. The production image uses the original listening interval. Only the simulation can force a serial line low. The image observes registered samples, holds the first events, and snapshots the most recent complete 128 ms window at the first diagnostic read. No new writes or interrupts are required. Register offsets 0x100 through 0x15C map to the 24 words described in [ADC14.md](ADC14.md). Offset 0x160 gives the first MCU release request in the same snapshot.

## Uptime retained from 0.3.5.12

The SPI observer remains removed. The ADC observer is separate from the uptime logic. The standard SoC register R_MS already counts at 1 kHz. The 50 ms housekeeping callback advances two 32-bit values in firmware RAM. Whenever the unsigned elapsed time is at least 1,000 ms, the base advances by exactly 1,000 ms, retaining any fractional remainder. This works across the 32-bit wrap and assumes the regular housekeeping task runs at least once per second. The displayed value can lag a whole-second boundary by one housekeeping interval. It saturates at 2,147,483,647 seconds.

The status serializer writes an integer in ten columns with leading spaces. The host test in `analog-tests/analog_web.py` advances the production timer through unsigned rollover and checks the response length, including when the page has been idle. The UI test evaluates the actual packed expression. The existing 32-input test bench gains a host-only U command for these tests. Run the analog checks below with BOARD_FWDEFS from this build.

## Controller reporting retained from 0.3.5.9

The DL32 starts with internal mode 3 (web value 4), v2 Priority 1 of 248 and v1 preference 0. During either bridge mode, `PUT /priority1/248`, `/128`, `/64` or `/16` under the same prefix changes the v2 election tuple and local Announce priority. Read `priority1` on `GET /s`. A changed ranking can disqualify a previously selected parent. Its existing Announce timeout continues to guard against competing publication. The priority selector is web-controlled. No new Controller writes or persistence are implemented.

When v2 is active, the `0x0020` reply uses revision `0x0739` and 268 bytes. It keeps two legacy v1 positions and four detailed 16-byte entries from UDP offset 132. Order is v1 A, v1 B, v2 A, v2 B. Each has its own transport, state, link flags and interface mapping. The global block starts at 196, identities at 204 and the interface list at 252. The local priority, domain and class describe the DL32. The master and GM identities reflect the actual v2 reference when following. The original 204-byte `0x072a` v1 report remains available in manual v1-only mode. The format follows the [public netaudio decoder](https://github.com/chris-ritsen/network-audio-controller/blob/08f4314d73f938889de27fec42a89e7e712e8252/packages/netaudio-core/src/responses/clock.rs#L417-L612). Controller may gate display on other capabilities. AES67 and SMPTE audio capabilities remain unadvertised.

### Retained from 0.3.5.8

- The DL32 uses both entries for interface record `0x0011`, clock record `0x0020` and heartbeat port statistics. It uses the [ATSB S32 redundant layout](https://github.com/riegergogi2001/atsb/blob/flasher-0.14.2/boxes/behringer-sd16/aoip/fw/info.c) with clock network IDs 2/3 and interface indexes 0/1. The redundancy flags stay at 3. Switching capability is absent. A port reports speed 100 when usable, 0 otherwise. B must pass the existing separate-network checks. Discovery and audio routing keep the previous rules. Changes in port availability schedule new reports on both networks.
- Web `PUT /preferred/1` and `PUT /preferred/0` use the same RAM flag as control message `0x0021` mask 2 at offset 32, value at 36. The reply carries the flag at byte 38. Preference changes trigger a clock report. The existing election code uses the bit in its rank and outgoing v1 Sync byte 77. The unit advertises stratum 254 except in v2-only follower mode. Clock capabilities stay at `0x0214`, compatible with the [public Preferred Leader decoder](https://github.com/chris-ritsen/network-audio-controller/blob/08f4314d73f938889de27fec42a89e7e712e8252/packages/netaudio-core/src/commands/clock.rs#L84-L96). The wire version remains 0.3.5.
- The external-sync display experiment changes the primary capability word in `0x0060` at UDP offset 52 from `0x504B` to `0x50CB`. [Virgil's Controller observations](https://github.com/Audbol/Virgil-Virtual-Soundcard/blob/e28e57ea6eb86eea441b9570aefb858e86cbc4ad/dante/docs/protocol-facts.md#L2907-L2913) associate a much larger set of flags with N/A. They do not identify a single controlling bit. This build tries one bit and avoids copying unrelated AES67 and locking capabilities. The separate read-only field at offset 84 stays at `0x80`, the hardware clock state stays at 1 (none) and external-source writes have no effect. Only a Controller test can establish what the UI shows.

## Clock implementation

The clock change is a new embedded implementation. The original [DSV v0.1.0 header](https://github.com/Audbol/Virgil-Virtual-Soundcard/blob/v0.1.0/include/dsv/ptp.h) and [clock implementation](https://github.com/Audbol/Virgil-Virtual-Soundcard/blob/v0.1.0/src/common/ptp.cpp) were useful references. No Virgil libraries or desktop clock code are linked. ATSB supplies the hardware timestamps, sample-rate loop, oscillator steering and lock gating.

Under DL32_LL the clock code includes fw/ptp2_follow.h. An Announce establishes the domain 0 source and grandmaster. Each two-step Sync is saved with its local receive timestamp until a matching Follow_Up arrives. One-step timestamps are immediately usable. The follower accounts for signed correction fields and measures the other direction using hardware-timestamped Delay_Req and matching Delay_Resp packets. It passes complete observations to the existing follow.c code. A protocol, source, clock identity, link or rate change can interrupt playback. In standalone mode 2, loss of complete Sync messages for more than three seconds, Announce timeout or sustained loss of delay replies resets the clock. The firmware does not translate epochs or follow two independent timebases.

This is a limited profile for a controlled LAN with one intended grandmaster. It uses Announce quality, steps and identity for selection. It has no full multi-master qualification or management protocol. It handles 32-bit seconds, multicast IPv4, E2E and ordinary domain 0 traffic. Use regular Sync intervals up to one second. It does not implement P2P, raw Ethernet PTP, unicast negotiation or time-of-day services. Minimize path asymmetry. No PTPv2 certification or physical interoperability testing is implied.

### Bridge modes 3 and 4

`fw/bridge.h` is compiled into `fw/clock.c` for DL32_LL. A single selected parent feeds the servo. V1 uses the parsed order and paired Sync and Follow_Up. V2 uses a selected Announce, complete observations and a matched E2E probe before selection. The bridge prefers the configured protocol when both are qualified. An occupied domain suppresses local publication there if the competing clock wins the local ranking. The v2 transmitter advertises itself as an arbitrary-timescale GM, selectable priority1 and fixed priority2 248, class 248, unknown accuracy. It sends two-step multicast Sync every 250 ms and Announce every second. Delay_Resp carries the receive stamp, request sequence, correction and requesting port ID. The hardware marks event departures before Follow_Up. There is no timescale conversion. A v1 network and v2 network running different epochs require re-acquisition.

The bridge listens for 3.1 s on a fresh port. While a potential leader is still visible, cold acquisition waits for a usable source. With a previously established lock, losing a parent retains the clock offset and the rate integrator, then advances seconds against the sample count. A new parent within 150 microseconds of local time including path delay can continue tracking. The normal PI controller slews the error. Larger changes invoke gated acquisition. Asymmetric paths, clock steps or high packet loss can still cause mutes. No certified BMCA, clock quality traceability, multiple-bridge loop protection or network management interoperability is claimed. Use one bridge.

The external hardware clock status and read-only mask follow the public [netaudio status decoder](https://github.com/chris-ritsen/network-audio-controller/blob/08f4314d73f938889de27fec42a89e7e712e8252/packages/netaudio-core/src/responses/clock.rs#L407-L412) and [model mask](https://github.com/chris-ritsen/network-audio-controller/blob/08f4314d73f938889de27fec42a89e7e712e8252/packages/netaudio-core/src/responses/mod.rs#L92-L115). Confirm in Controller after rediscovery.

## Unicast scheduling and receive latency

Only the Lattice DL32 AoIP configuration adds DL32_LL. The packet reader accepts requests of 4 through 7 frames as 4, 8 through 15 as 8, and 16 or more as 16. Smaller requests fail. The existing eight flow descriptors now share a budget of 48 slots and 80 Mb/s, including multicast. For a packet of N frames across C slots the firmware estimates (75 + 3 × N × C) × 8 × sample rate / N bits per second. Counts exclude other control traffic. The transmit size register uses bit 7 for four frames and retains bit 4 for sixteen. The scheduler timestamps four-frame blocks and checks for shorter waiting flows between packets.

The unicast channel discovery text uses fpp=4,4 and latency_ns=250000. Multicast bundle records retain 16 FPP and 1000000 ns. The controller reports a unicast packet range of 4 to 16, an RX minimum of 250000 ns and a separate multicast minimum. The transmitter list reports unicast delays of 0.25, 0.5 and 1 ms for 4, 8 and 16 FPP. See the [upstream protocol notes](https://github.com/riegergogi2001/atsb/blob/flasher-0.14.2/boxes/behringer-sd16/aoip/docs/protocol-notes.md) for competing interpretations of the discovery fields. These values require testing with real peers.

### Per-flow receive timing

The firmware chooses the larger of the requested RX minimum and the flow requirement in whole samples. The flow requirement accounts for packet length, multicast and the advertised minimum. It retains the existing 224-sample ceiling for sender requirements. An explicit 5 ms selection can use up to 240 samples. Unicast routes only reuse a flow with compatible packet size and timing. A multicast group shares one offset across its channels.

Before enabling the flow, rx_flow.c programs AUD_LATENCY with bit 11 set, the receive index in bits 10 through 8 and the offset in bits 7 through 0. Both packet receivers have the same eight offsets. The receiver captures the matching value with each packet and adds it to the 10-bit write date before checking the window and generating ring tags. The read cursor stays on the common clock. The original ring capacity, DAC clock and source timestamps stay unchanged. There is no extra FIFO. Late-packet and reserve checks use the flow’s own deadline. The untagged scalar mode is retained for existing standalone benches.

Changing `PUT /latency/<microseconds>` to 250, 500, 1000, 2000, 4000 or 5000 restarts subscriptions. The web UI computes each running output’s offset from `/s.rx_samples` and the current rate. The active receive flow record in ARC 0x3200 reports the rounded playback offset in nanoseconds. The legacy `behind` maximum remains informational. The requested minimum appears in `/s` as `latency_us` and in `/d` as milliseconds, including fractional values.

## Unity gain and startup tests

The fork includes PLL8, analog preamp control, fixed unity outputs and the four startup flows. The DL32_ANALOG_GAIN define is enabled for the revision B AoIP build. It gates the preamp handling, web controls, status and both input and output level writes. The page packer receives the corresponding --analog-gain flag. With DL32_MC_BOOT, the first usable network triggers txflow_boot() in restart.c. It calls the existing txflow_group() function four times, with the same channel encoding as the control protocol. The firmware withdraws any groups it just created if it cannot complete the set. Automatic creation runs once per processor startup. It needs no saved state or controller firmware changes.

For the extra tests, run these commands after the image build from boxes/shared/lattice. They use a host C compiler with address and undefined behavior sanitizers, Python 3, Icarus Verilog and Node.js. The UI check runs the packed control handlers against a small DOM model. The multicast test uses the project's controller and packet helpers with a 48 kHz scenario specific to the DL32. The full upstream multicast and gain tests include unsupported 96 kHz and digital trim cases respectively.

```sh
export BOX=dl32
export BOARD_FWDEFS="$(cut -d ' ' -f2- build/dl32-b-aoip/fw/built_with.txt)"
cd ../../behringer-sd16/aoip
export B=build/pt-web
mkdir -p "$B"
export LOG_FOLDER="$PWD/$B"
sh "$PACKAGE_SOURCE/analog-tests/run.sh"
sh "$PACKAGE_SOURCE/analog-tests/repatch.sh"
node "$PACKAGE_SOURCE/analog-tests/ui.cjs.txt"
sh "$PACKAGE_SOURCE/analog-tests/ptp.sh"
sh "$PACKAGE_SOURCE/analog-tests/bridge.sh"
```

The host clock test uses production timing constants and a synthetic grandmaster. The board simulation below speeds up protocol timers and drives real Ethernet frames into the model. Run from the same folder after the host tests with BOX, BOARD_FWDEFS and PACKAGE_SOURCE still set.

```sh
(
    cd ../../shared/lattice
    make test-box AS_BUILT=1 BOX_LOCKS="$BOARD_FWDEFS -DBR_LISTEN_MS=28 -DP2_DELAY_MS=7 -DASK_MS=7 -DSPEED_MS=43 -DWINDOW_MS=18" BOX_TESTS=locked-bench TEST_B=build/test/ptp2-wire BOX=dl32 KIND=aoip SIMULATOR=verilator
)
SD=../../shared/lattice/build/test/ptp2-wire/gateware/system/locked
mkdir -p "$B/p2wire"
cp "$SD"/*.hex "$SD"/tb.vvp "$SD"/build.h "$SD"/fw.elf "$SD"/fw.bin "$B/p2wire/"
python3 -Bu "$PACKAGE_SOURCE/analog-tests/ptp_board.py" "$B/p2wire"
```

To boot the board in automatic mode and test each upstream protocol separately (1 for v1 and 2 for v2), run the following from boxes/behringer-sd16/aoip with the variables above. Only the simulator gets the shorter timers.

```sh
(
    cd ../../shared/lattice
    make test-box AS_BUILT=1 BOX_LOCKS="$BOARD_FWDEFS -DP2_DELAY_MS=12 -DASK_MS=7 -DSPEED_MS=43 -DWINDOW_MS=18 -DBR_GONE_MS=65 -DBR_ANN_TIMEOUT=145 -DBR_LISTEN_MS=28 -DBR_SYNC_MS=12 -DBR_ANN_MS=48" BOX_TESTS=locked-bench TEST_B=build/test/auto-final SIMULATOR=verilator BOX=dl32 KIND=aoip
)
SD=../../shared/lattice/build/test/auto-final/gateware/system/locked
dest="$B/leader-test"
mkdir -p "$dest"
cp "$SD"/*.hex "$SD"/tb.vvp "$SD"/build.h "$SD"/fw.elf "$SD"/fw.bin "$dest/"
python3 -Bu "$PACKAGE_SOURCE/analog-tests/leader_board.py" "$dest"
python3 -Bu "$PACKAGE_SOURCE/analog-tests/leader_trace.py" "$dest"
for mode in 1 2
do
    dest="$B/bridge-$mode"
    mkdir -p "$dest"
    cp "$SD"/*.hex "$SD"/tb.vvp "$SD"/build.h "$SD"/fw.elf "$SD"/fw.bin "$dest/"
    python3 -Bu "$PACKAGE_SOURCE/analog-tests/bridge_board.py" "$dest" "$mode"
    python3 -Bu "$PACKAGE_SOURCE/analog-tests/wire_audio.py" "$dest"
    python3 -Bu "$PACKAGE_SOURCE/analog-tests/clock_trace.py" "$dest" "$mode"
done
```

The optional v1 election regression suite uses four rates internally. The image and the DL32-specific tests use the two hardware rates. To run the election suite without changing the firmware build, use the same shell and run

```sh
make B=build/br-clocks BOARD_FWDEFS="$(echo "$BOARD_FWDEFS" | sed 's/BOX_RATES=2/BOX_RATES=4/')" test-clock test-clock-two
```

The separate `test-ptp1` parsing test needs `tests/captures/dante_ptpv1.pcap`. Its upstream URL and expected SHA-256 digest are in `tests/captures/fetch.sh`. Captures are excluded from this package.

The remaining optional tests are carried over from the independent-latency release. See VALIDATION.md for the exact checks run on this version.

Positive and negative trim in the PLL test means network clock correction. It is independent of microphone gain.

After test-box-locked, this additional simulation repeats the check with a +42.5 dB request. It uses the generated Verilator model with shortened waits and verifies the controller received code 18. Run from boxes/behringer-sd16/aoip after the host tests. Use a separate folder to keep both simulation reports.

```sh
SIM_DIR=../../shared/lattice/build/test/auto-final-locked/gateware/system/locked
mkdir -p "$B/fractional"
cp "$SIM_DIR"/*.hex "$SIM_DIR"/tb.vvp "$SIM_DIR"/build.h "$SIM_DIR"/fw.elf "$SIM_DIR"/fw.bin "$B/fractional/"
python3 -B "$PACKAGE_SOURCE/analog-tests/fractional.py" "$B/fractional"
```


The status test starts a clean simulation, checks ICMP echo, asks for the transmit table through the controller protocol and the web server, deletes one group and repeats the checks. From the same folder, with SIM_DIR still set, run

```sh
mkdir -p "$B/status"
cp "$SIM_DIR"/*.hex "$SIM_DIR"/tb.vvp "$SIM_DIR"/build.h "$SIM_DIR"/fw.elf "$SIM_DIR"/fw.bin "$B/status/"
python3 -B "$PACKAGE_SOURCE/analog-tests/status.py" "$B/status"
```

## Timing and traffic tests

Use the same shell and working folder. The latency test models an endpoint advertising 4 FPP and a 250 µs minimum, with small network delays. It sends an actual receive subscription through the simulated controller. The analysis compares the timestamped test samples to the model DAC data using the simulated network clock. The tests run offline.

```sh
mkdir -p "$B/latency"
cp "$SIM_DIR"/*.hex "$SIM_DIR"/tb.vvp "$SIM_DIR"/build.h "$SIM_DIR"/fw.elf "$SIM_DIR"/fw.bin "$B/latency/"
python3 -B "$PACKAGE_SOURCE/analog-tests/latency.py" "$B/latency"
python3 -B "$PACKAGE_SOURCE/analog-tests/delay_check.py" "$B/latency"
```

The mixed test adds a second sender requiring 2 ms and then removes it. It checks HTTP, controller flow records and continuity at the simulated DAC outputs.

```sh
mkdir -p "$B/mixed"
cp "$SIM_DIR"/*.hex "$SIM_DIR"/tb.vvp "$SIM_DIR"/build.h "$SIM_DIR"/fw.elf "$SIM_DIR"/fw.bin "$B/mixed/"
python3 -B "$PACKAGE_SOURCE/analog-tests/mixed.py" "$B/mixed"
```

The following tests drive the audio RTL registers directly. They exercise packetization and the receiver separately from discovery and subscription logic. The build command generates the project's Icarus Verilog command with the DL32-specific flags. The path for BENCH should contain no spaces.

```sh
export BENCH="$PWD/$B/packets"
mkdir -p "$BENCH/gateware"
make -n B="$BENCH" "$BENCH/gateware/tb_audio.vvp" | sed 's/^iverilog /iverilog -DDL32_LL -DDL32_ANALOG_GAIN /;s/tb_audio.vvp/tb_fpp4.vvp/' > "$BENCH/build.sh"
sh "$BENCH/build.sh"
for name in normal max4 max8 max16 combo uc4 ucshort
do
    python3 -B "$PACKAGE_SOURCE/analog-tests/tx.py" 48000 "$name"
done
python3 -B "$PACKAGE_SOURCE/analog-tests/tx.py" 44100 combo
python3 -B "$PACKAGE_SOURCE/analog-tests/banks.py"
for arguments in "12 4 0" "12 4 123" "24 4 123" "24 8 0"
do
    python3 -B "$PACKAGE_SOURCE/analog-tests/rx107.py" $arguments
done
```

Use a POSIX shell for the final loop. The 12-sample test with a 123 µs stall intentionally checks a late packet. Results are in [VALIDATION.md](VALIDATION.md). The C and web tests also exercise mixed unicast and multicast, automatic receive flow renegotiation and transmit limits. The host test records all tagged delay writes in a temporary model. The banks test sends eight concurrent flows across ports A and B. It compares all 16 output sequences to the reference player, once for each stereo pair’s offset.
