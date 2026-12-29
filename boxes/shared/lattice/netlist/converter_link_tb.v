// Copyright (c) 2026 Rieger Gergő and the OpenStagebox contributors
// The converter link of the SD16 (adda.v) with the ECP5 parts IDDR2 and ODDR2 of ../rtl/xilinx_parts.v, as it is synthesised, against the same file with its own simulation models of
// the pads (`adda_sim`, made by the Makefile with -DSIM): every line to the converters, and everything handed to the 16 MHz side, must be the same 1 ns after every edge of
// the PLL clock, at both speeds, with every setting of the capture, with a new seat of the frame and with the outputs muted and open.
//
// The two flip-flops of ODDR2 hold each other: each takes the other one's value. In a simulator the block of the falling edge runs once at time 0, before the first real edge and with an input that
// is not settled yet, and one x in there stays for ever. The FPGA starts them with 0. So the bench sets them to their start values after time 0.
`timescale 1ns/1ps
module tb;
    reg aclk = 1, c16 = 0; initial #100 forever #20.345 aclk = ~aclk;
    always #31.25 c16 = ~c16;
    reg dbl = 0; reg [7:0] cfg = 8'h03; reg [1:0] cap = 0; reg din = 0, din1 = 0, hold = 0, dac_upd = 0, seat_t = 0, mute = 1; reg [191:0] dac = 0;
    always #7.3 begin din <= $random; din1 <= $random; end
    always @(posedge c16) begin dac_upd <= ($random & 255) == 0; if (dac_upd) dac <= {6{$random}}; hold <= ($random & 63) == 0; end
    wire [383:0] ad_a, ad_b; wire [7:0] ce_a, ce_b; wire [15:0] sp_a, sp_b, fr_a, fr_b;
    wire mc_a, bc_a, fs_a, do_a, an_a, mc_b, bc_b, fs_b, do_b, an_b;
    adda_sim a (.aclk(aclk), .dbl(dbl), .cfg(cfg), .cap(cap), .mclk(mc_a), .bclk(bc_a), .fs(fs_a), .dout(do_a), .din(din), .din1(din1), .c16(c16), .hold(hold), .adc(ad_a), .adc_new(an_a),
                .dac(dac), .dac_upd(dac_upd), .seat_t(seat_t), .mute(mute), .dac_cell(ce_a), .spare_n(sp_a), .frames(fr_a));
    adda b (.aclk(aclk), .dbl(dbl), .cfg(cfg), .cap(cap), .mclk(mc_b), .bclk(bc_b), .fs(fs_b), .dout(do_b), .din(din), .din1(din1), .c16(c16), .hold(hold), .adc(ad_b), .adc_new(an_b),
            .dac(dac), .dac_upd(dac_upd), .seat_t(seat_t), .mute(mute), .dac_cell(ce_b), .spare_n(sp_b), .frames(fr_b));
    initial #2 begin b.om.a = 0; b.om.b = 0; b.ofs.a = 0; b.ofs.b = 0; end
    integer n [0:1], bad [0:1], k; initial begin n[0] = 0; n[1] = 0; bad[0] = 0; bad[1] = 0; end
    always @(aclk) #1 begin
        n[dbl] = n[dbl] + 1;
        if ({mc_a, bc_a, fs_a, do_a, an_a, ad_a, ce_a, sp_a, fr_a} !== {mc_b, bc_b, fs_b, do_b, an_b, ad_b, ce_b, sp_b, fr_b}) begin
            if (bad[0] + bad[1] == 0) $display("first difference at %0.3f ns: mclk %b %b, bclk %b %b, fs %b %b, dout %b %b", $realtime, mc_a, mc_b, bc_a, bc_b, fs_a, fs_b, do_a, do_b);
            bad[dbl] = bad[dbl] + 1;
        end
    end
    initial begin
        for (k = 0; k < 32; k = k + 1) begin
            dbl = k[4]; cfg = {3'b0, k[3], 1'b0, k[2:0]}; cap = k[1:0] ^ k[3:2]; #400000; seat_t = ~seat_t; #400000; mute = ~mute; #200000;
        end
        $display("single speed: %0d of %0d half cycles differ; double speed: %0d of %0d; %0d frames", bad[0], n[0], bad[1], n[1], fr_b);
        if (bad[0] || bad[1] || fr_b < 100) $display("FAILED converter link"); else $display("OK converter link with the parts of the ECP5, both speeds");
        $finish;
    end
endmodule
