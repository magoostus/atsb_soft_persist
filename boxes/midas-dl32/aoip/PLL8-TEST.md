# DL32 B AoIP PLL8 bench test

Experimental FPGA image for the Lattice DL32, based on flasher-0.14.2. No controller changes. Use a single Rev B DL32 on an isolated test network. Keep the flasher and official Midas DL32 3.1 recovery zip available. Read flasher/docs/original-firmware.md first. Recovery after ATSB on this revision is unverified. Never load an S32 or Rev A image.

## Hardware plan

1. Confirm the unit has worked with factory firmware, record the controller version if available and keep an alternative unit for live use. Save /s and /d under the previous build. Switch off 48 V and disconnect all XLRs, power amps, loudspeakers and earphones. Network clients can enable 48 V.
2. Use USB update mode and check the flasher identifies Midas DL32 revision B (26a0:000d). Load the local manifest with its image beside it. Verify the file hash, name and revision. Stop if any check fails. Allow the write to complete uninterrupted. Disconnect USB and cold boot.
3. Leave outputs disconnected. At 48 kHz wait at least 10 seconds and record several /s and /d readings. Expect PLL close to 48000 Hz, stable near-centred converter cells around 128, no continuing ADC error increase and all phantom settings off. If PLL is zero, wandering or far off, leave all audio disconnected. Save readings and return to the previous working configuration.
4. Before connecting sources have phantom power verified off at the sockets. With the PA and headphones disconnected, use a phantom-tolerant low-level source, one input at a time. Check meters and recorded network samples. Patch a low-level network tone to one output only and check it with a level meter or protected recorder. Stop for unexpected level, noise, changing clock or mapping. Check other channels individually. Only then repeat with everything disconnected at 44.1 kHz (PLL about 44100 Hz), then 48 kHz. Keep 48 V off.
5. Record boot repeatability, measured rate, cells, ADC errors, channel map and behavior after a network reconnect. Restore via the manufacturer's DL32 updater if needed. Never bypass a mute or a flasher check. Do not open the unit.

## Design and limitations

The FPGA owns only the PLL configuration pins. S32Flex+ AoIP uses a 64 times sample rate reference and twelve CS2000-CP writes for a multiplier of eight. The DL32 MCU continues to request converter resets and handle the preamps. The physical PLL model, SPI reception and analogue behavior remain unverified. The speed check supplements the existing converter watchdog. It cannot measure jitter, true lock or analogue level. Never use this bench build in a show.

Copyright (c) 2026 ATSB contributors

## 0.3.5.16 bench checks

- Pause the companion for the first boot. Retain 0.3.5.15 as the previous test package. Repeat cold starts at 48 kHz. The 20 ms guard is unchanged and the FPGA no longer records its timestamps. After the safety checks above, verify signals on channels 1, 9, 17 and 25, then the other channels. Check the PLL and ordinary ADC link error count.
- On separate primary and secondary test LANs, check a redundant unicast source through A loss, recovery, B loss and recovery. Watch packet loss and the restart and rebuild counts. A sender that insists on a fresh start on B may interrupt audio. There is no switch for the old behavior in this image.
- Set minimum receive latency in Dante Controller. Check the per-output web readout against the subscription type and sender limits. Confirm all four multicast groups remain and that the companion can still restore the intended rate, delay and routing.

## 0.3.5.17 bench checks

1. Pause the companion and keep 48 V recall disabled. Boot on isolated, separate A and B LANs with downstream audio muted. Check all four banks and the 0.3.5.17 page after a full reload.
2. Compare RX delay and FPP with a known sender. Change the RX minimum in Controller. Compare Sent to with the Controller flow list for unicast 4, 8 and 16 FPP, then multicast 16. Observe the independent delays and both link states.
3. On the isolated bench, compare the clock counters while following a known source. With one test receiver flow, disconnect its source and allow time for a timeout. Run dl32_status.py before and after reconnection. Check the event remains until another failure or reboot.
4. Rename the unit, confirm the saved profile and test a reboot with automation armed. Verify the playing outputs and the actual name. Test a DHCP change on primary and check the enrolled MAC and updated address.
5. Companion 0.3.0 now includes all 32 phantom switches in the profile. For a separate test, disconnect audio equipment and use a suitable phantom tester. Check the saved switches, verify ON and OFF recall and confirm untouched inputs stay off. Check voltages before connecting audio gear. Readback alone cannot verify voltage.
