// Copyright (c) 2026 Rieger Gergő and the OpenStagebox contributors
// Lines to stereo converters, two channels each: the outputs of the DL8 (4 lines) and one of the two kinds of the DL32 (8 lines). In place of the TDM line of adda.v or
// beside it, from the same clock and the same samples. No part of a chip is named, so it serves both FPGAs.
//
// Clocks, from the output of the PLL (aclk = 512 x Fs at every rate): MCLK 256 x Fs, BCLK 64 x Fs, LRCK Fs with equal halves. All from flip-flops.
// Frame: LRCK low is the first, left channel. LRCK and the data change with the falling edge of BCLK; the first bit, the highest, comes one BCLK after LRCK (I2S), 24 bits, then zeros.
//
// How sure: read from the original image of the DL8, simulated, not measured. Sure: the three clocks, that a frame begins with LRCK low, and that bit 0 of a half is taken by the
// second rising edge of BCLK, and that the low half is the lower channel of the two. Likely: that bit 0 is the highest one, as in every I2S converter. The original changes the data
// two cycles of its PLL clock behind the rising edge and not at the falling one: either is right for a converter that reads at the rising edge. In the image of the DL32 the
// clocks are the same, cycle for cycle; its data was not followed.
//
// Which outputs share a line is a matter of the board, and it need not be 1 and 2: the DL8 has 1 and 3 on its first one, 2 and 4 on the next. Simulated, not measured: its image writes the
// eight slots of a frame into four memories, one a line, and that was followed address by address. That slot n is output n + 1 is taken over from the SD8; on the S32 the same assumption was
// two slots off, which showed on a real box only. ORDER says it, a hexadecimal digit for each half: output from 0,
// the digit on the right being the left channel of line 0. It comes from the description of the box (STEREO_ORDER); without it 1 and 2, 3 and 4 ...
//
// Silence is the business of the audio block, as for the TDM line: its samples are zero while the outputs are closed. `mute` (normal operation withdrawn) makes the
// next frame zeros as well, whole frames only. A seat (see adda.v) puts the arrival of the samples half a frame away from the place where they are taken; only while muted.
`ifndef STEREO_ORDER
`define STEREO_ORDER FEDCBA9876543210
`endif
module stereo_out #(parameter LINES = 4, parameter [63:0] ORDER = 64'h`STEREO_ORDER)(
    input aclk,
    input c16, input [48*LINES-1:0] dac, input dac_upd,  // channel 1 in the lowest 24 bits; dac_upd: one cycle of c16, dac stands still behind it
    input seat_t, input mute,                            // each change of seat_t asks for a seat
    output reg mclk = 0, output reg bclk = 0, output reg lrck = 0, output reg [LINES-1:0] d = 0);

    reg dt = 0;                          // toggle for each new set of samples
    always @(posedge c16) if (dac_upd) dt <= ~dt;

    reg [2:0] ut = 0, st = 0;
    reg [1:0] mu = 2'b11;
    reg pend = 0;
    reg [8:0] p = 0;                     // place in the frame: channel, bit, eighth of a bit
    reg [48*LINES-1:0] held = 0;         // of the next frame
    wire arrive = ut[2] != ut[1];
    wire seat = arrive & pend & mu[1];
    wire take = p == 9'd0;
    always @(posedge aclk) begin
        ut <= {ut[1:0], dt}; st <= {st[1:0], seat_t}; mu <= {mu[0], mute};
        if (arrive) held <= dac;
        if (!mu[1] || seat) pend <= 0; else if (st[2] != st[1]) pend <= 1;
        p <= seat ? {8'h80, ~p[0]} : p + 1'b1;           // p[0] goes on, so MCLK is never cut
        mclk <= p[0]; bclk <= p[2]; lrck <= p[8];
    end

    // The two digits of ORDER stand in place: ISE, which builds the old boxes, takes no localparam in a generate block.
    genvar i;
    generate for (i = 0; i < LINES; i = i + 1) begin : line
        reg [62:0] sh = 0;               // what is still to be sent of this frame
        always @(posedge aclk) if (p[2:0] == 3'd0) begin
            d[i] <= take ? 1'b0 : sh[62];
            sh <= !take ? {sh[61:0], 1'b0} : mu[1] ? 63'd0 : {held[24*((ORDER >> (8*i)) & 15) +: 24], 8'd0,
                                                                    held[24*((ORDER >> (8*i + 4)) & 15) +: 24], 7'd0};
        end
    end endgenerate
endmodule
