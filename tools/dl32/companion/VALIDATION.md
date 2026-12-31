# DL32 Companion 0.3.0 verification

**Experimental.** Software tests ran on macOS with a simulated DL32. No hardware was contacted. Installation on Raspberry Pi OS, systemd startup and operation with a physical stagebox are pending.

## Included offline checks

Run `python3 -B -m unittest discover -s tests -v` from the companion directory. All 43 tests passed on Python 3.9.6 and 3.15.3. The installer passed a shell syntax check. Tests use synthetic settings and simulated communications.

- Enrollment, automatic saves, startup recall, snapshots, preview, manual recall, history, and turning off the last powered input all include 48 V.
- Migration covers absent and partial legacy values, matching and mismatched configurations, a fresh boot and an older preset. Incomplete new profiles and invalid live data are rejected.
- The suite checks all 32 inputs, writes only differences in off-before-on order, and exercises identity, locks, reboot checks, interrupted writes, recovery holds, route reporting and IP rediscovery.

A separate offline integration test used the 0.3.5.17 C web handler. The companion commanded all 32 inputs on, switched even channels off and then switched odd channels off. The handler received exactly 64 power commands and reported the expected states. Addressing, identity, routing, clock and time were simulated. This verifies the command path only. The installer and systemd unit have not run in a live Linux container here.

## Historical firmware interoperability bench for 0.1.1

An additional development bench used the local 0.3.5.11 and 0.3.5.12 firmware sources, built from ATSB revision fc774bb with the existing DL32 B PLL8 SPI 11 changes. It ran the C web and control handlers on the host with address and undefined-behavior sanitizers. The test connected the companion through temporary loopback sockets. These test sockets, firmware sources and binaries are separate from the installation.

- The web bench handled the HTTP requests and supplied the HTTP response bytes. For 0.3.5.12 the host test advanced the real firmware uptime code, with a fresh simulated web unit at reboot. For 0.3.5.11 the test supplied elapsed seconds in the SPI report.
- The control bench exercised the firmware's CMC identity, ARC, receive routing, multicast, naming and sample-rate handlers. Network timing and IGMP were simulated. The two benches shared a simulated sample rate.
- Full reads and restores covered all 32 gain positions, 32 input labels, 16 output labels, 16 subscriptions with long source names, device rename, a replacement multicast group, 44.1 and 48 kHz, minimum RX latency, Preferred Leader, bridge mode and PTPv2 priority. Readback matched the requested profile and then the startup profile.
- Enrollment, snapshot, preview, apply, history recall, address checking, stable autosave and startup recall completed across 112 HTTP calls and 229 UDP exchanges on 0.3.5.12 with zero /i requests. The same integration run against 0.3.5.11 used 141 HTTP calls and 229 UDP exchanges.

This verifies protocol behavior in the software model. It cannot establish live audio continuity, analog gain accuracy, subscriptions actually passing audio, Pi resource usage, startup time on a real network or recovery under actual packet loss. Use the bench steps in README.md first.
