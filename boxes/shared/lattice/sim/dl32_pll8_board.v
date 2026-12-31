// Copyright (c) 2026 ATSB contributors and Rieger Gergő
// As-built processor program. Start with all clocks quiet, check the DL32
// controller interface, then interrupt and restore the PLL return.
// The simulated controller asks for the outputs, with no network attached.
`timescale 1ns/1ps
module dl32_pll8_board;
`include "controller_bus.v"
`include "pll8_spi.v"
    wire [1:0] dac_d;
    wire [7:0] st_d;
    wire [3:0] held_high;
    wire st_mclk, st_bclk, st_lrck;
    assign quiet = dac_d === 2'b00 && st_d === 8'h00;
    board dut (.clk16(1'b0), .a_clk(), .a_txen(txen0), .a_txd(), .a_dv(1'b0), .a_err(1'b0), .a_rxd(2'b00),
        .b_clk(), .b_txen(txen1), .b_txd(), .b_dv(1'b0), .b_err(1'b0), .b_rxd(2'b00),
        .phy_rst_n(phyrst), .mdc(mdc), .mdio(mdio), .spi_clk(sck), .spi_mosi(mosi), .spi_miso(miso),
        .sel_registers_n(sel0_n), .sel_peripherals_n(sel1_n),
        .pll_word(pll_in), .pll_cs_n(pll_cs_n), .pll_sck(pll_sck), .pll_din(pll_din), .pll_out(pll_out),
        .adc_d(4'b0), .adc_mclk(mclk), .adc_bclk(bclk), .adc_fsync(fsync), .adc_rst_n(adc_rst_n),
        .dac_d(dac_d), .dac_mclk(dac_mclk), .dac_bclk(dac_bclk), .dac_fsync(dac_fsync), .dac_rst_n(dac_rst_n),
        .st_d(st_d), .st_mclk(st_mclk), .st_bclk(st_bclk), .st_lrck(st_lrck), .held_high(held_high),
        .sim_clk100(clk100), .sim_clk16(clk16), .sim_dbg(), .sim_drck(1'b0), .sim_shift(1'b0), .sim_tdo());
    initial begin #45000000 $fatal(1, "timeout"); end
    always @(posedge clk16) must(held_high === 4'hf && !dut.unit.trap,"board levels or trap");
    initial begin
        force pll_out = 0;
        before_the_clock;
        first_reads(32'h80010002);
        requested_resets;
        first_message;
        for (i = 2; i < 10; i = i+1) begin
            read_reg(32'h42000+i);
            must((got & 32'hFEFEFEFE) === 32'd0,"unexpected phantom or gain");
        end
        wait(pll8_configured);
        // Try to overwrite the ratio via the MCU after the real SPI sequence.
        write_reg(32'h0B,2); sel1_n=0; #400 shift_out(24,24'h9e0601); #200 sel1_n=1;
        must(pll8_n==12,"controller transaction leaked");
        force dut.unit.mcu_run=1; // request only, both hardware watchdogs remain in circuit
        #100000 must(!dut.unit.run && !dut.unit.adda_alive,"allowed missing PLL");
        release pll_out;
        wait (dut.unit.pll_speed_ok === 1); #1;
        must(!adc_rst_n && !dut.unit.run,"released at qualification");
        repeat (319999) @(posedge clk16);
        #1 must(!adc_rst_n && !dut.unit.run,"release before 20 ms");
        @(posedge clk16);
        #1 must(adc_rst_n && dut.unit.run && dut.unit.pll_speed_ok,"failed release after 20 ms");
        $display("PASS reset held for 320000 edges after speed qualification");
        force pll_out=0;
        #130000 must(!dut.unit.run && !dut.unit.adda_alive && adc_rst_n,"no lost-frame mute or ADC re-armed");
        read_reg(32'h0F); must(!got[31],"run still advertised after clock loss");
        #2000000 must(!dut.unit.pll_speed_ok,"speed lock survived no clock");
        release pll_out;
        #3200000 must(dut.unit.run,"failed to recover after clock loss");
        must(adc_rst_n,"unexpected reset on speed loss");
        release dut.unit.mcu_run;
        write_reg(32'h0E,32'h08000000); #1000 must(!adc_rst_n && dac_rst_n,"ignored MCU reset");
        write_reg(32'h0E,32'h18000000); #1000 must(adc_rst_n && dac_rst_n,"delay repeated on second release");
        $display("OK DL32 B PLL8 board: boot, version, reset, first preamp message, SPI ownership, RUN and clock-loss mute, recovery and both outputs quiet");
        $finish;
    end
    task requested_resets;
        begin
            asked_adc=1; write_reg(32'h0E,32'h10000000); #1000 must(!adc_rst_n && !dac_rst_n && dut.unit.r0e[28],"ADC must wait for PLL");
            asked_dac=1; write_reg(32'h0E,32'h18000000); #1000 must(!adc_rst_n && dac_rst_n,"DAC must follow controller");
        end
    endtask
endmodule
