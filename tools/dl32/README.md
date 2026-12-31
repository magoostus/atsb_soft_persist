# DL32 PLL8 0.3.5.17

Experimental FPGA image for **Midas DL32 revision B with a Lattice LFE5U-25F only**. Based on ATSB Flasher 0.14.2 and AoIP 0.3.5. Tested in software and simulation. Physical validation is pending. This image changes the FPGA only. The original Midas controller stays in place. Use an isolated bench network, away from a live system.

**Check levels before reconnecting outputs.** Output gain is unchanged from 0.3.5.11. If upgrading from an earlier image with a +18 dBu pad, removing the pad raises that output by 6.02 dB at the same digital level. All 32 inputs automatically transmit on each active audio network, even without subscribers.

## New in 0.3.5.17

- **Outputs / RX latency** reports the programmed playout delay and negotiated frames per packet (FPP) for each playing output. Idle outputs have no values. At 48 kHz, 48 samples of delay with 16 frames per packet reads **1.000 ms / 16 FPP**. The packet itself spans 0.333 ms. No extra buffering is involved.
- **Sent to** shows each packet size and the minimum delay in its ARC flow record. Unicast 4, 8 and 16 FPP report 0.250, 0.500 and 1.000 ms respectively. Multicast stays at 16 FPP and 1.000 ms. A receiver may add delay. The general unicast discovery minimum remains 0.250 ms.
- Read the per-port rejected PTP delay samples on the clock panel. Run `python3 dl32_status.py` for acquisition counts and the latest receive failure, including the affected outputs, local flow ID, path, sender result if available and uptime. Neither feature changes the clock or packet handling.
- [Companion 0.2.0](companion/README.md) retains unit renames, finds changed primary addresses, distinguishes saved subscriptions from playback and supports optional per-input phantom recall. A+B stays redundant. There is no switched mode.

## Retained from 0.3.5.16

- The first ADC reset release still requires the controller request and 20 continuous milliseconds of qualified PLL speed. The FPGA no longer collects bank activity windows, startup events or timestamps. The ordinary ADC link error count remains. Use the input meters or check the transmitted audio to verify the banks.
- Redundant unicast reception always uses the A+B keepalive behavior when both paths are available. The receiver avoids a second start request while B is delivering. The web switch and its write endpoint are gone. The four multicast transmit groups and the two isolated network interfaces are unchanged.
- Set the receive minimum in Dante Controller. Each active output still shows its programmed delay in the web interface. Companion 0.2.0 retains the latency API for recall.
- The exact 64 × Fs clock reference, ×8 PLL setup, compatible channel reuse, unit rename, network status and PTP counters from 0.3.5.15 remain enabled. The status label remains PLL8 Up 12 for companion compatibility.

### Reading the last failure

The last failure survives a successful retry until overwritten or rebooted. For a refusal the port is the reply interface. For a timeout it is the requested set of paths. Format or slot selection can fail before flow allocation. A tentative path can have no assigned outputs.

In `/s`, `rx_fpp` lists 16 negotiated counts. The `reject` and `acquire` counters are ordered v1 A, v1 B, v2 A, v2 B. In `/e`, `min_us` lists eight TX minima. The `failed_s` timestamp uses whole seconds since boot. The five `failure` values are reason (0 for none), output mask with output 1 in bit 0, local flow 1–8 or 0, port mask and raw sender result.

### Reading the counters

All twenty counters start at zero on boot, wrap at 65,536 and continue across Clear and link changes. A leader may make no upstream delay requests. A single pending reply is normal. Compare successive readings while following a clock. Check source selection and network reachability if requests keep growing without replies.

| Web control or field | Meaning |
|---|---|
| Clock, v1 A through v2 B | Local Delay_Req messages and matching Delay_Resp messages per version and port. Includes v2 standby probes. Rejected counts matched servo replies beyond the timing window. Replies during frequency acquisition count separately in the CLI. Standby probes do not feed the servo. |
| RX no slot / refused | Unsuccessful receive slot allocations and sender refusals of start or change requests. One subscription can retry multiple times. |
| B restart / rebuild | New start requests on a running two-network flow via B, and whole flows rebuilt when changes cannot be applied. These are attempts, not counts of audible dropouts. |

For scripts, GET /s provides a read-only dual value of 1, ptpc (eight integers in request/reply pairs for v1 A, v1 B, v2 A, v2 B), rxmon (the four RX counters above), latency_us and rx_samples. GET /e contains the original flow fields plus v = 16. The ADC startup report and the --adc status command have been retired.

## Retained from 0.3.5.12

The web page shows **Box → Uptime** in days and hours, minutes and seconds. The `GET /s` response now includes `uptime_s`, an integer in whole seconds since the FPGA application started. This field adds 22 bytes to the state response. It continues while the network is disconnected and while the PTP reference changes. It uses the board timer, with no dependence on wall time or a PTP leader.

The passive SPI observer, its register bank, the diagnostics panel and the `/i` route have been removed. Old SPI loggers no longer work. The normal controller and PLL interfaces remain connected. No runtime flash access has been added. All existing PLL8 audio, routing and clock features remain in place.

### If you use the Raspberry Pi companion

Install [DL32 Companion 0.2.0](companion/README.md) first. It reads the new field with the normal status request and also supports 0.3.5.11. Version 0.1.0 expects the retired endpoint. Existing profiles carry over for the same unit. You do not need a Pi to run the firmware.

1. With the original box still running, use `sudo dl32ctl status stage`. Replace `stage` with its enrolled name. If you want to adopt its current settings, run `sudo dl32ctl save stage`. Preserve an optional named preset with `sudo dl32ctl snapshot stage before17`.
2. Run `sudo dl32ctl pause stage`. Follow [Install and verify](#install-and-verify). Reload the web page after the update and check **PLL8 0.3.5.17** and the increasing uptime.
3. Before resuming automation, preview the old settings with `sudo dl32ctl restore stage`. If needed, with downstream equipment muted, run `sudo dl32ctl restore stage --apply`. Check the result, then use `sudo dl32ctl arm stage` and wait for the monitoring message in the journal.
4. For a separate power-cycle test, keep the Pi running. Automatic recall only runs during the first 90 seconds of a detected startup with unchanged factory defaults and no phantom power active. Confirm the result with `sudo dl32ctl status stage`. Recall can alter clock leadership, gain and routing. Verify signal and lock before live use.

Only inputs explicitly enabled for recall in Companion 0.2.0 can receive phantom commands. Leave this disabled for initial testing. Power cycling the DL32 still resets its internal settings. The Pi stores and reapplies the profile externally. It has no role in audio processing.

## Automatic bridge at power-up

**Use one bridge only.** Power-up starts **Bridge - v2 first**, domain 0, **PTPv2 Priority 1 = 248** and **Preferred Leader off**. The DL32 can send both PTP versions automatically as soon as its clock is ready. It may temporarily lead both while other clocks boot. Keep the device on an isolated test LAN until you confirm the intended reference. If another cross-protocol bridge is already operating, isolate the DL32 first. Selecting PTPv1 manually lasts only for this power cycle. Keep your last working package for rollback.

### What to expect

| External clocks visible on port A | DL32 reference | DL32 activity after acquisition |
|---|---|---|
| Only an eligible Dante v1 leader | PTPv1 | Follows v1 and acts as v2 grandmaster. No manual mode change is needed. |
| Only a better, qualified v2 grandmaster | PTPv2 | Follows v2 and leads v1. |
| Both protocols have independent winning leaders | PTPv2 | Follows v2 and yields on the occupied v1 network. Check **Other clock** and verify both systems agree on time. |
| Neither at startup | Internal | Leads both after the listening interval. |
| Both disappear after lock | Internal holdover | Continues at the last learned rate and leads each protocol once its timeout expires. |

When a better v2 source arrives, the DL32 checks Announce, complete Sync and delay responses before using it. If the v2 source disappears and a usable v1 leader remains, the DL32 follows v1 and resumes v2 publication after the competing Announce expires. If v2 Announce continues with unusable timing, the DL32 can follow v1 while deliberately withholding v2 publication. At a cold start with only an unusable source, it may stay muted. A large clock jump or incompatible epoch can also interrupt audio during reacquisition.

**V2-first selects a reference.** The independent PTPv1 **Preferred Leader** switch influences the v1 election. If you want the DL32 to distribute the v2 grandmaster's time to an existing Dante network, check whether that network already has a leader. On an isolated bench you can clear competing preferences and enable **Preferred Leader** on the DL32. Confirm that the Dante receivers actually follow it. Enabling this option can also cause the box to stop using a lower-ranked v1 fallback.

### PTPv2 priority

Use **PTPv2 Priority 1** on the DL32 web page. Changes affect both the election and Announce packets. Lower numbers take precedence. The selection applies to both Ethernet ports and is independent of Preferred Leader. The field is available in either bridge mode. Changes can cause a clock handoff. Priority 2 and clock class remain 248.

| Priority 1 | Preset | Intended test |
|---|---|---|
| 248 | Backup | Default. Let a normal external grandmaster win. |
| 128 | Normal | Compete on subsequent quality fields with other priority-128 clocks. |
| 64 | Preferred | Outrank a priority-128 source. |
| 16 | High | Explicit high priority on an isolated bench. |

Avoid raising the DL32's priority above a better reference unless that is the purpose of the test. A higher priority does not improve its oscillator.

### Controller status

This build retains separate v2 multicast records for A and B when v2 is enabled, including domain, identities and local priorities. The manual PTPv1 mode retains the previous two-port report. The model and external-clock settings that gave **N/A** for external sync in 0.3.5.8 are unchanged. Real Controller rendering of the new fields is unverified. The image does not claim AES67 audio support.

After [installation](#install-and-verify), check **Clock Status** for the primary and secondary v1 and v2 columns. Compare with **Reference** and **Lead v1 / v2** on the web page. The latter shows the ports publishing each protocol. For example, `- / A` means v2 on A and no local v1 publication. A dash can also indicate listening or passive operation. Confirm leadership from a receiving endpoint. If Controller shows N/A, the optional command `python3 dl32_link_check.py` prompts for the DL32's primary address and decodes its own multicast reports for ten seconds. It reads the web status pages without changing settings. Reading `/d` resets the reserve measurement interval.

## Clock modes

The **Clock** selector is on the DL32 web page. Manual mode changes reset lock and can interrupt audio. All clock settings are volatile.

| Web selection | PUT path | Operation |
|---|---|---|
| PTPv1 | `/ptp/1` | Manual v1-only mode. Follows v1 or leads v1 when needed. |
| PTPv2 follower (0) | `/ptp/2` | Original external-only mode. Mutes on loss of v2 lock. |
| Bridge - v1 first | `/ptp/3` | Prefer a usable v1 source. Follow v2 when v1 is missing. |
| Bridge - v2 first | `/ptp/4` | **Power-up default.** Prefer qualified v2 and fall back to eligible v1. |

**Only use one bridge on an isolated test network.** Existing independent leaders may continue to run at different times. The bridge will not force them into agreement. A clock preference chooses the DL32's reference. It cannot force the other devices to follow. A second bridge can introduce a timing loop. Keep A and B on separate networks or start with A only. A v2 source on one port inhibits local v2 leadership on both. This is a cross-protocol experiment, with no full multiport boundary-clock implementation or certified best-master election.

**Preferred Leader** influences the PTPv1 election. The setting does not change PTPv2 grandmaster priority. The web control is disabled in dedicated v2 follower mode. Changing clock modes can retain a previously selected preference, so clear it before switching modes. A single preferred device gives the clearest [Controller election test](https://dev.audinate.com/GA/dante-controller/userguide/webhelp/content/clock_status_view.htm). This firmware's bridge is experimental. See [Audinate's boundary clock explanation](https://support.getdante.com/hc/en-gb/articles/5508252613279-Can-I-choose-which-device-on-the-network-will-become-a-boundary-clock-between-PTPv2-and-PTPv1-Domain).

## First bridge test

1. Follow **Install and verify** below. Use port A, 48 kHz and 1 ms RX. Keep speakers disconnected. Start with the DL32, a monitoring computer and one upstream clock. Disable other bridges and additional leaders. Use a separate audio source so the audio continues when you remove the clock.
2. Leave **Bridge - v2 first** selected. Start with a Dante v1 leader only, then repeat with a v2 grandmaster only. Use domain 0, multicast UDP/IPv4, end-to-end delay measurement, 250 ms Sync and 1 s Announce. Allow 224.0.1.129 and UDP ports 319 and 320. v2 must answer Delay_Req. Initial lock can take a minute.
3. Check **Reference**, **Leader**, **Grandmaster**, **Drift** and **Lead v1 / v2**. For v1 input expect `- / A`. For v2 input expect `A / -`. Check the downstream endpoint actually follows the DL32. Verify the time of a downstream packet against the incoming clock. If **Other clock** says occupied, check the two timebases before routing.
4. After stable lock, stop the upstream clock while leaving the network and audio sender active. Watch for **Holdover** and `A / A`. Allow roughly 2.9 s after the last complete Sync and the v2 Announce timeout, normally 3 s with a 1 s interval. With surviving Announce messages the DL32 can hold time locally while yielding that domain. A source with no valid delay replies cannot establish a fresh v2 lock.
5. Restore the same clock without resetting its time. Check the reference, role, holdover, gaps, late packets and level meters. Repeat in the other direction. To test fallback between two clocks, first establish that they share the same time. A large time jump, converter fault, incompatible source or manual mode change may mute audio. A lost stream cannot be recovered by clock takeover. Holdover accuracy depends on the local oscillator and degrades with time.
6. Stop on timing instability, unexpected leadership, rising errors or audio glitches. Select **PTPv1** manually to stop bridging. A reboot starts the bridge again. Keep your last working package separately for rollback.

The DL32 still uses the existing AoIP audio transport. There is no AES67 RTP, SAP or SDP implementation here. The clock uses arbitrary time, with no UTC or traceability claim. Do not use it as a facility time source.

## Reading clock status

`GET /s` includes `priority1` (local v2 priority), `preferred` (v1 preference), `ptp` (mode 1–4), `refsrc` (0 local/searching, 1 v1, 2 v2), `gm` (eight-byte external v2 identity when seen) and `clock` (0 searching, 1 follower locked, 2 follower acquiring, 3 local leader). In bridge modes `hold` indicates oscillator holdover, `uplink` is 0 for none, 1 for A or 2 for B, and `v1tx` and `v2tx` are port masks with A=1 and B=2. `split` warns about an occupied domain outside the selected reference. It cannot prove the clocks disagree. `GET /d` includes the reference MAC in `leader` and rate correction in `drift` (divide by 1000 for ppm). The web page and the included read-only status script show these details.

## Independent receive latency

Each incoming flow has its own playback offset. For example, with **RX minimum** set to 0.25 ms, an eligible 4 FPP unicast route can stay at 0.250 ms while another output receives multicast at 1.000 ms and a third uses a sender requiring 2.000 ms.

- Read **Outputs / RX latency** in the web interface or select an output to see its delay in the footer. The number gives the active flow’s actual programmed delay from its audio timestamp, rounded to the nearest 0.001 ms. Inactive outputs show their status without a delay value. Refresh the page after upgrading.
- Outputs from the same flow share its delay. The box chooses the offset automatically. The receive latency setting in Dante Controller sets the lower bound for all subscriptions. Changing that setting renegotiates routes and may briefly interrupt playback. Adding a slower flow leaves the fast flow’s delay alone.
- For stereo pairs and other phase-sensitive signals, use a common flow or confirm equal effective delays. A 0.250 ms route and a 2.000 ms route differ by 84 samples at 48 kHz.
- The display excludes fixed converter and pipeline delays. The 0.3.5.5 test at 0.250 ms delivered data to the simulated DAC interface about 0.302 ms after the source timestamp. Actual XLR latency needs a physical measurement.

## Outputs and preamps

All 16 outputs use unity digital gain. The +18 and +24 dBu controls are gone. Each output shows **+21 dBu @ 0 dBFS** as a fixed nominal reference based on the [Midas DL32 specification, page 24](https://cdn-media.empowertribe.com/225d65092c484ec38ec47bca8bbd21bd/QSG_MI_0606-ACR_DL32_WW.pdf#page=13). Actual XLR levels depend on the hardware. No analog circuit adjustment is involved. Protective mutes, fades and gap handling remain active.

The PLL8 clock configuration and the 20 hardware gain steps from −2.5 through +45 dB remain as in the previous build. The digital input gain stays at unity. Input gain starts at 0 dB and phantom power is commanded off. Check the physical inputs before connecting equipment. This revision makes no change to address the previously reported spectrum peaks.

## Startup and settings

As soon as either network has an address, the firmware creates four transmit flows. Normal clock conditions still apply to audio transmission. A computer does not have to recreate the flows.

| DL32 inputs | Transmit flow ID | Channels |
|---|---:|---:|
| 1–8 | 8 | 8 |
| 9–16 | 7 | 8 |
| 17–24 | 6 | 8 |
| 25–32 | 5 | 8 |

Each flow carries 24-bit audio and 16 samples per channel per packet. At 48 kHz, allow **44.064 Mb/s per active link** for this audio, including packet overhead. Use IGMP snooping with a querier on managed multicast networks. See [Audinate's setup guide](https://support.getdante.com/hc/en-gb/articles/6630279806239-Dante-Setup-Guide).

## Unicast tests at 48 kHz

**Start at 1 ms.** [Audinate specifies 1 ms as the minimum on 100 Mb/s links](https://dev.audinate.com/GA/dante-controller/userguide/webhelp/content/latency.htm). Lower values are experimental even on a direct cable. Controller may omit them or show “Tx Scheduler Failure”. A connected device can refuse the route or require more delay. Use the DL32 web page to request the shorter offsets. This control cannot change a remote device’s limits.

| Dante Controller RX minimum | Offset at 48 kHz | Preferred unicast FPP on a compatible source |
|---|---:|---:|
| 0.25 ms | 12 samples | 4 |
| 0.5 ms | 24 samples | 8 |
| 1 ms (boot) | 48 samples | 16 |
| 2 / 4 / 5 ms | 96 / 192 / 240 samples | 16 |

### Check independent playback

1. After following the installation steps below, use a low-level test signal with speakers disconnected. Verify the 1 ms default first. If the source supports low-latency unicast, use Dante Controller to try 0.5 ms and then 0.25 ms. Leave the setting fixed during the following comparison.
2. Subscribe output 1 to a fast unicast source. Note its latency and the gap and late counters. Subscribe output 2 to a different sender that advertises a 2 ms minimum. Alternatively, use a multicast source with a 1 ms minimum. Setting the DL32 receive minimum to 2 ms in Dante Controller would raise the minimum for both.
3. Check both values under **Outputs / RX latency**. Remove the second route. Output 1 should keep its original latency throughout. Verify that output 2 returns to idle and check for new gaps or late packets. If counters increase or audio breaks up, return to a longer delay.
4. For an acoustic or analog timing check, compare against a synchronous reference using a known-good measurement device. The web page cannot measure a cable, analog filters or an external capture interface.

Multicast reception keeps a floor of 1 ms. A unicast source sending 16 frames per packet requires at least 0.5 ms. Packet length, sender requirements and sample rounding can increase the displayed delay. At 44.1 kHz the 0.25 ms choice rounds up to 12 samples or 0.272 ms. The existing 256-sample rings still limit slow or unusually early senders. A source requirement alone is capped at 224 samples. Selecting 5 ms explicitly gives 240 samples at 48 kHz.

The four multicast **transmit** groups have no effect on the receive minimum. In the 0.3.5.5 simulation a 123 µs hold-up produced one late packet at 0.25 ms and none at 0.5 ms. See [test results](VALIDATION.md).

**Transmitting from the DL32.** The receiving endpoint requests packet size. The DL32 supports 4, 8 and 16 frames per packet for unicast. FPP counts samples per channel. At 48 kHz these intervals are 83.3, 166.7 and 333.3 µs. Packet interval alone does not establish latency. Multicast remains 16 FPP with a [1 ms reference](https://dev.audinate.com/GA/dante-controller/userguide/webhelp/content/latency_tab.htm).

[Dante receivers normally use existing multicast groups](https://dev.audinate.com/GA/dante-controller/userguide/webhelp/content/multicast_transmit_flow_configuration.htm). To test unicast from inputs 25–28, first remove subscriptions to inputs 25–32 on the isolated test network, temporarily delete transmit group 5, then subscribe to 25–28 from one receiver. Set the latency on that receiver. Check the DL32 flow list for a unicast destination and its FPP. A cold boot restores group 5.

### Transmit capacity

There are 32 physical inputs, 16 outputs, eight transmit flows of up to eight slots each, and **48 total transmit slots**. Repeating a physical input for another listener consumes another unicast slot. Four startup groups use 32 slots. In this test build the firmware declines new flows that would exceed 48 slots, eight flows, or an estimated 80 Mb/s of audio. This conservative limit leaves room for control traffic. It does not guarantee every packet will arrive on time.

| With all four startup groups | Total slots | Audio Mb/s per active link | Result |
|---|---:|---:|---|
| No additional traffic | 32 | 44.064 | Allowed |
| Three 4-channel unicast flows, 4 FPP | 44 | 79.488 | Allowed |
| Four 4-channel unicast flows, 4 FPP | 48 | 91.296 | Refused |
| Four 4-channel unicast flows, 8 FPP | 48 | 76.896 | Allowed |
| Four 4-channel unicast flows, 16 FPP | 48 | 69.696 | Allowed |

These examples assume explicit unicast requests for channels also in multicast. Slots for incoming audio are separate. Patch subscriptions to use the XLR outputs.

## What survives a restart

Changes to the groups last for the current session, including a cable reconnect. The [Restart command in Dante Controller](https://github.com/riegergogi2001/atsb/blob/flasher-0.14.2/boxes/behringer-sd16/aoip/docs/interfaces.md#L655-L666) restarts the network only. A power cycle recreates the table. The [DL32 keeps the Midas controller](https://github.com/riegergogi2001/atsb/blob/flasher-0.14.2/boxes/midas-dl32/README.md#L15-L21). This FPGA build has no supported way to use the [S32 controller's settings storage](https://github.com/riegergogi2001/atsb/blob/flasher-0.14.2/boxes/behringer-s32/s32flex-plus/aoip/README.md#L70-L86). There are no runtime writes to flash. Custom subscriptions, names, gain, receive delay, rate and addressing revert to startup defaults on power loss. Startup uses 48 kHz and automatic addressing.

For other routing, try a [Dante Controller preset](https://dev.audinate.com/GA/dante-controller/userguide/webhelp/content/saving_presets-2.htm) saved on the computer. Omit transmit flows if you want to leave the startup layout in place. Apply it manually after startup and verify the routes. Preset compatibility with this image is untested.

## Install and verify

1. Read the [bench plan](../../boxes/midas-dl32/aoip/PLL8-TEST.md). Keep the previous working PLL8 package, the [Midas DL32 3.1 updater](https://www.midasconsoles.com/en/products/0606-ACR) and a Windows computer available. Read the [recovery guidance](https://github.com/riegergogi2001/atsb/blob/flasher-0.14.2/flasher/docs/original-firmware.md). Recovery is unverified on this revision.
2. Switch off amplifiers, powered speakers and phantom power. Disconnect XLRs and headphones. Use an isolated network with only one DL32 unit 1. A network client can enable 48 V.
3. [Build a local Flasher package](BUILD.md). In ATSB Flasher 0.14.5 or 0.14.2 choose **File → Add firmware…** and select the JSON file printed by the packaging helper. Keep the accompanying `.bit` beside it.
4. With the DL32 off, connect USB and power up. Confirm **Midas DL32 B**, USB `26a0:000d` and **DL32 PLL8 0.3.5.17 (local)**. Run **Check**. Stop on any mismatch. Let the write finish uninterrupted. After success, unplug USB and power-cycle.
5. Start at 48 kHz. Verify that the only bridge on the isolated LAN is this unit. Wait for a stable clock and reload the DL32 web page. Check for **PLL8 0.3.5.17**, PLL near 48000 Hz, stable Cells, no increasing ADC errors, and +21 dBu @ 0 dBFS on all 16 outputs. The network version still reads 0.3.5.
6. In Dante Controller check the four multicast groups on the transmitter before adding any routes. Verify the channel assignments above. Power-cycle the DL32 with the controller application closed, then reopen it to check the groups return. A port reconnect alone does not reload this layout.
7. Once phantom power is verified off at the sockets, check each bank with a low-level source. For output testing keep speakers disconnected. Patch one low-level network signal at a time, starting around −40 dBFS, and measure with a protected meter. Stop on unexpected noise, level, channel order or clock behavior.

## Status and files

The optional command `python3 dl32_status.py` reads the status pages with no control changes. It reports requested and effective RX timing, flow sizes, occupied slots and estimated audio load. Reserve and worst show samples of headroom, with 255 meaning no reading. Reading the details starts a fresh interval for reserve. The page does not expose the actual channel list. Check that in Dante Controller. In `GET /s`, `latency_us` is the requested minimum and `rx_samples` lists 16 programmed offsets in output order. Zero means no running subscription. Convert a nonzero value with `1000 × rx_samples[i] / rate` to get milliseconds. The old `behind` field summarizes the largest active offset or the selected minimum when idle. The `ref` array at `GET /s` contains sixteen values of 21. Legacy output pad writes return HTTP 404. The exact preamp setting in dB is `(step - 1) * 2.5` for each entry in `step`. The legacy `gain` field rounds down for Flasher Live. The [preamp mapping](https://github.com/riegergogi2001/atsb/blob/flasher-0.14.2/boxes/midas-dl32/docs/preamps-of-the-old-revision.md#L129-L144) describes commanded settings. The hardware has no gain readback here.

Original bench image only (444,636 bytes). Local rebuilds use their own SHA-256. The original was `9a97357efb643864f05db5aab5ae1c88c7bc4c995a941550c5e7b3d062a56cb3`

See [test results](VALIDATION.md), [build instructions](BUILD.md) and [license terms](../../LICENSE). The included noncommercial terms apply.
