# Going back to the original firmware

You can always try to go back: the part of the stagebox that takes a firmware over USB is separate, and ATSB never writes to it.

## 1. Which box do you have?

Two versions of most boxes exist, with different chips inside. **Do not open it to find out**: there is mains voltage inside. Connect it as in step 3, and ATSB Flasher shows the revision at the top right.

| Box | Rev A (older, Xilinx) | Rev B (newer, Lattice) |
|---|---|---|
| Behringer SD8, SD16 | supported | supported, not tried on a real one |
| Midas DL32 | supported | supported, not tried on a real one |
| Behringer S32, S16, Midas DL16 | supported, not tried on a real one | supported, not tried on a real one |
| Midas DL8 | does not exist | supported, not tried on a real one |

Connecting a box writes nothing, and the program refuses one that it does not support. For the S32 the names A and B are ours, not Behringer's.

## 2. Download the original firmware

It belongs to Behringer, so it is not included. **Get it before you write anything else.**

1. Open **behringer.com**, or **midasconsoles.com** for a DL box, and go to the page of your box.
2. Look for the downloads and take the firmware **3.1**. The SD8 and SD16 share one file, every other box has its own.
3. Keep the `.zip` as it is. You do not need to unpack it or run anything.

| Box | File |
|---|---|
| SD8, SD16 | `Behringer_SD8_SD16_Firmware_3_1.zip` |
| S32 | `Behringer_S32_Firmware_3_1.zip` |
| S16 | `Behringer_S16_Firmware_3_1.zip` |
| DL8, DL16, DL32 | `Midas_DL8_Firmware_3_1.zip`, and so on |

Another version, a changed file or the file of another box is refused. It does not matter where the file comes from: the program compares it with the official one.

## 3. Write it

1. Switch off speakers and 48 V, and **unplug all XLRs**.
2. Switch the stagebox off, connect USB, then switch it on. On an S16 or DL16 hold **CONFIG** while you do.
3. Choose **Original Behringer**, or **Original Midas** for a DL box, and select the file. This is needed only once.
4. Click the button and wait until it says **written**. Do not switch off or unplug anything before.
5. **Unplug USB**, then switch the stagebox off and on.

## 4. Check it

Connect your console to AES50 port A. On an SD8 or SD16 of revision A the light of port A turns green. On a box that is marked as not tried, note before the first write how it behaves, and compare.

## If something goes wrong

- **It broke off in the middle.** Do not use the box: an S32 may even start with a part of the firmware. Switch it off, connect USB, switch it on and write again.
- **It does not start.** Is USB still connected? With USB it always waits for a firmware. Unplug it, then switch off and on.
- **It is not found.** Switch it off for a few seconds, then USB first and power second. Try another cable, and no hub.
- **Still not found, or it does not work?** Use the updater of the maker on a Windows computer: it is inside the same `.zip`, and it is the safest way. On a box that is marked as not tried, have such a computer within reach before you write.

## Has this been tried?

| Box | Way back |
|---|---|
| SD8, rev A | writing the original works, done several times; nobody has reported yet that the original firmware came back after an ATSB firmware |
| SD16, rev A | works, done by its owner, also after an ATSB firmware |
| S32, rev B | only simulated. Write the original once **before** the first ATSB firmware. It shows that ATSB Flasher can write your box and that the box works after it, not yet the return from an ATSB firmware |
| DL32, rev A | works, done once by its owner, after ATSB for SoundGrid 1.6.2. ATSB for AoIP is larger, and nobody has gone back from it: the program warns once more |
| SD8, rev B | written on two real ones by their owners, and back after a firmware of ours or their own build, with sound at a console |
| All others: SD16 rev B, S32 rev A, S16, DL8, DL16, DL32 rev B | only simulated, as for the S32. For S32, S16 and DL16 of rev A, our files are larger than the original: the program warns once more |
