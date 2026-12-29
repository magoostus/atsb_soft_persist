// Copyright (c) 2026 Rieger Gergő and the OpenStagebox contributors
// The transmit queue for the ECP5 against the one of the SD16: frames of every length, held back at random. The wires must be the same in every cycle.
`timescale 1ns/100ps
module tb;
    reg clk = 0, cclk = 0, en = 0, send = 0, hold = 0; always #5 clk = ~clk; always #31.25 cclk = ~cclk; always @(posedge clk) en <= ~en;
    reg [31:0] mem [0:511]; integer i, n, bad = 0; reg [10:0] len = 0;
    wire [8:0] ra, rb; reg [31:0] qa = 0, qb = 0; always @(posedge clk) begin qa <= mem[ra]; qb <= mem[rb]; end
    wire ba, bb, ia, ib, ea, eb; wire [1:0] da, db; wire [15:0] na, nb;
    eth_txq_old #(.EXT(1)) a (.cclk(cclk), .we(1'b0), .waddr(9'd0), .wdata(32'd0), .send(send), .len(len), .stamp(10'd0), .busy(ba), .mt(32'd0), .mtt(1'b0),
        .clk(clk), .en(en), .hold(hold), .idle(ia), .txen(ea), .txd(da), .n_sent(na), .raddr(ra), .rdata(qa));
    eth_txq #(.EXT(1)) b (.cclk(cclk), .we(1'b0), .waddr(9'd0), .wdata(32'd0), .send(send), .len(len), .stamp(10'd0), .busy(bb), .mt(32'd0), .mtt(1'b0),
        .clk(clk), .en(en), .hold(hold), .idle(ib), .txen(eb), .txd(db), .n_sent(nb), .raddr(rb), .rdata(qb));
    always @(negedge clk) if ({ba, ia, ea, da, na} !== {bb, ib, eb, db, nb}) bad = bad + 1;
    always @(posedge clk) hold <= ($random & 63) == 0 ? ~hold : hold;
    initial begin
        for (n = 0; n < 140; n = n + 1) begin
            for (i = 0; i < 512; i = i + 1) mem[i] = $random;
            len = n < 100 ? 20 + n : 1000 + ($random & 511);
            @(negedge cclk) send = 1; @(negedge cclk) send = 0; wait (!ba); @(negedge cclk);
        end
        #2000 $display("%0d frames, %0d cycles different", na, bad);
        if (bad || na != 140) $display("FAILED"); else $display("OK transmit queue of the ECP5");
        $finish;
    end
endmodule
