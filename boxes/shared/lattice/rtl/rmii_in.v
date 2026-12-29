// Copyright (c) 2026 Norman Alié and the OpenStagebox contributors
// SD16 port: Rieger Gergő
// RMII inputs of one Ethernet port on an ECP5: in place of base/sd16/rtl/eth/rmii_in.v, with the same ports, instants and phases, which are explained there.
//
// IDDRX1F gives both edges on the next rising edge. For the falling edge that is what the original has after its next flip-flop, so phases 1 and 3 are the same to the cycle.
// The rising edge comes 10 ns later than there: `en` is turned for phases 0 and 2, so that they still take the instant that their number means, and the data is 10 ns later.
// ../sim/rmii_in_tb.v compares the two files.
module rmii_in #(parameter [1:0] PHASE = 1)(
    input clk, input tgl, input [3:0] pad, input [1:0] phase,
    output reg en = 0, output reg [2:0] s = 0, output [3:0] raw);
    wire [3:0] qp, qn;
    reg [3:0] rp = 0, rn = 0, sn = 0;
    genvar i;
    generate for (i = 0; i < 4; i = i + 1) begin : ddr
        IDDRX1F d0 (.SCLK(clk), .RST(1'b0), .D(pad[i]), .Q0(qp[i]), .Q1(qn[i]));
    end endgenerate
    always @(negedge clk) sn <= qn;
    always @(posedge clk) begin rp <= qp; rn <= sn; end
    assign raw = rp;

    reg [1:0] ph1 = PHASE, ph = PHASE;
    always @(posedge clk) begin
        ph1 <= phase; ph <= ph1;
        en <= (ph[1] ^ !ph[0]) ? ~tgl : tgl;
        s <= ph[0] ? rn[2:0] : rp[2:0];
    end
endmodule
