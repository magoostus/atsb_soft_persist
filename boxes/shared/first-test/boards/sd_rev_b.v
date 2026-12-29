// Copyright (c) 2026 Rieger Gergő and the OpenStagebox contributors
// The test image without audio on the main board of the SD8 and SD16 revision B: the gateware with NO_AUDIO at the balls of that board, whose files are used as they are
// (../../lattice/boards/main_board.lpf.txt, sd_rev_b.lpf.txt). ../../lattice/Makefile builds it with KIND=first-test.
//
// Every ball towards converters and preamps stands still here, at a constant and not at the word of a program: at the level that the original image gives it from the end of the configuration
// until the controller speaks. Read from that image, not measured on a box. `top` has no line to any of them (NO_AUDIO).
//   preamp_off 1        D1: gain relays and 48 V off, if the reading is right
//   preamp_latch 1      E1: rests high in the original, and is low only while a word for the preamps goes over the bus
//   converter_rst_n 0   F1: the converters stay in reset
//   the rest            both chip selects high, control clock high and data low; no clock, no frame, no audio data
// The finished file is checked for each of these levels (sd_rev_b.mk.txt), and the bench watches them from the first ps on.
module board #(parameter CHAIN = 144)(
    input clk16,
    output a_clk, output a_txen, output [1:0] a_txd, input a_dv, input a_err, input [1:0] a_rxd,
    output b_clk, output b_txen, output [1:0] b_txd, input b_dv, input b_err, input [1:0] b_rxd,
    output phy_rst_n, output mdc, inout mdio,
    input spi_clk, input spi_mosi, inout spi_miso, input sel_registers_n, input sel_peripherals_n,
    output pll_word, output pll_cs_n, output pll_sck, output pll_din, input pll_out,
    input [1:0] adc_d, output dac_d, output [1:0] frame, output [2:0] bit_clock,
    output adc_cs_n, output dac_cs_n, output converter_rst_n, output control_sck, output control_sdo,
    output preamp_latch, output preamp_off);

    assign preamp_off = 1'b1, preamp_latch = 1'b1, converter_rst_n = 1'b0;
    assign adc_cs_n = 1'b1, dac_cs_n = 1'b1, control_sck = 1'b1, control_sdo = 1'b0;
    assign dac_d = 1'b0, frame = 2'b00, bit_clock = 3'b000;
`include "test_unit.v"
endmodule
