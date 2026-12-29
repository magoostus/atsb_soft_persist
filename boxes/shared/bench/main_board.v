// Copyright (c) 2026 Rieger Gergő and the OpenStagebox contributors
// What the boards of SD8, SD16 (revision B) and DL8 have in common in the benches of the whole box, as main_board.lpf.txt has their common balls: included by sd_rev_b_lines.v and dl8_lines.v,
// which have the instance `dut` with its converter lines and the wires `bit_clocks`, `frames`, `preamp_latch` and `preamp_off`.
//
// These boards are always as they are built, locked. So test-box-locked runs through them. Every test that needs gain, 48 V or more than 48 kHz stays with `top` alone, without a
// BOARD_FILE (../lattice/Makefile): the board files give NO_PREAMPS = 1, the preamp chain has no balls (its clock and data are those of the converters, latch and enable stand still), and which
// ball is a master clock is not known.
//
// Watched all the time, from the first ps on: gain and 48 V off at the balls, latch high, where the original images rest it. The copies of a clock agree at every edge. And no rate above 48 kHz.
`include "board_wrong.v"
    initial begin #0.001; forever begin if ({preamp_off, preamp_latch} !== 2'b11) board_wrong("preamp_off or preamp_latch is not high"); @(preamp_off or preamp_latch); end end
    always @(bit_clocks) #0.1 if (bit_clocks !== {BIT_CLOCKS{bit_clocks[0]}}) board_wrong("the copies of the bit clock differ");
    always @(frames) #0.1 if (frames !== {FRAMES{frames[0]}}) board_wrong("the copies of the frame clock differ");
    // The balls have the bit clock of `top`. Its master clock has the same 256 x Fs up to 48 kHz, a quarter of a period earlier, and half of that in double speed.
    always @(dut.unit.clkctl[2]) if (dut.unit.clkctl[2] === 1'b1) board_wrong("double speed, for which no ball has a master clock");

    // The converters: any two balls would do.
    assign bclk = bit_clocks[0], mclk = bit_clocks[BIT_CLOCKS - 1], fsync = frames[FRAMES - 1];
    // What `top` would do with the chain ends in the board. The tests look at it there, one lock before the one at the balls.
    assign ada_slat = dut.unit.ada_slat, ada_soen_n = dut.unit.ada_soen_n;
`ifndef AES_PINS_OFF                     // no balls for them either, and none in the image; a bench that has them listens inside
    assign aes_w = {dut.unit.aes_a_p, dut.unit.aes_a_n, dut.unit.aes_b_p, dut.unit.aes_b_n};
`endif
    // The board has no lines for a simulation: clocks and JTAG go to those of `top`.
    assign dut.unit.sim_clk100 = clk100, dut.unit.sim_clk16 = clk16, dut.unit.sim_drck = drck, dut.unit.sim_shift = shift;
    assign tdo = dut.unit.sim_tdo, dbg = dut.unit.sim_dbg;
    defparam dut.unit.RSTW = 6, dut.unit.GATE = 160000, dut.unit.DAC_IDLEW = 12;
