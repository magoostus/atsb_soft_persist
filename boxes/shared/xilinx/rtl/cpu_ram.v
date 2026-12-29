// Copyright (c) 2026 Rieger Gergő and the OpenStagebox contributors
// RAM of the processor on a Spartan-3A whose block RAMs the audio of 32 inputs needs (FEW_BLOCK_RAMS): the first 6 KB in LUTs, which the 16 MHz of the processor leave time enough for, then
// 4 KB in two block RAMs, and with MORE = 1 another 2 KB in a third. For the soc.v of either firmware, in the place of its four memories of 8 bits. Only here: every other FPGA of the
// lineup has block RAM to spare.
//
// The last FRAME words, 512 at most, are the frame to send, which the transmitter reads through the second port of its block RAM: word `ta` of it on `tx_q` one cycle of `tx_clk` later. The
// processor side turns the place in that block RAM so that the frame begins at its word 0: its clock has the time for a sum, the other one has not. Who writes to the frame while it
// leaves is the business of soc.v.
module cpu_ram #(parameter MORE = 0, parameter FRAME = 256)(
    input clk, input [3:0] we, input [11:0] a, input [31:0] d, output [31:0] q,          // word address; `q` one cycle later, the word as it was before a write
    input tx_clk, input [8:0] ta, output [31:0] tx_q);

    wire [2:0] low;                      // which 512 words of the first 1,536
    wire [31:0] low_d [0:2];
    genvar r;
    generate for (r = 0; r < 3; r = r + 1) begin : part
        (* ram_style = "distributed" *) reg [7:0] m0 [0:511];
        (* ram_style = "distributed" *) reg [7:0] m1 [0:511];
        (* ram_style = "distributed" *) reg [7:0] m2 [0:511];
        (* ram_style = "distributed" *) reg [7:0] m3 [0:511];
        assign low[r] = a[11:9] == r;
        always @(posedge clk) begin
            if (low[r] && we[0]) m0[a[8:0]] <= d[7:0];
            if (low[r] && we[1]) m1[a[8:0]] <= d[15:8];
            if (low[r] && we[2]) m2[a[8:0]] <= d[23:16];
            if (low[r] && we[3]) m3[a[8:0]] <= d[31:24];
        end
        assign low_d[r] = {m3[a[8:0]], m2[a[8:0]], m1[a[8:0]], m0[a[8:0]]};
`ifdef SIM
        integer i; initial for (i = 0; i < 512; i = i + 1) begin m0[i] = 0; m1[i] = 0; m2[i] = 0; m3[i] = 0; end
`endif
    end endgenerate

    // Words 1,536 to 2,559, and those from 2,560 on.
    localparam TURN = (MORE ? 3072 : 2560) - FRAME;      // word 0 of the frame
    wire [9:0] at = a[9:0] - TURN[9:0];
    wire last = MORE != 0 && a[11:9] >= 3'd5, mid = a[11:9] >= 3'd3 && !last;
    wire [31:0] mid_q, last_q, mid_tx, last_tx;
    byte_ram #(.AW(10)) middle (.ca(clk), .we({4{mid}} & we), .a(at), .d(d), .aq(mid_q), .cb(tx_clk), .b({1'b0, ta}), .q(mid_tx));
    generate if (MORE) begin : more
        byte_ram #(.AW(9)) third (.ca(clk), .we({4{last}} & we), .a(at[8:0]), .d(d), .aq(last_q), .cb(tx_clk), .b(ta), .q(last_tx));
        assign tx_q = last_tx;
    end else begin : no_more
        assign last_q = 32'd0, last_tx = 32'd0, tx_q = mid_tx;
    end endgenerate

    reg [31:0] low_q = 0; reg mid_1 = 0, last_1 = 0;
    always @(posedge clk) begin low_q <= low[0] ? low_d[0] : low[1] ? low_d[1] : low_d[2]; mid_1 <= mid; last_1 <= last; end
    assign q = last_1 ? last_q : mid_1 ? mid_q : low_q;
endmodule
