// Copyright (c) 2026 Rieger Gergő and the OpenStagebox contributors
// The board of the test image for SD8 and SD16 revision B (../boards/sd_rev_b.v) in tb_first.v. `still`: every ball that must not move, in the order of BOARD_LEVELS in ../boards/sd_rev_b.mk.txt.
    localparam STILL = 13;
    wire [STILL-1:0] still;
    board dut (.clk16(1'b0),
        .a_clk(rclk0), .a_txen(txen0), .a_txd(txd0), .a_dv(dv[0]), .a_err(1'b0), .a_rxd(rxd[1:0]), .b_clk(rclk1), .b_txen(txen1), .b_txd(txd1), .b_dv(dv[1]), .b_err(1'b0), .b_rxd(rxd[3:2]),
        .phy_rst_n(n_phyrst), .mdc(mdc), .mdio(mdio), .spi_clk(sck), .spi_mosi(mosi), .spi_miso(miso), .sel_registers_n(sel0_n), .sel_peripherals_n(sel1_n),
        .pll_word(pll_in), .pll_cs_n(pll_cs_n), .pll_sck(pll_sck), .pll_din(pll_din), .pll_out(pll_out), .adc_d(2'b10),
        .preamp_off(still[12]), .preamp_latch(still[11]), .converter_rst_n(still[10]), .adc_cs_n(still[9]), .dac_cs_n(still[8]), .control_sck(still[7]), .control_sdo(still[6]),
        .dac_d(still[5]), .frame({still[3], still[4]}), .bit_clock({still[0], still[1], still[2]}));
