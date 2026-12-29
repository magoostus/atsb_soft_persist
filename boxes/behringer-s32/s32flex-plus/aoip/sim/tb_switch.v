`timescale 1ns/1ps
// Copyright (c) 2026 S32 AoIP port contributors
// License: PolyForm Noncommercial 1.0.0.
// The switch between the sockets alone, joined, with random traffic from files at its three sides (rmii_player) and what leaves (rmii_writer). s32_switch_test.py makes and checks them. By Eq-Libre;
// what joins the sockets and what cuts them apart is in tb_switch_ring.v.
module tb_switch;
    reg clk = 0, tgl = 0; always #5 clk = ~clk; always @(posedge clk) tgl <= #1 ~tgl;
    wire [2:0] dv, over, txen; wire [5:0] d, txd; wire joined, ring, storm; wire [15:0] lost; reg join_t = 0;
    rmii_player #(.FILE("a.hex")) a (.clk(clk), .en(tgl), .dv(dv[0]), .d(d[1:0]), .sfd(), .over(over[0]));
    rmii_player #(.FILE("b.hex")) b (.clk(clk), .en(tgl), .dv(dv[1]), .d(d[3:2]), .sfd(), .over(over[1]));
    rmii_player #(.FILE("u.hex")) u (.clk(clk), .en(tgl), .dv(dv[2]), .d(d[5:4]), .sfd(), .over(over[2]));
    s32_switch #(.HOLD(1000)) dut (.clk(clk), .tgl(tgl), .on(1'b1), .mac(48'h025348782267), .link(2'b11), .join_t(join_t), .alive(1'b1), .clear(1'b0), .en({3{tgl}}), .dv(dv), .d(d), .direct(1'b0),
        .txen(txen), .txd(txd), .joined(joined), .shut(), .ring(ring), .storm(storm), .heard(), .check(), .n_lost(lost));
    rmii_writer #(.FILE("to_a.txt")) wa (.clk(clk), .en(tgl), .on(1'b1), .txen(txen[0]), .txd(txd[1:0]));
    rmii_writer #(.FILE("to_b.txt")) wb (.clk(clk), .en(tgl), .on(1'b1), .txen(txen[1]), .txd(txd[3:2]));
    rmii_writer #(.FILE("to_u.txt")) wu (.clk(clk), .en(tgl), .on(1'b1), .txen(txen[2]), .txd(txd[5:4]));
    always @(joined or ring or storm) $display("joined %b ring %b storm %b at %0d", joined, ring, storm, $time / 10);
    initial begin #15000 join_t = 1; wait (&over); #2000000; $display("lost %0d", lost); $finish; end
endmodule
