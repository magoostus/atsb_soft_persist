// Copyright (c) 2026 Rieger Gergő and the ATSB contributors
// SPDX-License-Identifier: GPL-3.0-only
`timescale 1ns/1ps

// The outputs of the whole gateware, pin to pin, with all that LV1 can send through a box: 32 inputs leave as a stream, come back, and 28 channels of it play.
// The eight stereo lines are read as a converter reads them and must have, in every sample, what the two lines of 8 channels have. They must be silent before
// the program opens them, when it closes them, when it stops, and while the converters are in reset, and no word of them may be cut in two: the rest of one is another
// number, up to full scale. The order and the format of the lines are those
// that Eq-Libre found on a real S32 (https://github.com/riegergogi2001/atsb/issues/3).
module tb_outputs;
 `include "regs.h"
 localparam QUIET_BITS = 14;          // 0.33 ms in place of a third of a second

 reg fpgaclk = 0, pll_out = 0;
 always #31.25 fpgaclk = ~fpgaclk;    // 16 MHz
 always #10.1725 pll_out = ~pll_out;  // 49.152 MHz

 reg  spi_ncs = 1, spi_clk = 0, spi_mosi = 0;
 wire spi_miso;
 wire ad_mclk, ad_bclk, ad_fsync, ad_nrst, da_mclk, da_bclk, da_fsync, da_nrst, da_data0, da_data1;
 reg  [3:0] ad_data = 0;
 wire st_mclk, st_bclk, st_lrck;
 wire [7:0] st_data;
 wire [3:0] board_on;
 wire aes_a, aes_an, aes_b, aes_bn;
 tri1 phy_mdio;
 wire [2:0] a, b;                     // enable and two bits of each network port: each one hears the other
 top #(.QUIET_BITS(QUIET_BITS)) dut(
  .fpgaclk(fpgaclk), .PLL_OUT(pll_out), .PLL_AUX(1'b1),
  .SPI_nCS(spi_ncs), .SPI_CLK(spi_clk), .SPI_MOSI(spi_mosi), .SPI_MISO(spi_miso), .MCU_PLL_nCS(1'b1), .MCU_PA4(1'b0), .MCU_PA2(1'b0),
  .AD_MCLK(ad_mclk), .AD_BCLK(ad_bclk), .AD_FSYNC(ad_fsync), .AD_nRESET(ad_nrst),
  .AD_DATA0(ad_data[0]), .AD_DATA1(ad_data[1]), .AD_DATA2(ad_data[2]), .AD_DATA3(ad_data[3]),
  .DA_MCLK(da_mclk), .DA_BCLK(da_bclk), .DA_FSYNC(da_fsync), .DA_nRESET(da_nrst), .DA_DATA0(da_data0), .DA_DATA1(da_data1),
  .DA2_MCLK(st_mclk), .DA2_BCLK(st_bclk), .DA2_LRCK(st_lrck), .DA2_SD(st_data), .HELD_HIGH(board_on),
  .AES3_A_TXP(aes_a), .AES3_A_TXM(aes_an), .AES3_B_TXP(aes_b), .AES3_B_TXM(aes_bn), .phy_mdio(phy_mdio),
  .aes50a_rmii_tx_en_out(a[2]), .aes50a_rmii_txd_1_out(a[1]), .aes50a_rmii_txd_0_out(a[0]),
  .aes50b_rmii_tx_en_out(b[2]), .aes50b_rmii_txd_1_out(b[1]), .aes50b_rmii_txd_0_out(b[0]),
  .aes50a_rmii_crs_dv_in(b[2]), .aes50a_rmii_rxd_1_in(b[1]), .aes50a_rmii_rxd_0_in(b[0]),
  .aes50b_rmii_crs_dv_in(a[2]), .aes50b_rmii_rxd_1_in(a[1]), .aes50b_rmii_rxd_0_in(a[0]),
  .aes50a_clk1_rx_in(1'b0), .aes50a_clk2_rx_in(1'b0), .aes50b_clk1_rx_in(1'b0), .aes50b_clk2_rx_in(1'b0)
 );
 `include "spi_tasks.h"
 `include "tdm_converters.h"

 integer errors = 0;
 task automatic check(input cond, input [639:0] msg);
  if (!cond) begin $display("FAIL: %0s", msg); errors = errors + 1; end
 endtask

 // Every sample of every input is another number: the number of the sample, that of the input, and the first one again upside down.
 function [23:0] sound(input [10:0] n, input [4:0] ch); sound = {n, ch, ~n[7:0]}; endfunction
 reg [10:0] n_in = 11'h400;           // negative for the whole part at 48 kHz: only there a cut word is loud
 integer c;
 always @(posedge ad_fsync) begin
  n_in = n_in + 11'd1;
  for (c = 0; c < 32; c = c + 1) adc_val[c] = sound(n_in, c[4:0]);
 end

 // A converter of 2 channels on each of the eight lines.
 reg [23:0] word[0:7], left[0:7];
 reg [5:0] bitno = 0;
 reg side = 0;
 integer l, tail = 0, ones = 0;
 always @(posedge st_bclk) begin
  if (st_lrck != side) begin side = st_lrck; bitno = 0; for (l = 0; l < 8; l = l + 1) word[l] = 0; end else bitno = bitno + 6'd1;
  for (l = 0; l < 8; l = l + 1) begin
   if (bitno >= 6'd1 && bitno <= 6'd24) word[l] = {word[l][22:0], st_data[l]};
   else if (st_data[l]) tail = tail + 1;
   if (bitno == 6'd24 && !side) left[l] = word[l];
   if (st_data[l]) ones = ones + 1;
  end
 end
 integer early = 0;                   // data that changes while the converter reads it
 always @(st_data) #1 if (st_bclk) early = early + 1;

 // In every sample of the run each output has a whole word on its stereo line, the one that stood in the memory when the sample began, or silence. Not
 // measured by the lines of 8 channels: a change of the rate cuts their sample short.
 integer cut = 0, whole = 0, m;
 reg [23:0] heard, stood[0:15];
 always @(negedge st_lrck) begin
  for (m = 0; m < 16; m = m + 1) begin
   heard = m[0] ? word[m / 2] : left[m / 2];
   if (heard !== 24'd0 && heard === stood[m]) whole = whole + 1;
   else if (heard !== 24'd0) begin
    if (cut == 0) $display("first cut word: %h on output %0d, %h is right, at %0t", heard, m + 1, stood[m], $time);
    cut = cut + 1;
   end
  end
  #1 for (m = 0; m < 16; m = m + 1) stood[m] = dut.back.ram[{~dut.local_st[0], 1'b0, m[3:0]}];
 end

 // At the end of a sample both kinds of lines have all 16 outputs of it.
 reg judge = 0;
 integer judged = 0, differ = 0, wrong = 0, jumps = 0;
 reg [10:0] n_was = 0;
 reg [23:0] got;
 always @(negedge st_lrck) if (judge) begin
  for (l = 0; l < 16; l = l + 1) begin
   got = l[0] ? word[l / 2] : left[l / 2];
   if (got !== dac_cap[l]) differ = differ + 1;
   if (got !== sound(left[0][23:13], l[4:0])) wrong = wrong + 1;
  end
  if (judged > 0 && left[0][23:13] !== n_was + 11'd1) jumps = jumps + 1;
  n_was = left[0][23:13];
  judged = judged + 1;
 end
 task automatic listen(input integer samples);
  begin
   @(negedge st_lrck) #1;
   judged = 0; differ = 0; wrong = 0; jumps = 0; judge = 1;
   while (judged < samples) stay(100);
   judge = 0;
   check(differ == 0, "the stereo lines have what the lines of 8 channels have");
   check(wrong == 0, "every output has its own input, all of the same sample");
   check(jumps == 0, "no sample is missing or comes twice");
  end
 endtask

 // The two AES/EBU sockets at 48 kHz: half cells of 8 clocks, the 24 bits of the sound from the 9th on, lowest first.
 reg [0:63] half_a = 0, half_b = 0;
 reg aes_judge = 0;
 integer aes_n = 0, aes_wrong = 0, k;
 reg [23:0] sa, sb;
 always @(negedge pll_out) if (dut.phase[2:0] == 3'd4) begin
  half_a = {half_a[1:63], aes_a}; half_b = {half_b[1:63], aes_b};
  if (dut.phase[8:3] == 6'd63 && aes_judge) begin
   for (k = 0; k < 24; k = k + 1) begin
    sa[k] = half_a[8 + 2 * k] ^ half_a[9 + 2 * k];
    sb[k] = half_b[8 + 2 * k] ^ half_b[9 + 2 * k];
   end
   aes_n = aes_n + 1;
   if (sa !== sound(sa[23:13], 5'd16 + dut.phase[9]) || sb !== sound(sa[23:13], 5'd18 + dut.phase[9]) || aes_an !== !aes_a || aes_bn !== !aes_b) aes_wrong = aes_wrong + 1;
  end
 end

 // The program at work: it reads the time in every turn of its loop.
 reg [63:0] tick;
 task automatic stay(input integer us);
  realtime until_then;
  begin
   until_then = $realtime + us * 1000.0;
   while ($realtime < until_then) begin spi_r64_tick(tick); #20000; end
  end
 endtask

 reg [31:0] r, refused;
 integer tdm_ones = 0;
 always @(posedge da_bclk) if (da_data0 || da_data1) tdm_ones = tdm_ones + 1;
 task automatic silent(input integer us, input busy, input [639:0] why);
  begin
   #25000 ones = 0; tdm_ones = 0;     // the words that were on the lines go on to their end: `cut` looks at them
   if (busy) stay(us); else #(us * 1000);
   check(ones == 0, why);
   check(tdm_ones > 0 || !da_nrst, "the other lines have sound at that time");
  end
 endtask

 realtime t0;
 task automatic clocks(input real ns, input [639:0] what);        // MCLK, and the other two by it
  begin
   @(posedge st_mclk) t0 = $realtime; repeat (64) @(posedge st_mclk); check($realtime - t0 > 63.9 * ns && $realtime - t0 < 64.1 * ns, what);
   @(posedge st_bclk) t0 = $realtime; repeat (16) @(posedge st_bclk); check($realtime - t0 > 63.9 * ns && $realtime - t0 < 64.1 * ns, what);
   @(posedge st_lrck) t0 = $realtime; @(negedge st_lrck) check($realtime - t0 > 127.9 * ns && $realtime - t0 < 128.1 * ns, what);
   @(posedge st_lrck) check($realtime - t0 > 255.9 * ns && $realtime - t0 < 256.1 * ns, what);
  end
 endtask

 // Stream s: `count` channels from input `first` on, out at a port, and back to the outputs of the same numbers. The box has 28 of them.
 integer w;
 task automatic stream(input integer s, input integer count, input integer first, input port);
  reg [7:0] in[0:39], out[0:39];
  integer i;
  begin
   for (i = 0; i < 40; i = i + 1) begin
    in[i]  = (i < count) ? first + i : 8'hff;
    out[i] = (i < count && first + i < 28) ? first + i : 8'hff;
   end
   spi_w32(REG_TX_TABLE_BASE + s * 16, count << 4 | port << 1 | 32'd1);
   spi_w32(REG_TX_TABLE_BASE + s * 16 + 1, 32'h0267aabb);
   spi_w32(REG_TX_TABLE_BASE + s * 16 + 2, 32'hccdd0040 + s);
   spi_w32(REG_RX_TABLE_BASE + s * 16, 32'd32 << 10 | count << 4 | 32'd1);
   spi_w32(REG_RX_TABLE_BASE + s * 16 + 1, 32'h0267aabb);
   spi_w32(REG_RX_TABLE_BASE + s * 16 + 2, 32'hccdd0040 + s);
   for (i = 0; i < 40; i = i + 4) begin
    spi_w32(REG_TX_TABLE_BASE + s * 16 + 4 + i / 4, {in[i + 3], in[i + 2], in[i + 1], in[i]});
    spi_w32(REG_RX_TABLE_BASE + s * 16 + 4 + i / 4, {out[i + 3], out[i + 2], out[i + 1], out[i]});
   end
  end
 endtask

 // The other rate as the program sets it (s32-core/src/app.rs): closed, 20 ms for the mute pin and the relay, converters in reset, rate. Here two samples stand for the 20 ms: a word that is under way ends within one.
 task automatic change_rate(input double);
  begin
   spi_w32(REG_STEREO, 32'd0);
   stay(50);
   spi_w32(REG_CTRL, 32'h000000f0);
   spi_w32(REG_RATE, {31'd0, double});
  end
 endtask

 initial begin #60_000_000 $display("FAIL: the bench does not come to its end"); $fatal(1); end      // it takes 30 ms

 initial begin
  for (w = 0; w < 32; w = w + 1) adc_val[w] = 0;
  #200;
  check(board_on === 4'b1111, "the four pins of the board are high from the start");
  dut.configure.warm = 20'hffff0;     // not the 20 ms that the clock chip gets
  wait (dut.done === 1'b1);
  #2000 clocks(81.38, "48 kHz: MCLK 256, BCLK 64 and LRCK 1 x Fs");

  // All 32 inputs in one stream at 48 kHz, 53 Mbit/s
  spi_w32(REG_MAC_HI, 32'h0267aabb); spi_w32(REG_MAC_LO, 32'h0000ccdd);
  spi_w32(REG_CTRL, 32'h000000f8);
  stream(0, 32, 0, 1'b0);
  spi_w32(REG_ACT_CTRL, 32'd2);
  stay(7000);                         // a channel comes in over 256 samples
  silent(500, 1'b1, "closed until the program opens them");
  spi_w32(REG_STEREO, 32'd1);
  stay(100);
  spi_r32(REG_CNT_RX_REJ, refused);
  aes_judge = 1; listen(200); aes_judge = 0;
  check(aes_n >= 390 && aes_wrong == 0, "AES/EBU 1 and 2 have channels 17 to 20");
  spi_r32(REG_CNT_RX_REJ, r); check(r == refused, "no packet refused");
  $display("PASS 48 kHz: 32 inputs in one stream, %0d samples of 16 outputs on both kinds of lines, %0d halves of AES/EBU", judged, aes_n);

  for (w = 0; w < 32; w = w + 1) begin // closed and opened everywhere in a sample, 20.8 us long
   spi_w32(REG_STEREO, 32'd0); #(25000 + 651 * w);
   spi_w32(REG_STEREO, 32'd1); #(25000 + 1953 * w);
  end
  check(cut == 0, "whole words when the program closes and opens the lines");
  spi_w32(REG_STEREO, 32'd0);
  silent(300, 1'b1, "closed by the program, as a fault handler does");
  spi_w32(REG_STEREO, 32'd1);
  #400000;                            // the program stands still
  silent(300, 1'b0, "closed because nothing comes from the processor");
  spi_r32(REG_STEREO, r); check(r == 32'd0, "and it can read that");
  stay(100); listen(20);              // it goes on
  check(cut == 0, "whole words when the program stops and goes on");
  spi_w32(REG_CTRL, 32'h000000f0);
  spi_r32(REG_STEREO, r); check(r == 32'd0, "closed while the converters are in reset");       // their sound is gone then too, so the lines alone prove nothing
  silent(300, 1'b1, "silent while the converters are in reset");
  spi_w32(REG_CTRL, 32'h000000f8);
  stay(1500); ones = 0; stay(50);
  check(ones > 0, "sound again after the reset");
  check(cut == 0, "whole words around the reset of the converters");
  $display("PASS silent before the start, on a fault, when the program stands still, in reset");

  // 96 kHz: 16 inputs through each port, 53 Mbit/s each, as in a LAG
  change_rate(1'b1);
  stream(0, 16, 0, 1'b0); stream(1, 16, 16, 1'b1);
  spi_w32(REG_ACT_CTRL, 32'd2);
  spi_w32(REG_CTRL, 32'h000000f8);
  stay(3000);
  clocks(40.69, "96 kHz: MCLK 256, BCLK 64 and LRCK 1 x Fs");
  silent(300, 1'b1, "closed at 96 kHz too until the program opens them");
  spi_w32(REG_STEREO, 32'd1);
  spi_r32(REG_CNT_RX_REJ, refused);
  stay(100); listen(400);
  spi_r32(REG_CNT_RX_REJ, r); check(r == refused, "no packet refused at 96 kHz");
  $display("PASS 96 kHz: 32 inputs through two ports, %0d samples of 16 outputs on both kinds of lines", judged);
  for (w = 0; w < 16; w = w + 1) begin // the sample is 10.4 us long
   spi_w32(REG_STEREO, 32'd0); #(13000 + 651 * w);
   spi_w32(REG_STEREO, 32'd1); #(13000 + 1953 * w);
  end
  change_rate(1'b0);
  silent(300, 1'b1, "closed when the rate goes back to 48 kHz");
  check(cut == 0, "whole words at 96 kHz and at both changes of the rate");
  $display("the whole run: %0d words of sound on the stereo lines, %0d words are cut", whole + cut, cut);

  check(tail == 0, "zeros behind the 24 bits");
  check(early == 0, "data changes on the falling edge only");
  if (errors == 0) $display("ALL OUTPUT TESTS PASSED");
  else begin $display("OUTPUT TESTS FAILED: %0d errors", errors); $fatal(1); end
  $finish;
 end
endmodule
