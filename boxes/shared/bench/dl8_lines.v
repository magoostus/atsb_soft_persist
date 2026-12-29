// Copyright (c) 2026 Rieger Gergő and the OpenStagebox contributors
// The board of a DL8 (../lattice/boards/dl8.v) in the benches of the whole box: tb_top.v of either firmware includes this inside its module in the place of `top`, and has the converters, the
// stereo ones too, and the controller around it. What is watched: main_board.v.
    localparam BIT_CLOCKS = 4, FRAMES = 1;
    wire [BIT_CLOCKS-1:0] bit_clocks; wire [FRAMES-1:0] frames; wire preamp_latch, preamp_off, held_low;
    board #(.CHAIN(`CHAIN)) dut (.clk16(1'b0),
        .a_clk(rclk0), .a_txen(txen0), .a_txd(txd0), .a_dv(dv_a), .a_err(1'b0), .a_rxd(rxd_a), .b_clk(rclk1), .b_txen(txen1), .b_txd(txd1), .b_dv(dv_b), .b_err(1'b0), .b_rxd(rxd_b),
        .phy_rst_n(n_phyrst), .mdc(mdc), .mdio(mdio), .spi_clk(sck), .spi_mosi(mosi), .spi_miso(miso), .sel_registers_n(sel0_n), .sel_peripherals_n(sel1_n),
        .pll_word(pll_in), .pll_cs_n(pll_cs_n), .pll_sck(pll_sck), .pll_din(pll_din), .pll_out(pll_out),
        .adc_d(adc0), .adc_frame(frames[0]), .bit_clock(bit_clocks), .dac_d(st_d), .dac_frame(st_lrck), .dac_bit_clock(st_bclk),
        .adc_cs_n(cs_ad_n), .dac_cs_n(cs_da_n), .converter_rst_n(adda_rst_n), .control_sck(ada_sclk), .control_sdo(ada_sdout), .preamp_latch(preamp_latch), .preamp_off(preamp_off), .held_low(held_low));
    initial begin #0.001; forever begin if (held_low !== 1'b0) board_wrong("the line that the original holds low is not"); @(held_low); end end
    assign dac_d0 = 1'b0;                // no line of 8 channels
`include "main_board.v"
