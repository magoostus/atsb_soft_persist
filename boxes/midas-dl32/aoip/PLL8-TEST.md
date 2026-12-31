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

## Revision B startup gate test, 0.3.5.14

Use the disconnected bench setup above. Leave the companion stopped and keep the network setup and 48 kHz rate constant for comparison with 0.3.5.13. Cold-start at least five times, recording the ADC report before each restart. Check MCU request time, PLL speed qualification, actual ADC reset release, request-to-release interval and the four first-data times. The first release needs a live MCU request and 20 continuous ms of qualified PLL speed. With stable speed and an early request, expect release about 20 ms after qualification. The gate has no timeout bypass. Stop on a missing release, wrong converter rate, unexpected output, stalled bank or repeated reset. Record the result and use the previous working build if needed. On a healthy start only, with all audio disconnected, check 48 to 44.1 to 48 kHz. The delay applies once per FPGA configuration. Verify both the original mute behavior and data on every bank. MCU converter programming timing is unknown. A late reset release may cause the converters to miss setup commands.

## 0.3.5.15 reference and receiver checks

Use the disconnected bench setup and rollback precautions above. Start with one
designated bridge. On repeated cold starts check PLL speed and ADC request,
actual release at least 20 ms after stable speed, all four active banks and RUN.
Try 48 and 44.1 kHz and both directions of rate change. Check that signed trim
moves smoothly and that the PLL drop count stays constant at a steady rate.
Run a long loopback test at each rate, watching cells, gaps and delay exchanges.
With monitoring muted, test a known low-level signal into a recorder.
Verify all 16 receives while repatching duplicates and mixing packet sizes and
delays. Compare A loss, B loss, and restoration for both keepalive settings
with the actual transmitters. Check the four startup multicast groups remain.
Confirm renaming in Controller, rediscovery and companion recall on the bench.
