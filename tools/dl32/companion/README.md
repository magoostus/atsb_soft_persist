# DL32 Companion 0.2.0

A terminal-only configuration service for the Midas DL32 B running the Lattice **PLL8 Up 12** test images (0.3.5.12 through 0.3.5.17) or the earlier **PLL8 SPI 11** (0.3.5.11). It runs on a headless Raspberry Pi and uses the stagebox's existing controls. There is no web interface, permanent listening server, database, TFTP service, cloud account or firmware update. It never accesses SPI directly or writes to stagebox flash.

**Bench release.** Test with amplifiers muted or disconnected. Recall can change preamp levels, routing, transmitter groups, sample rate and clock leadership while the device is already passing traffic. The stagebox can start transmitting its four default groups before the Pi can apply anything.

## Install on Raspberry Pi OS Lite

Use a systemd-based Debian host with Python 3.9 or newer. The application uses only the standard library. Connect the Pi to the primary audio network. Give the DL32 a predictable primary IPv4 address, preferably with a DHCP reservation. For a link-local network, configure the Pi to reach the box's 169.254.x.y address.

From the root of this fork on the Pi, run the following commands. If you copy just the companion directory, start in that directory and skip the first line.

```sh
cd tools/dl32/companion
python3 -B -m unittest discover -s tests
sudo sh install.sh
systemctl is-active dl32.service
```

The installer creates the unprivileged account `dl32cfg`, copies the CLI and systemd unit, enables automatic start at boot and starts the service now. An empty service waits for enrollment. Reinstalling retains existing profiles and restarts the service. The installer does not install Python packages.

## Upgrading from companion 0.1.x

Back up /var/lib/dl32 first and pause automation. In the extracted companion directory run `sudo sh install.sh`. The installer restarts the service and preserves your profiles. Older companion releases cannot read profiles containing 48 V entries. Keep the original backup for rollback. It can monitor 0.3.5.11 while you prepare the firmware update. Run `sudo dl32ctl list` to check existing boxes. Keep the same enrollment and MAC. Do not run `add` a second time. Before flashing, confirm a recent profile and pause the box. Verify the firmware and the new uptime display on the bench, then preview the saved profile. Use `restore stage --apply` with the downstream equipment muted if needed, and `arm stage` when ready for automated recall. Replace `stage` with your enrolled nickname.

## Enroll once

Configure the DL32 as you want it to come back after a power cycle. Allow the box to finish starting and close its web page for the first test. Substitute its primary IPv4 address for the example below. The local nickname `stage` can be anything simple.

```sh
sudo dl32ctl add stage 192.0.2.50
sudo dl32ctl status stage
sudo dl32ctl snapshot stage baseline
sudo dl32ctl arm stage
sudo journalctl -u dl32.service -f
```

`add` takes two matching reads and saves the current configuration. It leaves the box **paused**. Check the displayed MAC, device name and profile before using `arm`. The optional named baseline stays separate from the rolling backup. Wait for **monitoring** in the log before changing settings. Ctrl-C exits the log viewer. The service continues in the background.

Each additional box needs a different local name, address and firmware unit ID. This FPGA image derives its MAC from the compiled unit ID. Two copies of the same unit image cannot be distinguished reliably. Enroll only one address per unit. The armed service can follow a changed primary address. Manual enrollment is still required once.

## Device identity and route status

`sudo dl32ctl list` shows the enrollment nickname, saved Dante name, primary address, MAC, mode, saved time and last verified recall (UTC). The nickname stays the same after a rename. `sudo dl32ctl status stage` reads the current name and shows which configured routes report playing, the source, port mask, playout delay and FPP when available. Playing tracks the receiver state. It cannot tell whether samples are silent. A stored route can match while the source is absent.

On loss of contact the armed service briefly browses the CMC service over mDNS on the interface used to reach the old address. It tries at most once per 15 seconds. A candidate must be unique and match the enrolled identity, primary address, compatible firmware and repeated profile reads. It reads /d on that candidate, restarting the reserve interval. No device settings are changed by discovery. Normal startup guards still apply after the move. This requires multicast on the primary interface in the container. If routing to the previous subnet has disappeared, mDNS is blocked or another responder has the same identity, check the network and use `sudo dl32ctl move stage NEW_PRIMARY_IP` if needed.

## First bench test

1. Disconnect the source from input 1 and mute downstream equipment. Keep phantom power off. Start with a known gain.
2. Change input 1 by one hardware step using the DL32 page. Wait 15–20 seconds for **saved stable settings** in the journal. Run `sudo dl32ctl status stage` to confirm the live and saved settings match.
3. Briefly disconnect and reconnect the network cable. The service should leave gain alone. Power-cycle the DL32 separately, with the Pi running. Leave the box untouched for this test.
4. Look for **startup restore verified** and confirm the gain in the DL32 page. Check routing, clock lock and audio independently. Readback verifies commanded settings only.
5. To recall the original baseline, use the preview and apply commands below. Pause automation for any work where unintended recall would be disruptive.

## Everyday commands

| Action | Command |
|---|---|
| Show enrolled devices and automatic modes | `sudo dl32ctl list` |
| See live differences and uptime | `sudo dl32ctl status stage` |
| Print saved settings as JSON | `sudo dl32ctl show stage` |
| Pause automatic reads and writes for one box | `sudo dl32ctl pause stage` |
| Adopt current settings as the startup profile | `sudo dl32ctl save stage` |
| Save a separate named preset | `sudo dl32ctl snapshot stage rehearsal` |
| List named presets and previous profiles | `sudo dl32ctl history stage` |
| Preview the current startup profile | `sudo dl32ctl restore stage` |
| Apply and verify the startup profile | `sudo dl32ctl restore stage --apply` |
| Preview a named preset | `sudo dl32ctl restore stage --preset baseline` |
| Apply a preset and make it the startup profile | `sudo dl32ctl restore stage --preset baseline --apply` |
| Recall the previous saved version | `sudo dl32ctl restore stage --previous 1 --apply` |
| Change the stored IP after checking the MAC | `sudo dl32ctl move stage 192.0.2.51` |
| Enable automatic backup and startup recall | `sudo dl32ctl arm stage` |
| Inspect recent messages | `sudo journalctl -u dl32.service -n 40 --no-pager` |
| Stop automatic work on all devices | `sudo systemctl stop dl32.service` |
| Resume the service | `sudo systemctl start dl32.service` |

Preview shows changes from live to requested. Manual recall requires `--apply`. A successful preset or history recall becomes the startup profile. Named presets are never automatically overwritten. History numbers move on each change. Ten previous startup profiles are kept per device.

## What gets saved

| Included | Scope |
|---|---|
| Analog gain | 32 hardware step numbers, 0–19. Gain in dB equals (step − 1) × 2.5. |
| Clock controls | PTP mode, Preferred Leader and PTPv2 Priority 1 in bridge modes. Mode numbers 1–4 mean v1, v2 follower, bridge v1 first and bridge v2 first. |
| Rate and RX latency | 44.1 or 48 kHz and the requested RX minimum. The receiver recalculates each active output delay. |
| Names | The unit, 32 inputs and 16 outputs. Use printable ASCII. |
| Receive routing | Up to 16 output subscriptions, saved as source channel and device name. Sender availability and actual playback are separate. |
| Multicast transmission | Flow numbers and their ordered channel lists. Firmware assigns group addresses on creation, so IPs can change. Matching groups are left alone. |
| Phantom power | Only explicitly approved inputs. No permissions by default. |

The companion does not save IP configuration, transient unicast TX sessions, clock lock state or meters. The DL32 still owns the audio and clock paths. If the Pi is unavailable, the box continues with its current settings or starts with its compiled defaults.

## Optional phantom recall

**Off by default.** Automatic recall can switch on real 48 V after boot without an operator. Verify every connected device and cable on the selected inputs supports phantom. Keep downstream audio muted while switching. Leave split or shared mic lines out until you have verified the complete path. Turn off phantom before patching. The service reads the commanded setting, not measured socket voltage. Only use automatic power with a fixed, checked patch.

To save and restore a specific input, first set its desired 48 V state on the DL32. Replace 5 with an approved input number, or use a comma-separated list such as `5,12`. Each command replaces the entire approved list.

```sh
sudo dl32ctl phantom stage 5 --confirm
sudo dl32ctl status stage
sudo dl32ctl show stage
```

This captures the listed inputs only. The permission command itself does not switch live power. Use `sudo dl32ctl arm stage` to enable automatic saves and guarded startup recall. Wait for a stable save before turning off the DL32. Use `sudo dl32ctl save stage` to adopt the entire live profile immediately. Manual `restore stage` previews changes. Adding `--apply` can switch 48 V on or off on approved channels.

Use `sudo dl32ctl phantom stage off` to remove the permission without changing live power. Switch live 48 V off at the box as needed. Presets and history can only affect inputs still approved. Missing settings leave power untouched. The companion checks the boot and verifies ordinary settings before issuing any power commands, applies OFF before ON, and checks each command. It cannot guarantee that a wiring change is safe. A failure can leave a partial recall with live power and automation on hold. Check the box before retrying.

## When automation acts

- The foreground process polls armed units serially, normally once every 5 seconds per unit. It checks the firmware label, MAC, network, preamp lock and FPGA uptime. On 0.3.5.12 it uses the numeric `uptime_s` in the existing `GET /s` reply. No extra uptime request is made. Only the older 0.3.5.11 label uses `/i`. Neither path reads `/d`, which resets a diagnostic statistic. No persistent writes occur during unchanged monitoring.
- During normal monitoring, a change must be seen consistently for at least 10 seconds before autosave. Very recent changes can be lost on power failure. Use `save` to commit now. A complete return to defaults needs an explicit `save`, except when the only difference is switching off managed phantom power during continuous monitoring.
- Automatic recall needs a fresh boot estimate, exact known startup defaults, no active phantom power and repeated matching reads within the first 90 seconds of FPGA uptime. It relies on uptime and the host boot marker. This is an inference. A simultaneous Pi and DL32 restart can qualify. A Pi starting after the window requires manual reconciliation when settings differ.
- If the service starts with a different live mix, observes early edits, or loses contact for more than 20 seconds and returns to different settings, it avoids overwriting either copy. Review `status`, then choose `save` to keep the live mix or `restore --apply` to recall the saved one. A simple cable reconnect alone does not request a recall.
- Rate or multicast changes are deferred while unicast TX sessions occupy the table. Stop those subscriptions before attempting a conflicting manual recall. The firmware can still reject a change if another controller races the operation.
- Local JSON writes use a temporary file, sync and atomic replacement. Device control is sequential. A timeout or failed final check can leave some device changes applied. The service records **hold** before sending changes. If interrupted, inspect `status` and the journal. Retry `restore --apply` or explicitly adopt the current settings with `save`. Successful recovery from hold leaves automation paused until `arm`.

## Network and storage

Only use a trusted, isolated audio LAN. Communication and JSON files are plaintext. The MAC check prevents accidental use of a different unit at an address. It provides no authentication. The service initiates HTTP on TCP 80 and AoIP control requests on UDP 4440, 8800 and 8700. Allow replies. For rediscovery, allow multicast DNS on UDP 5353 to 224.0.0.251 and its replies. The listener exists only during discovery. Concurrent web-page polling can cause timeouts because the box serves one web connection at a time.

The installed script is `/usr/local/bin/dl32ctl`. The service file is `/etc/systemd/system/dl32.service`. Profiles and their recent history are in `/var/lib/dl32/NAME.json`, with presets in `/var/lib/dl32/presets/NAME/`. Back up the whole directory. Avoid hand edits while the service runs. The service and installed CLI use the same unprivileged account for these files.

For an uninstalled foreground trial on Linux, use `python3 dl32.py --dir ./trial add stage 192.0.2.50` and use the same `--dir ./trial` before each command, including `arm stage` and `run`. Run only one companion per device.

## Removal

```sh
sudo systemctl disable --now dl32.service
sudo rm /etc/systemd/system/dl32.service /usr/local/bin/dl32ctl
sudo systemctl daemon-reload
```

Profiles and the service account remain in place for recovery. See VALIDATION.md for test scope and the limits of this release.
