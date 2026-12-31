# DL32 B · PLL8 ADC 0.3.5.14

> Historical build notes. The startup report and the --adc command were retired in 0.3.5.16. The first-release guard remains.

This experimental **FPGA-only** build is for the **Midas DL32 revision B, Lattice LFE5U-25F, unit 1**. It changes the first ADC reset release and adds timing details to 0.3.5.13. The original Midas controller firmware, DAC reset, PLL8 programming, gains, unity outputs, multicast defaults, per-output receive delays, clock bridging, uptime and companion protocol are unchanged. Hardware validation is pending.

## What changed at startup

The FPGA holds all four ADC banks in reset until the MCU requests release and the PLL speed check has stayed in range for 320,000 consecutive 16 MHz clock cycles (20 ms). Losing qualification before release resets the count. If the MCU asks later, the FPGA can release immediately once both conditions hold. RUN waits for this first release as well as the original MCU and clock checks.

The delay applies once per FPGA configuration. There is no timeout bypass or automatic retry. The controller can still assert and release reset normally afterward. A subsequent sample-rate change or speed loss alone does not restart the sequence. The existing loss-of-clock mute remains.

This tests whether early release contributes to a cold-start failure. The MCU's converter setup timing is unknown. If setup commands arrive while the ADCs are held in reset, more banks could fail to start. Keep the last working image available.

## First bench run

1. Keep the companion stopped for the first tests. Leave the saved profile intact. Use an isolated network with one bridge. Keep the previous working image and the Midas 3.1 recovery package available. Recovery on this revision is unverified.
2. Read PLL8-TEST.md before connecting the unit. Switch off amplifiers and phantom power. Disconnect XLRs and headphones. The four 8-channel groups transmit automatically.
3. Extract the whole ZIP. In ATSB Flasher 0.14.2 use **File → Add firmware** and select the JSON beside its matching bitstream. Confirm **Midas DL32 B**, USB `26a0:000d`, local version **0.3.5.14**. Run **Check** and stop on a mismatch. Allow the update to finish uninterrupted. After success disconnect USB and cold-boot at 48 kHz.
4. Wait at least ten seconds. Hard-refresh the page and check for **PLL8 ADC 0.3.5.14**. Look in the side panel above Outputs for **ADC banks / 128 ms** and **Startup / ms**. The older `PLL8 Up 12` label in the JSON is intentional for Companion 0.1.1 compatibility. The wire version remains 0.3.5.
5. Note PLL, Cells and ADC errors. Stop if the converter rate is unstable or incorrect. You can test the noise floor with every input disconnected. A meter at −94 dBFS can hide low-level converter noise.
6. For a short report close the browser tab and run the included Python tool from this folder, substituting the DL32 primary IPv4 address for DL32_IP.

```sh
python3 dl32_status.py --adc DL32_IP
```

This reads three snapshots of `/e` and prints no device names, addresses or audio. It needs only Python 3. It leaves reserve measurement and settings alone. The original full status command also works and reads `/d`, which starts a new reserve interval.

Aim for five cold starts at 48 kHz with identical cabling and clock setup, waiting at least ten seconds each time. Save one report per boot. Stop if a bank stalls, release is missing, the rate is wrong or resets repeat. Save the failed report before changing anything. On a healthy boot, compare the counts for all four banks. A successful boot alone cannot establish a fix. The first-event times persist until FPGA reconfiguration or power loss, so copy the results before restarting. Keep the companion stopped until you have your baseline.

## Interpreting a bank

Each row covers eight physical input slots on one serial line, independent of the multicast assignments. A snapshot reports activity during the previous complete 128 ms window. At 48 kHz there are normally about 6,144 frames per window. The numerator counts frames with **at least one nonzero 24-bit word** among the eight slots before gain, metering and network routing. This does not verify every channel or the correctness of the samples.

| Status | Meaning |
|---|---|
| Active | The sampled pin changed and the FPGA captured at least one nonzero frame. Compare the count with the total. |
| No edges | The sampled pin stayed constant and the captured bank was all zero. Investigate converter setup, the data path and input sampling. |
| Capture zero | The sampled pin changed while all eight captured words stayed zero. Investigate slot alignment, padding and capture timing. |
| Static data | Captured words included nonzero data but the sampled pin showed no transitions. A stuck high line is one possibility. |
| No frames | No frame strobes reached the monitor in a complete window. Check clocks and reset first. |
| Reset / Waiting | ADC reset is asserted or a complete observation window is pending. |

The raw check watches rising-edge input register samples, upstream of slot selection. It cannot see electrical activity between sampling edges or distinguish a disconnected input from a driven constant. The existing ADC error counter checks padding. A quiet bank may have zero padding errors.

## Startup timing

All times are whole milliseconds from the FPGA timer, independent of PTP and the companion. The report shows the first MCU request to release ADC reset, first PLL qualification, first ADC release driven by the FPGA, first RUN indication, first frame after release, release count and losses of PLL speed qualification. These are internal FPGA observations. The board pin and the converter response are not measured electrically.

**Request delay** is the time from the first MCU request to the first actual release. It includes any time the FPGA waits for PLL speed, including restarts of the qualification interval. For a request at 1 ms and uninterrupted qualification starting at 14 ms, expect actual release near **34 ms** and request delay near **33 ms**. Check for one release and a stable rate. The first frame tracks the frame strobe after release. Nonzero ADC data can arrive much later.

**Before speed** means the first reset release occurred while the PLL speed check was false. This would be unexpected in this build. Save the report and stop the test. The speed check measures frequency over two consecutive 1 ms intervals and cannot prove physical PLL lock.

For each bank, the three first times are the first observed pin transition after release, first captured nonzero frame, and the eighth consecutive nonzero frame. A single startup transient can set the first two. Compare those with the sustained reading and current activity. A dash or `never` means unseen, 0 is a real first-millisecond reading, and 65534+ means at least 65.534 seconds. The live window restarts after reset. First events last for that FPGA boot. Activity is sampled periodically by the page and short interruptions between reads can be missed.

## Read-only data format

`GET /e` keeps the original flow fields and adds `adc13`, a single snapshot of 24 unsigned 16-bit words. Indexing starts at zero. Within each group of four, the order is 1–8, 9–16, 17–24 and 25–32.

| Index | Field |
|---|---|
| 0 | Bits 0–3 sampled edges, 4–7 captured nonzero, 8 complete window, 9 PLL speed in range, 10 ADC released, 11 RUN, 12 first release before speed, 13 current MCU release request |
| 1–4 | First PLL qualification, reset release, RUN and captured frame in ms |
| 5–7 | Frames in window, release count, loss-of-speed count |
| 8–11 | First sampled edge times |
| 12–15 | First nonzero frame times |
| 16–19 | Frames containing nonzero data in the last window |
| 20–23 | First eighth consecutive nonzero frame times |

The additional top-level field `req_ms` is the first MCU release request time in the same snapshot. The previous `adc13` array stays at 24 words. Unseen time is 65535. Times and release/loss counters saturate at 65534. No additional HTTP polling endpoint is required.
