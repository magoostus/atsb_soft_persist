// Copyright (c) 2026 Rieger Gergő and the OpenStagebox contributors
// Main board of the Midas DL32: the gateware of the SD16, module top, with the audio block of the S32. For both revisions, which have the same lines on other balls: the Lattice FPGA
// (LFE5U-25F, dl32.lpf.txt and dl32.mk.txt here) and the Xilinx one (XC3S1400A, ../../xilinx/boards/dl32.ucf and dl32.mk.txt). Simulated only: no DL32 has run it.
//
// Gain and 48 V: this FPGA has no line to the preamps. The original controller drives them, and only when a message of ours in its mailbox asks for it; after power-on they are off.
// It sets the converters up as well, over lines of its own.
// Two kinds of output board exist, and the original image drives both at once, so we do too: two lines of 8 channels with dac_*, and eight lines of 2 channels with st_*. Outputs 1 to 8 are
// on dac_d[0] and st_d[3:0], 9 to 16 on dac_d[1] and st_d[7:4]: read from the original image, where both kinds are fed by the same 16 registers.
//
// SPARTAN_PADS: the old revision, which has two balls more, both only listened to. `init_b` is T12, which the original holds high and we leave to a pull-up, because it belongs to the
// configuration of the FPGA too; `serial_in` is P11, an input there that nothing uses. The two logs of serial lines take them, which JTAG can read, so that the balls stay inputs.
// The new revision has four lines instead that the original holds high for good, held_high, and so do we (dl32.lpf.txt).
//
// The parameters are those of top that a bench sets; the image is built with their values here.
module board #(parameter RSTW = 22, parameter GATE = 16000000, parameter DAC_IDLEW = 18, parameter CHAIN = 144)(
    input clk16,
    output a_clk, output a_txen, output [1:0] a_txd, input a_dv, input a_err, input [1:0] a_rxd,
    output b_clk, output b_txen, output [1:0] b_txd, input b_dv, input b_err, input [1:0] b_rxd,
    output phy_rst_n, output mdc, inout mdio,
    input spi_clk, input spi_mosi, inout spi_miso, input sel_registers_n, input sel_peripherals_n,
    output pll_word, output pll_cs_n, output pll_sck, output pll_din, input pll_out,
    input [3:0] adc_d, output adc_mclk, output adc_bclk, output adc_fsync, output adc_rst_n,
    output [1:0] dac_d, output dac_mclk, output dac_bclk, output dac_fsync, output dac_rst_n,
    output [7:0] st_d, output st_mclk, output st_bclk, output st_lrck
`ifdef SPARTAN_PADS
    , input init_b, input serial_in
`else
    , output [3:0] held_high
`endif
`ifdef SIM
    , input sim_clk100, input sim_clk16, output [1023:0] sim_dbg, input sim_drck, input sim_shift, output sim_tdo
`endif
    );

`ifndef SPARTAN_PADS
    wire init_b = 1'b1, serial_in = 1'b1;
    assign held_high = 4'b1111;
`endif
    top #(.RSTW(RSTW), .GATE(GATE), .DAC_IDLEW(DAC_IDLEW), .CHAIN(CHAIN)) unit (.fpgaclk(clk16),
        .phy0_rclk(a_clk), .phy0_txen(a_txen), .phy0_txd(a_txd), .phy0_dv(a_dv), .phy0_err(a_err), .phy0_rxd(a_rxd),
        .phy1_rclk(b_clk), .phy1_txen(b_txen), .phy1_txd(b_txd), .phy1_dv(b_dv), .phy1_err(b_err), .phy1_rxd(b_rxd),
        .n_phyrst(phy_rst_n), .phymdc(mdc), .phymdio(mdio),
        .spi_clk(spi_clk), .sel0_n(sel_registers_n), .sel1_n(sel_peripherals_n), .spi_mosi(spi_mosi), .spi_miso(spi_miso), .u1tx(serial_in), .u1rx(init_b),
        .pll_in(pll_word), .pll_cs_n(pll_cs_n), .pll_din(pll_din), .pll_sck(pll_sck), .pll_out(pll_out),
        .mclk(adc_mclk), .bclk(adc_bclk), .fsync(adc_fsync), .adda_rst_n(adc_rst_n), .adc_d0(adc_d[0]), .adc_d1(adc_d[1]), .adc_d2(adc_d[2]), .adc_d3(adc_d[3]),
        .dac_mclk(dac_mclk), .dac_bclk(dac_bclk), .dac_fsync(dac_fsync), .dac_rst_n(dac_rst_n), .dac_d0(dac_d[0]), .dac_d1(dac_d[1]),
        .st_mclk(st_mclk), .st_bclk(st_bclk), .st_lrck(st_lrck), .st_d(st_d),
`ifdef SIM
        .sim_clk100(sim_clk100), .sim_clk16(sim_clk16), .sim_dbg(sim_dbg), .sim_drck(sim_drck), .sim_shift(sim_shift), .sim_tdo(sim_tdo),
`endif
        // the lines to converters and preamps of an SD16: the controller of this box has its own
        .ada_sclk(), .ada_sdout(), .ada_slat(), .ada_soen_n(), .cs_ad_n(), .cs_da_n());
endmodule
