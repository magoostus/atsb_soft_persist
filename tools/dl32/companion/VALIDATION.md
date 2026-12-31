# DL32 Companion 0.2.0 verification

**Experimental.** Software tests ran on macOS with a simulated DL32. No hardware was contacted. Installation on Raspberry Pi OS, systemd startup and operation with a physical stagebox are pending.

## Included offline checks

Run `python3 -B -m unittest discover -s tests -v` in the companion directory. All 36 tests passed on Python 3.9.6 and 3.15.3. They cover startup timing, host restarts, reconnection, rejecting live edits at startup, phantom suppression, delayed saving, history rotation, presets, partial recall, device identity, storage failures, invalid settings, occupied unicast slots, the single-process lock SIGTERM handling, a single HTTP query per new-firmware snapshot, invalid uptime data and compatibility with the old image. The installer passed a shell syntax check. The test suite needs no network or administrator permissions.

New tests exercise explicit per-input permission, off-only autosave, preview, manual and boot recall, name restore, lock and reboot checks, interrupted 48 V commands, older presets, revoked channels, route state, candidate filtering, duplicate and secondary rejection, and address migration. A separate offline check passed the companion query through the 0.3.5.17 C mDNS responder and fed its reply into the companion over simulated sockets. The packaged systemd unit and installer have not run in a real LXC container here.

## Historical firmware interoperability bench for 0.1.1

An additional development bench used the local 0.3.5.11 and 0.3.5.12 firmware sources, built from ATSB revision fc774bb with the existing DL32 B PLL8 SPI 11 changes. It ran the C web and control handlers on the host with address and undefined-behavior sanitizers. The test connected the companion through temporary loopback sockets. These test sockets, firmware sources and binaries are separate from the installation.

- The web bench handled the HTTP requests and supplied the HTTP response bytes. For 0.3.5.12 the host test advanced the real firmware uptime code, with a fresh simulated web unit at reboot. For 0.3.5.11 the test supplied elapsed seconds in the SPI report.
- The control bench exercised the firmware's CMC identity, ARC, receive routing, multicast, naming and sample-rate handlers. Network timing and IGMP were simulated. The two benches shared a simulated sample rate.
- Full reads and restores covered all 32 gain positions, 32 input labels, 16 output labels, 16 subscriptions with long source names, device rename, a replacement multicast group, 44.1 and 48 kHz, minimum RX latency, Preferred Leader, bridge mode and PTPv2 priority. Readback matched the requested profile and then the startup profile.
- Enrollment, snapshot, preview, apply, history recall, address checking, stable autosave and startup recall completed across 112 HTTP calls and 229 UDP exchanges on 0.3.5.12 with zero /i requests. The same integration run against 0.3.5.11 used 141 HTTP calls and 229 UDP exchanges.

This verifies protocol behavior in the software model. It cannot establish live audio continuity, analog gain accuracy, subscriptions actually passing audio, Pi resource usage, startup time on a real network or recovery under actual packet loss. Use the bench steps in README.md first.
