// Copyright (c) 2026 Rieger Gergő and the OpenStagebox contributors
// The board of the test image for the DL8 (../boards/dl8.v) in tb_first.v. `still`: every ball that must not move, in the order of BOARD_LEVELS in ../boards/dl8.mk.txt.
    localparam STILL = 19;
    wire [STILL-1:0] still;
    board dut (.clk16(1'b0),
        .a_clk(rclk0), .a_txen(txen0), .a_txd(txd0), .a_dv(dv[0]), .a_err(1'b0), .a_rxd(rxd[1:0]), .b_clk(rclk1), .b_txen(txen1), .b_txd(txd1), .b_dv(dv[1]), .b_err(1'b0), .b_rxd(rxd[3:2]),
        .phy_rst_n(n_phyrst), .mdc(mdc), .mdio(mdio), .spi_clk(sck), .spi_mosi(mosi), .spi_miso(miso), .sel_registers_n(sel0_n), .sel_peripherals_n(sel1_n),
        .pll_word(pll_in), .pll_cs_n(pll_cs_n), .pll_sck(pll_sck), .pll_din(pll_din), .pll_out(pll_out), .adc_d(1'b1),
        .preamp_off(still[18]), .preamp_latch(still[17]), .converter_rst_n(still[16]), .held_low(still[15]), .adc_cs_n(still[14]), .dac_cs_n(still[13]), .control_sck(still[12]),
        .control_sdo(still[11]), .adc_frame(still[10]), .bit_clock({still[6], still[7], still[8], still[9]}), .dac_d({still[2], still[3], still[4], still[5]}),
        .dac_frame(still[1]), .dac_bit_clock(still[0]));
