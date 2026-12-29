// Copyright (c) 2026 Rieger Gergő and the OpenStagebox contributors
// adda_s32.v: the mute begins and ends at each of the 512 PLL cycles of a frame, for long, and for less than a frame; and the frame gets another place while it lasts (`seat_t`). A converter that finds the frame from FSYNC and BCLK alone must take every word whole or as 0: one cut
// behind its sign bit would be a sample at full scale. FS_CELLS, FS_EARLY and CFG from the command line, as the boxes have them; BY_RATE=1 mutes by the double rate (DAC_SINGLE).
`timescale 1ns/1ps
module tb_adda_mute;
    parameter FS_CELLS = 1, FS_EARLY = 1, BY_RATE = 0;
    parameter [7:0] CFG = 8'h0B;
    reg aclk = 0, c16 = 0; always #20.345 aclk = ~aclk; always #31.25 c16 = ~c16;
    reg [383:0] dac = 0; reg upd = 0, off = 1, seat = 0;
    wire bclk, fs, d0, d1;
    adda #(.FS_CELLS(FS_CELLS), .FS_EARLY(FS_EARLY)) dut (.aclk(aclk), .dbl(BY_RATE && off), .cfg(CFG), .mclk(), .bclk(bclk), .fs(fs), .dout(d0), .dout1(d1),
        .din(1'b0), .din1(1'b0), .din2(1'b0), .din3(1'b0), .c16(c16), .hold(1'b0), .dac(dac), .dac_upd(upd), .seat_t(seat), .mute(!BY_RATE && off));

    // Each output has its own constant; the small negative ones are the worst: nearly every cut of them is loud.
    reg [23:0] fed [0:15];
    integer i;
    initial begin
        fed[0] = -1; fed[1] = -300; fed[2] = 300; fed[3] = -8000; fed[4] = 1; fed[5] = -70000; fed[6] = 4000000; fed[7] = -2;
        fed[8] = -300; fed[9] = -1; fed[10] = -5; fed[11] = 77; fed[12] = -123456; fed[13] = -300; fed[14] = 8388607; fed[15] = -17;
        for (i = 0; i < 16; i = i + 1) dac[24 * i +: 24] = fed[i];
    end
    integer c = 0; always @(posedge c16) begin c <= c == 332 ? 0 : c + 1; upd <= c == 0; end

    // The converter: every word that is complete after FSYNC has risen counts, also in a frame that a new place has made shorter. With CFG[3] channel 1 begins one bit after FSYNC, else with it.
    reg fs_was = 0; integer frames = 0, at = 0, cut = 0, whole = 0, silent = 0;
    reg [23:0] line0 = 0, line1 = 0;
    task take(input [23:0] word, input [23:0] right);
        if (word === right) whole = whole + 1;
        else if (word === 24'd0) silent = silent + 1;
        else begin cut = cut + 1; if (cut < 9) $display("%0t: the converter takes %0d, neither %0d nor 0", $time, $signed(word), $signed(right)); end
    endtask
    always @(posedge bclk) begin
        if (fs && !fs_was) begin frames = frames + 1; at = CFG[3] ? -1 : 0; end else at = at + 1;
        line0 = {line0[22:0], d0}; line1 = {line1[22:0], d1}; fs_was = fs;
        if (frames > 5 && at >= 0 && at < 256 && at % 32 == 23) begin take(line0, fed[at / 32]); take(line1, fed[8 + at / 32]); end
    end

    // `off` becomes `value` at place `k` of a frame.
    task change(input integer k, input value);
        begin @(posedge fs) repeat (k) @(posedge aclk); #3 off = value; end
    endtask
    integer k, w, short;
    initial begin
        #100000 off = 0; #200000;
        for (k = 0; k < 1024; k = k + 1) begin           // begins and ends in turns, each at every place
            change(k >> 1, !(k & 1));
            #122000;                                     // and whole frames until the next one
        end
        // Silence for less than a frame up to nearly two, then sound for so long, at every fifth place, another one of the five for each.
        for (w = 0; w < 16; w = w + 1) begin
            case (w & 7) 0: short = 1; 1: short = 2; 2: short = 9; 3: short = 100; 4: short = 256; 5: short = 511; 6: short = 513; default: short = 900; endcase
            off = w >= 8; #100000;
            for (k = w % 5; k < 512; k = k + 5) begin
                change(k, w < 8); repeat (short) @(posedge aclk); #3 off = w >= 8;
                #45000;
            end
        end
        // The frame moves while it is silent, as the program asks for it: long after the mute has begun, long before it ends.
        for (k = 0; k < 512; k = k + 5) begin
            change(k, 1'b1); #300000; @(posedge c16) seat = ~seat; #200000;
            change(511 - k, 1'b0); #150000;
        end
        // Both kinds were there, thousands of frames of each.
        if (cut || whole < 16 * 1000 || silent < 16 * 1000) begin $display("FAIL: %0d words cut, %0d whole, %0d silent", cut, whole, silent); $finish; end
        $display("OK mute of the lines of 8 channels: %0d words whole, %0d silent, none cut (FS_CELLS=%0d FS_EARLY=%0d CFG=%h BY_RATE=%0d)", whole, silent, FS_CELLS, FS_EARLY, CFG, BY_RATE);
        $finish;
    end
endmodule
