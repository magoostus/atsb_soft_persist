`timescale 1ns/1ps
// Copyright (c) 2026 S32 AoIP port contributors
// The SPI bridge while its registers come out of reset: the program writes sooner than the PLL has locked, as it did on a box (docs/bring-up.md, section 3.2). What is lost is lost, but every
// later value must reach its own register, wherever in a transfer the reset ends: it is moved through writes alone, as on the box, and through a write, a read and a burst, in steps of 50 ns.
module tb_s32_bridge;
    reg clk100 = 0, clk16 = 0, resetn = 1; always #5 clk100 = ~clk100; always #31.25 clk16 = ~clk16;
    reg spi_ncs = 1, spi_clk = 0, spi_mosi = 0; wire spi_miso;
    wire [17:0] rate; wire [47:0] mac;
    s32_regs dut (.clk16(clk16), .resetn16(resetn), .clk_spi(clk100), .spi_cs(spi_ncs), .spi_sck(spi_clk), .spi_mosi(spi_mosi), .spi_miso(spi_miso), .rate(rate), .mac(mac),
        .rx_waits(2'd0), .rx_twins(8'd0), .rx_len(11'd0), .rx_ts(32'd0), .rx_tc(9'd0), .rx_data(32'd0), .tx_busy(1'b0), .tx_on(1'b0), .link(2'd0), .speed(6'd0), .counters(32'd0),
        .pll_mon(32'd0), .rx_check(32'd0), .aud_rd(32'd0), .adda_frames(16'd0), .dac_cell(8'd0), .adc_spare(16'd0));
`include "spi_tasks.v"
    integer before, step, bad = 0, runs = 0; reg mixed;
    // `before` whole writes in the reset, then what lies across its end.
    initial begin
        for (mixed = 0; runs < 2400; mixed = 1) for (before = 0; before < 4; before = before + 1) for (step = 0; step < 300; step = step + 1) begin
            resetn = 0; repeat (8) @(posedge clk16);
            fork
                begin
                    repeat (before) spi_wr(15'd24, 32'd5);
                    spi_wr(15'd7, 32'h11111111);
                    if (mixed) begin spi_read(15'd15); spi_wbuf[0] = 7; spi_wbuf[1] = 8; spi_write_burst(14'h1000, 2); end
                    else begin spi_wr(15'd24, 32'd6); spi_wr(15'd24, 32'd9); end
                end
                begin #(4500.0 * before + 50.0 * step) resetn = 1; end
            join
            #2000;
            spi_wr(15'd7, 32'h22222222); spi_wr(15'd8, 32'h3333); spi_wr(15'd2, 32'd96000);
            spi_read(15'd15); runs = runs + 1;
            if (spi_rd !== 32'd96000 || rate !== 18'd96000 || mac !== 48'h333322222222) begin
                bad = bad + 1; if (bad < 5) $display("FAIL: %0d writes before, reset ends at %0d ns: rate %0d, address %h, read %h", before, 50 * step, rate, mac, spi_rd);
            end
        end
        if (bad == 0) $display("OK S32 SPI bridge: %0d ends of the reset, each value in its own register", runs); else $display("FAIL: %0d of %0d", bad, runs);
        $finish;
    end
endmodule
