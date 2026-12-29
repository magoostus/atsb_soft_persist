// Copyright (c) 2026 Rieger Gergő and the OpenStagebox contributors
// The test image without audio on the Midas DL8: as sd_rev_b.v, which says what stands still and why, at the balls of this box: ../../lattice/boards/main_board.lpf.txt and dl8.lpf.txt.
// On K1 the SD8 listens and the DL8 sends, so the image of the one must never go to the other.
// One thing is not read: at what level the original starts the four lines of audio data, which come out of its memories. Low here, as the clocks beside them.
//   preamp_off D1, preamp_latch D2, converter_rst_n E2, control_sck E1, control_sdo F2
//   held_low 0          T1: the original holds it low for good, driven. What hangs on it is not known, so it is driven here too and not left to the weak pull-down
module board #(parameter CHAIN = 72)(
    input clk16,
    output a_clk, output a_txen, output [1:0] a_txd, input a_dv, input a_err, input [1:0] a_rxd,
    output b_clk, output b_txen, output [1:0] b_txd, input b_dv, input b_err, input [1:0] b_rxd,
    output phy_rst_n, output mdc, inout mdio,
    input spi_clk, input spi_mosi, inout spi_miso, input sel_registers_n, input sel_peripherals_n,
    output pll_word, output pll_cs_n, output pll_sck, output pll_din, input pll_out,
    input adc_d, output adc_frame, output [3:0] bit_clock,
    output [3:0] dac_d, output dac_frame, output dac_bit_clock,
    output adc_cs_n, output dac_cs_n, output converter_rst_n, output control_sck, output control_sdo,
    output preamp_latch, output preamp_off, output held_low);

    assign preamp_off = 1'b1, preamp_latch = 1'b1, converter_rst_n = 1'b0, held_low = 1'b0;
    assign adc_cs_n = 1'b1, dac_cs_n = 1'b1, control_sck = 1'b1, control_sdo = 1'b0;
    assign adc_frame = 1'b0, bit_clock = 4'b0000, dac_d = 4'b0000, dac_frame = 1'b0, dac_bit_clock = 1'b0;
`include "test_unit.v"
endmodule
