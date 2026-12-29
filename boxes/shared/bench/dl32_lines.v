// Copyright (c) 2026 Rieger Gergő and the OpenStagebox contributors
// The board of a DL32, both revisions (../lattice/boards/dl32.v), in the benches of the whole box: tb_top.v of either firmware includes this inside its module in the place of `top`, and has
// the converters and the controller around it. Watched all the time: the output board has the bit clock and the frame clock of the input board, and its
// master clock too up to 48 kHz. Above that SoundGrid gives the ADCs another one, from which they find their speed (ADC_FINDS_SPEED in adda_s32.v).
`include "board_wrong.v"
`ifndef SPARTAN_PADS                     // the new revision: four lines that never move
    wire [3:0] held_high;
    initial #0.1 forever begin if (held_high !== 4'b1111) board_wrong("a line that the original holds high is low"); @(held_high); end
`endif
    board #(.RSTW(6), .GATE(160000), .DAC_IDLEW(12)) dut (.clk16(1'b0),
        .a_clk(rclk0), .a_txen(txen0), .a_txd(txd0), .a_dv(dv_a), .a_err(1'b0), .a_rxd(rxd_a), .b_clk(rclk1), .b_txen(txen1), .b_txd(txd1), .b_dv(dv_b), .b_err(1'b0), .b_rxd(rxd_b),
        .phy_rst_n(n_phyrst), .mdc(mdc), .mdio(mdio), .spi_clk(sck), .spi_mosi(mosi), .spi_miso(miso), .sel_registers_n(sel0_n), .sel_peripherals_n(sel1_n),
        .pll_word(pll_in), .pll_cs_n(pll_cs_n), .pll_sck(pll_sck), .pll_din(pll_din), .pll_out(pll_out),
        .adc_d(adc_b), .adc_mclk(mclk), .adc_bclk(bclk), .adc_fsync(fsync), .adc_rst_n(adc_rst_n),
        .dac_d(dac_d), .dac_mclk(dac_mclk), .dac_bclk(dac_bclk), .dac_fsync(dac_fsync), .dac_rst_n(dac_rst_n), .st_d(st_d), .st_mclk(st_mclk), .st_bclk(st_bclk), .st_lrck(st_lrck),
`ifdef SPARTAN_PADS                      // the old revision: two balls that are only listened to
        .init_b(1'b1), .serial_in(1'b1),
`else
        .held_high(held_high),
`endif
        .sim_clk100(clk100), .sim_clk16(clk16), .sim_dbg(dbg), .sim_drck(drck), .sim_shift(shift), .sim_tdo(tdo));

    reg [7:0] was_fast = 0;              // the order for double speed reaches the clocks some cycles of the PLL later
    wire fast = dut.unit.clkctl[2] || was_fast != 0;
    always @(posedge pll_out) was_fast <= {was_fast[6:0], dut.unit.clkctl[2]};
    always @(mclk or bclk or fsync or dac_mclk or dac_bclk or dac_fsync) #0.1
        if ({dac_bclk, dac_fsync} !== {bclk, fsync} || (dac_mclk !== mclk && !fast)) board_wrong("the clocks of the two converter boards differ");
