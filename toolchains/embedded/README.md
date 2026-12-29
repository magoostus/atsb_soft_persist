# Embedded compiler

RISC-V GCC with `rv32ic` / `ilp32`, for the processor program of every box with the original controller. Version used: 16.2.0, **the only one for the AoIP program of the old DL32 and S32**, which has some 20 bytes left with it. The program nearly fills its
memory, so another version may not fit (13.2.0 of Ubuntu 24.04 does not, on the SD16); it gives a different, still correct, binary.

The usual prefixes are found by themselves, another one goes into `CROSS`: see [build and test](../../boxes/behringer-sd16/soundgrid/docs/build-and-test.md).
