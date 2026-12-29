// Copyright (c) 2026 Rieger Gergő and the OpenStagebox contributors
// The gateware inside the module `board` of sd_rev_b.v and dl8.v, which share the main board: clock, network, bus of the controller and PLL, and nothing else, because with NO_AUDIO there is
// nothing else. A file for both, so that neither can get a line that the other has not.
`ifndef NO_AUDIO
    this_board_is_for_the_test_image_only stop();
`endif
    top #(.CHAIN(CHAIN), .NO_PREAMPS(1)) unit (.fpgaclk(clk16),
        .phy0_rclk(a_clk), .phy0_txen(a_txen), .phy0_txd(a_txd), .phy0_dv(a_dv), .phy0_err(a_err), .phy0_rxd(a_rxd),
        .phy1_rclk(b_clk), .phy1_txen(b_txen), .phy1_txd(b_txd), .phy1_dv(b_dv), .phy1_err(b_err), .phy1_rxd(b_rxd),
        .n_phyrst(phy_rst_n), .phymdc(mdc), .phymdio(mdio),
        .spi_clk(spi_clk), .sel0_n(sel_registers_n), .sel1_n(sel_peripherals_n), .spi_mosi(spi_mosi), .spi_miso(spi_miso), .u1tx(1'b1), .u1rx(1'b1),
        .pll_in(pll_word), .pll_cs_n(pll_cs_n), .pll_din(pll_din), .pll_sck(pll_sck), .pll_out(pll_out),
        .adc_rst_n(), .dac_rst_n(), .init_b(1'b1));
