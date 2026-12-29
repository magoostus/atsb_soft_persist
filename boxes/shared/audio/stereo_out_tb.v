// Copyright (c) 2026 Rieger Gergő and the OpenStagebox contributors
// stereo_out.v against converters that know nothing of it: they find the frame from LRCK and BCLK alone, as the data sheets of I2S parts say. Every sample at its place and none
// lost or twice after the seat, silence in whole frames, clocks without a cut outside of a seat. LINES, FS (48000, 96000 ...) and STEREO_ORDER from the command line.
`timescale 1ns/1ps
`ifndef LINES
`define LINES 4
`endif
`ifndef FS
`define FS 48000
`endif
`ifndef STEREO_ORDER
`define STEREO_ORDER FEDCBA9876543210
`endif
module tb;
    localparam [63:0] ORDER = 64'h`STEREO_ORDER;     // output of each half of a line, see stereo_out.v
    localparam N = 2 * `LINES;
    reg aclk = 0, c16 = 0; always #(1.0e9 / (1024.0 * `FS)) aclk = ~aclk; always #31.25 c16 = ~c16;
    // The sample clock: locked to aclk as the PLL is, SHIFT eighths of a sample beside it, in steps of the 16 MHz.
    reg [8:0] a = 0; always @(posedge aclk) a <= a + 1'b1;
    reg [2:0] shift = 0; wire [8:0] at = a + {shift, 6'd0};
    reg [2:0] s = 0; reg [48*`LINES-1:0] dac = 0; reg upd = 0; reg [15:0] k = 0; integer c;
    always @(posedge c16) begin
        s <= {s[1:0], at[8]}; upd <= 0;
        if (s[2] && !s[1]) begin upd <= 1; k <= k + 1'b1; for (c = 0; c < N; c = c + 1) dac[24*c +: 24] <= {1'b1, c[3:0], k + 16'd1, 3'b101}; end
    end
    reg seat_t = 0, mute = 1;
    wire mclk, bclk, lrck; wire [`LINES-1:0] d;
    stereo_out #(.LINES(`LINES)) dut (.aclk(aclk), .c16(c16), .dac(dac), .dac_upd(upd), .seat_t(seat_t), .mute(mute), .mclk(mclk), .bclk(bclk), .lrck(lrck), .d(d));

    integer bad = 0, seen = 0, silent = 0, nm = 0, nb = 0, bitn = 99, l, was = -1; reg lr = 0, strict = 0, half = 0, first = 1, zero;
    reg [31:0] sh [0:`LINES-1]; reg [31:0] left [0:`LINES-1]; reg [15:0] kk;
    task fail(input [8*40-1:0] what); begin bad = bad + 1; if (bad < 9) $display("%0t %0s", $time, what); end endtask
    always @(posedge mclk) nm = nm + 1;
    always @(lrck or d) if (strict && $realtime > 0 && bclk) fail("LRCK or data changes while BCLK is high");
    always @(posedge bclk) begin
        nb = nb + 1;
        if (lrck !== lr) begin                           // this rising edge still reads the last bit of the half before; the next one the first
            for (l = 0; l < `LINES; l = l + 1) sh[l] = {sh[l][30:0], d[l]};
            if (strict && nb != 32) fail("a half has not 32 BCLK");
            if (strict && !lrck && nm != 0 && half && nm != 256) fail("a frame has not 256 MCLK");
            nb = 0;
            if (lr == 0) for (l = 0; l < `LINES; l = l + 1) left[l] = sh[l];
            else begin nm = 0; half = 1; if (strict) frame; end
            lr = lrck;
        end else for (l = 0; l < `LINES; l = l + 1) sh[l] = {sh[l][30:0], d[l]};
    end
    task frame; begin
        zero = left[0] == 0; kk = left[0][18+8-:16];
        for (l = 0; l < `LINES; l = l + 1)
            if (zero) begin if (left[l] != 0 || sh[l] != 0) fail("half of a frame is silent"); end
            else if (left[l] !== {1'b1, 3'd0, 1'b0, kk, 3'b101, 8'd0} + (ORDER[8*l +: 4] << 27) || sh[l] !== {1'b1, 3'd0, 1'b0, kk, 3'b101, 8'd0} + (ORDER[8*l + 4 +: 4] << 27)) fail("wrong sample or channel");
        if (zero) begin silent = silent + 1; was = -1; end
        else begin seen = seen + 1; if (was >= 0 && kk != was + 1) fail("sample lost or twice"); was = kk; end
    end endtask
    real t; integer r;
    initial begin
        t = 1.0e9 / `FS;
        for (r = 0; r < 8; r = r + 1) begin
            strict = 0; mute = 1; shift = r; #(3 * t); seat_t = ~seat_t; #(4 * t); half = 0; strict = 1; silent = 0; #(4 * t);
            if (silent < 3) fail("not silent while muted");
            seen = 0; mute = 0; #(40 * t); if (seen < 37) fail("no sound");
            seat_t = ~seat_t; #(10 * t);                 // refused with the outputs open
            if (seen < 47) fail("a seat while the outputs are open");
            silent = 0; mute = 1; #(4 * t); if (silent < 2) fail("no silence");
        end
        if (bad) $display("FAILED %0d", bad); else $display("OK stereo converter lines: %0d lines at %0d Hz, order %h", `LINES, `FS, ORDER[8*`LINES-1:0]);
        $finish;
    end
endmodule
