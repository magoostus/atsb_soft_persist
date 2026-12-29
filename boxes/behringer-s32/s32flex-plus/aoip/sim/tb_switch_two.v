`timescale 1ns/1ps
// Copyright (c) 2026 Rieger Gergő and the OpenStagebox contributors
// License: PolyForm Noncommercial 1.0.0.
// Two boxes with one network on both sockets, each with A in network P and B in network S, as they are cabled for two networks. Neither has a ring at its sockets; together they are one as soon as both
// are joined. What the program does is played here (fw/s32_chain.c): a question out of each socket right before a box is joined, and one right after it.
//   - one after the other, as the times of their own make them: the second one hears its question come back through the first, and is never joined. Not one frame goes round;
//   - both in the same moment, with a stream in P: cut at the question behind it, or at the stream itself.
module tb_switch_two;
    localparam [47:0] M1 = 48'h025348782267, M2 = 48'h025348782299, SP = 48'h001DC1000001, SS = 48'h001DC1000002, ALL = {48{1'b1}}, MUSIC = 48'h01005E7F4001;
    reg clk = 0, tgl = 0; always #5 clk = ~clk; always @(posedge clk) tgl <= #1 ~tgl;
    reg [1:0] ask = 0, direct = 0; reg link = 0, nj = 0;
    wire [2:0] o [0:1], op, os; wire [5:0] od [0:1], dp, ds; wire [1:0] joined, ring, storm;
    wire pdv, sdv; wire [1:0] pd, sd, udv; wire [3:0] ud;
    talker p (clk, tgl, pdv, pd), s (clk, tgl, sdv, sd), u1 (clk, tgl, udv[0], ud[1:0]), u2 (clk, tgl, udv[1], ud[3:2]);
    genvar k;
    generate for (k = 0; k < 2; k = k + 1) begin : box
        s32_switch #(.HOLD(20000), .WINDOW(1000000)) dut (.clk(clk), .tgl(tgl), .on(1'b1), .mac(k ? M2 : M1), .link({2{link}}), .join_t(ask[k]), .alive(1'b1), .clear(1'b0), .en({3{tgl}}),
            .dv({udv[k], os[k], op[k]}), .d({ud[2*k +: 2], ds[2*k +: 2], dp[2*k +: 2]}), .direct(direct[k]), .txen(o[k]), .txd(od[k]),
            .joined(joined[k]), .shut(), .ring(ring[k]), .storm(storm[k]), .heard(), .check(), .n_lost());
    end endgenerate
    // The networks: switches that pass on whatever comes, for box 1, box 2 and a station.
    s32_switch #(.HOLD(10), .WINDOW(16), .MOST(8191), .ROUND(0)) netp (.clk(clk), .tgl(tgl), .on(1'b1), .mac(48'h020202020202), .link(2'b11), .join_t(nj), .alive(1'b1), .clear(1'b0), .en({3{tgl}}),
        .dv({pdv, link && o[1][0], link && o[0][0]}), .d({pd, od[1][1:0], od[0][1:0]}), .direct(1'b0), .txen(op), .txd(dp), .joined(), .shut(), .ring(), .storm(), .heard(), .check(), .n_lost());
    s32_switch #(.HOLD(10), .WINDOW(16), .MOST(8191), .ROUND(0)) nets (.clk(clk), .tgl(tgl), .on(1'b1), .mac(48'h020202020203), .link(2'b11), .join_t(nj), .alive(1'b1), .clear(1'b0), .en({3{tgl}}),
        .dv({sdv, link && o[1][1], link && o[0][1]}), .d({sd, od[1][3:2], od[0][3:2]}), .direct(1'b0), .txen(os), .txd(ds), .joined(), .shut(), .ring(), .storm(), .heard(), .check(), .n_lost());
    // What the station in S hears, by its type of address: the stream of P is there once when the networks are joined, and more often when it goes round.
    integer music = 0;
    wire stb, f_end; wire [11:0] at; wire [7:0] b; reg [47:0] to = 0;
    eth_rx rx (.clk(clk), .en(tgl), .dv(os[2]), .d(ds[5:4]), .sfd(), .start(), .stb(stb), .at(at), .b(b), .f_end(f_end), .f_ok(), .f_len());
    always @(posedge clk) begin if (stb && at < 6) to <= {to[39:0], b}; if (f_end && to == MUSIC) music <= music + 1; end

    integer failures = 0, n;
    task expect(input ok, input [8*70-1:0] why); if (!ok) begin failures = failures + 1; $display("FAIL: %0s at %0d us", why, $time / 1000); end endtask
    task pause(input integer us); #(us * 1000); endtask
    task cables; begin link = 0; ask = 0; pause(300); link = 1; pause(250); music = 0; end endtask
    initial begin
        pause(5); nj = 1; pause(5); cables;
        fork
            for (n = 0; n < 100; n = n + 1) p.say(MUSIC, SP, 700);
            begin
                direct[0] = 1; u1.say(ALL, M1, 60); direct[0] = 0; u1.say(ALL, M1, 60); pause(60); expect(ring == 0, "box 1 has no ring"); ask[0] = 1; pause(1); u1.say(ALL, M1, 60);
                pause(300);
                direct[1] = 1; u2.say(ALL, M2, 60); direct[1] = 0; u2.say(ALL, M2, 60); pause(60); ask[1] = 1; pause(1); u2.say(ALL, M2, 60);
            end
        join
        pause(500);
        expect(joined == 2'b01 && ring == 2'b10 && storm == 0, "the second one stays apart"); expect(music <= 100, "nothing goes round");
        cables; expect(joined == 0 && ring == 0, "from the start");
        fork
            for (n = 0; n < 100; n = n + 1) p.say(MUSIC, SP, 700);
            begin pause(1000); ask = 2'b11; pause(150); fork u1.say(ALL, M1, 60); u2.say(ALL, M2, 60); join end
        join
        pause(500); expect(joined != 2'b11 && (ring | storm) != 0, "cut"); $display("both at once: a stream of 100 frames was heard %0d times on the other side", music); expect(music < 130, "few copies");
        if (failures == 0) $display("OK two boxes: across two networks only one of them is joined");
        $finish;
    end
endmodule
