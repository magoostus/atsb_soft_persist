# Changelog of the AoIP mode

Copyright (c) 2026 S32 AoIP port contributors.

## 0.4.0

**Simulated, not on an S32 yet.** The rest of what Eq-Libre published for their unit ([issue 3](https://github.com/riegergogi2001/atsb/issues/3)) is taken over, some of it in another form.

- **What is set outlives the power:** names, subscriptions, multicast flows, latency, rate, preferred leader, fixed addresses, gain, full scale of the outputs, Redundant or Switched. Never 48 V. [What is kept, how it is cleared, and why it
  cannot reach the update mode](README.md#what-is-kept-over-power-off).
- **Redundant or Switched** can be chosen in Dante Controller. [Switched](README.md#redundant-or-switched) puts a switch between the sockets, for boxes in a row. It looks for a ring before it joins them, and a ring, any frame that goes
  round or a storm parts them until a cable is moved. A new box is Redundant, as before. **The choice is kept: set Redundant again before a box is used with two networks**, or it joins them. The port LEDs of a box that is Switched go dark for a moment in every second, but only with a cable in.
- In Redundant the box always names both networks to a controller, also before B had a cable, and its clock record is laid out as a WING with two networks sends it.
- What is asked of the preamps at that moment is sent again 1, 2, 4 and 8 s after the start: 48 V off, unless somebody has switched it on since.
- The page says what is kept, which port is closed and why, and has "Forget settings". MUTE ALL held for 10 s from power-on clears too, with the power on until the port LEDs are back to normal. Console: `s` says `chain`, `closed` and `kept`, `d` the register of the switch, `c` what became of the requests to the leader of the clock.
- `make fw LOG=1`: a program with a log of the requests for flows, to look for a fault.
- The program may take 65,536 bytes in place of 57,344: so much ran on the second kind.
- Every program of the other boxes is the same byte for byte.

## 0.3.4

Not on an S32 yet. The program is that of the [SD16 0.3.4](../../../behringer-sd16/aoip/CHANGELOG.md).

- Faults that begin after 24.86 days without a break: no address, no outputs, no heartbeat, blinking LEDs. Here also the LED of port B, which showed that A receives something when nothing came.
- Port B is heard while port A is flooded.
- A mute takes whole frames on the two lines of 8 output channels (`rtl/adda_s32.v`, `make sim-mute`): a word cut behind its sign bit was one sample at full scale.

## 0.3.3

Not on an S32 yet. **For both kinds of S32 with the Lattice FPGA**, with the same images. Most of it goes back to Eq-Libre, who has a unit of the second kind and published findings and
changes for it ([issue 3](https://github.com/riegergogi2001/atsb/issues/3)). What is said to have run there ran with Eq-Libre's own build, not with this one.

- The program stays within 20 KB of RAM. It was linked for 48 KB, which the second kind does not have. The build works out how deep the stack can get, some 750 bytes, of 4,096 kept for it.
- The 16 outputs leave on eight stereo lines too, beside the two lines of 8 channels, with the same samples and behind the same mutes. Four pins are held high, as in the original image.
- AES/EBU 1 is a copy of outputs 13 and 14, AES/EBU 2 of 15 and 16, at all four rates. They were off before.
- Input 1 is no longer nearly silent after some starts: nothing is written before the registers of the gateware answer, and the gateware no longer stays one register behind when something is.
- A clock leader that never answers a request for the delay is followed after 20 s without: our time is then behind by the way through the network, some 20 us.
- Two networks: the sender hears signs of life on both all the time, and no second request while B brings the audio. A WING began its flow anew at such a request.
- "Rename device" can be used in Dante Controller.
- The LED of port B is red when its cable is out after B has been in use.
- A crash empties the FPGA too, some 2 ms after soft mute and relay, so no line of either kind is driven any more until the next start. The pins float then; what the outputs do has not been
  measured on a unit of either kind.
- The program alone has to end below 64 KB of flash: how much the second kind has is not known. `g` on the console says it now (`memory=`).
- The converters are set up with longer pauses.

Not taken over from the same source: the choice between "Switched" and "Redundant", and subscriptions, names and latency kept over power-off. [Why](README.md#left-out).

## 0.3.2

Not on an S32 yet. The fix of the SD16 0.3.2: a sender that refuses to change a running flow plays on after another patch.

## 0.3.1

Not on an S32 yet. What to test: [docs/hardware-test.md](docs/hardware-test.md).

- Two networks: the same audio on ports A and B, either cable may go. No frame of it has gone through port B yet; `PORT_B=0` builds it without.
- The Latency tab of Dante Controller, and every fix of the SD16 firmware from 0.2.0 to 0.3.1.
- Built from the sources of the SD16 in `boxes/behringer-sd16/aoip`; the copy of 0.2.0 is gone. The page is the common one.
- The maker is `ATSB`, as with the other boxes; it was `OpenStbx`.
- A change of the sample rate no longer moves the time by 10 or 20 ms.
- LED of port B shows the state of network B when it has a cable. Without one, and port A always, as before.
- MUTE ALL: the outputs are silent while the red button is held.
- A crash cuts the outputs, switches 48 V off and starts the program again. It ended in a loop before, with everything left as it was.
- At a change of the rate the outputs are muted before the converters go into reset, not after.
- Console: `s` says more (network B, reason of the last reset, crashes, MUTE ALL, time since the start), `g` shows the pins of the processor.
- Tests: start and rate change of the whole program, the finished program between two networks, gateware from pin to pin with all channels.
- Documents named by subject: `PHASE2_REVIEW.md` is `docs/review-0.2.0.md`, `PHASE3_BRINGUP.md` is `docs/bring-up.md`.

## 0.2.0

- First public source package of the S32Flex+ AoIP port for the Behringer S32.
- Gateware: 32 inputs, 16 analog outputs, Port A RMII, SPI register bridge,
  CS2000 clock setup and 48/96 kHz converter support.
- Firmware: 32 inputs and 16 outputs, gain and 48 V control on all 32 inputs,
  safe start for inputs 17-32, packed web page and USB diagnostic console.
- SoundGrid-style port LEDs: port A shows link, port B pulses on traffic,
  identify lights all four LEDs.
- Pure converter command table with host tests for single/dual speed and
  500 ms / 250 ms delays.
- Cleanup: removed console debug commands `w`, `i` and `0..3`, removed the
  ADC capture override and dead MCLK override.
- Hardware tests on one S32 unit at 96 kHz, 48 kHz and back to 96 kHz passed.
  No image or manifest is in the repository and ATSB Flasher does not support
  this box.
