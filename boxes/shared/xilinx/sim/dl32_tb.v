// Copyright (c) 2026 Rieger Gergő and the OpenStagebox contributors
`timescale 1ns/1ps
// The old DL32 board as it is built, with the program of either image running: what the pads do from the first moment, before any clock runs, and what the original controller finds on its
// bus. The numbers it is compared with are written here a second time on purpose. `make test-board BOX=dl32`; ends with OK or with the first thing that is wrong. A file of its own beside
// dl16_tb.v because the lines of the two boards are others; what they share is in controller_bus.v.
module dl32_tb;
`include "controller_bus.v"

    wire st_mclk, st_bclk, st_lrck; wire [1:0] dac_d; wire [7:0] st_d;
    assign quiet = dac_d === 2'b00 && st_d === 8'h00;
    board dut (.clk16(1'b0), .a_clk(), .a_txen(txen0), .a_txd(), .a_dv(1'b0), .a_err(1'b0), .a_rxd(2'b00), .b_clk(), .b_txen(txen1), .b_txd(), .b_dv(1'b0), .b_err(1'b0), .b_rxd(2'b00),
        .phy_rst_n(phyrst), .mdc(mdc), .mdio(mdio), .spi_clk(sck), .spi_mosi(mosi), .spi_miso(miso), .sel_registers_n(sel0_n), .sel_peripherals_n(sel1_n),
        .pll_word(pll_in), .pll_cs_n(pll_cs_n), .pll_sck(pll_sck), .pll_din(pll_din), .pll_out(pll_out),
        .adc_d(4'hF), .adc_mclk(mclk), .adc_bclk(bclk), .adc_fsync(fsync), .adc_rst_n(adc_rst_n),
        .dac_d(dac_d), .dac_mclk(dac_mclk), .dac_bclk(dac_bclk), .dac_fsync(dac_fsync), .dac_rst_n(dac_rst_n), .st_d(st_d), .st_mclk(st_mclk), .st_bclk(st_bclk), .st_lrck(st_lrck),
        .init_b(1'b1), .serial_in(1'b1),
        .sim_clk100(clk100), .sim_clk16(clk16), .sim_dbg(), .sim_drck(1'b0), .sim_shift(1'b0), .sim_tdo());
    defparam dut.GATE = 160000;

    // ---------------------------------------------------------------- all the time
    // The frame of the converters: a frame clock of one bit in 256, and on the lines to stereo converters 64 bits a frame.
    integer bits = 0, frame_bits = 0, st_bits = 0, st_frame = 0;
    always @(posedge bclk) begin bits = bits + 1; if (fsync) begin frame_bits = bits; bits = 0; end end
    always @(posedge st_bclk) st_bits = st_bits + 1;
    always @(posedge st_lrck) begin st_frame = st_bits; st_bits = 0; end

    initial begin
        before_the_clock;
        first_reads(32'h80010002); must(got[2] === 1'b1, "a link is reported too early");
        read_reg(32'h20098); must(got === 32'd0, "a rate in the register of AES50");
        resets_and_pll;
        // The first message of the program for the controller: 48 V off on every input, no gain above step 1 (0 dB), nothing for a box behind this one.
        first_message;
        for (i = 2; i < 10; i = i + 1) begin read_reg(32'h42000 + i); must((got & 32'hFEFEFEFE) === 32'd0, "the program asks for gain or 48 V at the start"); end
        for (i = 10; i < 15; i = i + 1) begin read_reg(32'h42000 + i); must(got === 32'd0, "something for a box behind this one"); end
        goes_on;
        must(frame_bits == 256 && st_frame == 64, "the frames of the converters");
        $display("OK old DL32 board: safe levels before the first clock, version, resets and PLL as the original, 48 V off and 0 dB in the first message, frames of 256 and 64 bits, no sound without a network");
        $finish;
    end
endmodule
