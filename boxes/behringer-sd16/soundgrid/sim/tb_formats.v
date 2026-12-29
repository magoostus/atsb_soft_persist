// Copyright (c) 2026 Rieger Gergő and the OpenStagebox contributors
`timescale 1ns/1ps
// FEW_BLOCK_RAMS (rtl/audio/audio.v): the two conversions in steps at 100 MHz, beside the memories, give bit for bit what the functions f2s() and s2f() of the other boxes give: every exponent
// with both signs, every power of two and its neighbours, silence, full scale, what is no number, and 200,000 values at random. One value a cycle, as in a packet.
module tb_formats;
    reg clk = 0; always #5 clk = ~clk;
    audio dut (.c16(1'b0), .tick(1'b0), .st(32'd0), .reg_we(1'b0), .reg_re(1'b0), .reg_a(7'd0), .reg_wd(32'd0), .adc(768'd0), .spare_rd(1'b0), .trims(1'b0), .quiet(1'b0), .restart(1'b0),
               .clk(clk), .rx_en(1'b0), .rx_dv(1'b0), .rx_d(2'd0), .mac(48'd0), .rx_end(1'b0), .rx_ok(1'b0), .tx_en(1'b0), .txq_idle(1'b1));
    reg [31:0] f [0:3]; reg [23:0] s [0:3]; reg [1:0] lap [0:3]; integer i, k, wrong = 0, empty = 0; reg [31:0] r; reg [33:0] j = 0; reg [23:0] t = 0;
    initial begin
        for (k = 0; k < 4; k = k + 1) begin f[k] = 0; s[k] = 0; lap[k] = 0; end
        force dut.zq = 1'b0; force dut.jwd = j; force dut.tbq = t;
        for (i = 0; i < 201500; i = i + 1) begin
            r = {$random};
            for (k = 3; k > 0; k = k - 1) begin f[k] = f[k-1]; s[k] = s[k-1]; lap[k] = lap[k-1]; end
            lap[0] = r[1:0];
            f[0] = i < 1024 ? {i[8:0], i[9] ? 23'h7FFFFF : {23{r[5]}} & r[31:9]} : {$random};
            if (i >= 1024 && i[0]) f[0][30:23] = 8'd100 + r[4:0];        // most samples are of this size
            s[0] = i < 144 ? (24'd1 << i / 6) * (i % 6 < 3 ? 24'd1 : -24'd1) + i % 3 - 1 : {$random};
            j = {lap[0], f[0]}; t = s[0]; force dut.jwd = j; force dut.tbq = t;
            @(posedge clk) #1;
            if (i > 3) begin
                if (dut.w3d !== {!(&f[2][30:23]), lap[2], dut.f2s(f[2])}) begin wrong = wrong + 1; if (wrong < 5) $display("float %h: %h", f[2], dut.w3d); end
                if (!dut.w3d[26]) empty = empty + 1;
                if (dut.word !== dut.s2f(s[2])) begin wrong = wrong + 1; if (wrong < 5) $display("sample %h: %h, %h is right", s[2], dut.word, dut.s2f(s[2])); end
            end
        end
        if (wrong == 0 && empty > 0) $display("OK formats: 201,500 values each way as in the other boxes"); else $display("WRONG: %0d", wrong);
        $finish;
    end
endmodule
