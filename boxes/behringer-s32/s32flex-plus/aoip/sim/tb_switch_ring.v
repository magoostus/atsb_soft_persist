`timescale 1ns/1ps
// Copyright (c) 2026 Rieger Gergő and the OpenStagebox contributors
// License: PolyForm Noncommercial 1.0.0.
// When s32_switch.v joins its sockets, and what cuts them apart, in networks that behave: `net` is a switch as anybody has one, which passes on whatever comes, with a station of its own. Our socket A
// hangs on it. Our socket B hangs on its other port too, which is a ring, or on a station alone. Nothing here stops a frame that goes round but the switch that is tested.
//
// What is counted: the group frames that go from one of our sockets to the other one (`passed`). HOLD is 0.2 ms here, MOST 64 in a WINDOW of 1 ms, so that it can be reached,
// and a frame counts as going round when it comes back within 3 ms, a third of the time in the box, so that this ends today.
module talker(input clk, input tgl, output reg dv = 0, output reg [1:0] d = 0);
    // Says a frame of `n` bytes, 60 at least, without a fault. Returns when it is out and 12 bytes have passed. Each has a number in it and so another FCS, unless `again`: then that of the one before.
    reg again = 0; reg [31:0] number = 0;
    integer i, k; reg [31:0] crc; reg [7:0] x; reg [111:0] head;
    task dibit(input v, input [1:0] y); begin @(posedge clk); while (!tgl) @(posedge clk); #1 dv = v; d = y; end endtask
    task say(input [47:0] to, input [47:0] from, input integer n);
        begin
            if (!again) number = number + 1;
            head = {to, from, 16'h88B5}; crc = 32'hFFFFFFFF;
            for (i = 0; i < 31; i = i + 1) dibit(1, 2'b01);
            dibit(1, 2'b11);
            for (i = 0; i < n; i = i + 1) begin
                x = i < 14 ? head[8 * (13 - i) +: 8] : i < 18 ? number >> 8 * (i - 14) : i;
                for (k = 0; k < 8; k = k + 1) crc = crc[0] ^ x[k] ? (crc >> 1) ^ 32'hEDB88320 : crc >> 1;
                for (k = 0; k < 4; k = k + 1) dibit(1, x >> 2 * k);
            end
            for (i = 0; i < 16; i = i + 1) dibit(1, ~crc >> 2 * i);
            for (i = 0; i < 48; i = i + 1) dibit(0, 0);
        end
    endtask
endmodule

module tb_switch_ring;
    localparam [47:0] US = 48'h025348782267, STATION = 48'h001DC1000001, FAR = 48'h001DC1000002, ALL = {48{1'b1}}, PTP = 48'h01005E000181, MUSIC = 48'h01005E7F4001, NOBODY = 48'h001DC1000099, TREE = 48'h0180C2000000;
    localparam HOLD = 20000;
    reg clk = 0, tgl = 0; always #5 clk = ~clk; always @(posedge clk) tgl <= #1 ~tgl;

    reg on = 1, ask = 0, alive = 1, clear = 0, direct = 0; reg [1:0] link = 0; reg loop = 1, net_join = 0;
    wire [2:0] o, no; wire [5:0] od, nod; wire joined, shut, ring, storm; wire [1:0] heard;
    wire sdv, fdv, udv; wire [1:0] sd, fd, ud;
    talker station (clk, tgl, sdv, sd), far (clk, tgl, fdv, fd), unit (clk, tgl, udv, ud);
    // Our sockets hear the network, or the far station at B, as far as their cables are in.
    wire [2:0] dv = {udv, link[1] && (loop ? no[1] : fdv), link[0] && no[0]}; wire [5:0] d = {ud, loop ? nod[3:2] : fd, nod[1:0]};
    s32_switch #(.HOLD(HOLD), .WINDOW(100000), .MOST(64), .ROUND(300000)) dut (.clk(clk), .tgl(tgl), .on(on), .mac(US), .link(link), .join_t(ask), .alive(alive), .clear(clear), .en({3{tgl}}), .dv(dv), .d(d), .direct(direct),
        .txen(o), .txd(od), .joined(joined), .shut(shut), .ring(ring), .storm(storm), .heard(heard), .check(), .n_lost());
    s32_switch #(.HOLD(10), .WINDOW(16), .MOST(8191), .ROUND(0)) net (.clk(clk), .tgl(tgl), .on(1'b1), .mac(48'h020202020202), .link(2'b11), .join_t(net_join), .alive(1'b1), .clear(1'b0), .en({3{tgl}}),
        .dv({sdv, loop && link[1] && o[1], link[0] && o[0]}), .d({sd, od[3:2], od[1:0]}), .direct(1'b0), .txen(no), .txd(nod), .joined(), .shut(), .ring(), .storm(), .heard(), .check(), .n_lost());

    // Frames that leave our sockets, by their sender: those of others have been passed on. And what the unit hears.
    integer passed = 0, of_us [0:1], to_us = 0, all_before = 0;
    initial begin of_us[0] = 0; of_us[1] = 0; end
    genvar q;
    generate for (q = 0; q < 3; q = q + 1) begin : seen
        wire stb, start, f_end, f_ok; wire [11:0] at; wire [7:0] b; reg [95:0] h = 0;
        eth_rx rx (.clk(clk), .en(tgl), .dv(o[q]), .d(od[2*q +: 2]), .sfd(), .start(start), .stb(stb), .at(at), .b(b), .f_end(f_end), .f_ok(f_ok), .f_len());
        always @(posedge clk) begin
            if (stb && at < 12) h <= {h[87:0], b};
            if (f_end) begin
                if (!f_ok) fail("a frame that leaves is damaged");
                if (q == 2) to_us <= to_us + 1;
                else if (h[47:0] == US) of_us[q] <= of_us[q] + 1; else passed <= passed + 1;
            end
        end
    end endgenerate

    integer failures = 0, n, was, cut = 0;
    always @(posedge storm) cut = $time / 1000;
    task fail(input [8*90-1:0] why); begin failures = failures + 1; $display("FAIL: %0s at %0d us", why, $time / 1000); end endtask
    task expect(input ok, input [8*90-1:0] why); if (!ok) fail(why); endtask
    task forget; begin repeat (4) @(posedge clk); passed = 0; of_us[0] = 0; of_us[1] = 0; to_us = 0; end endtask
    task pause(input integer us); #(us * 1000); endtask
    // Asks to be joined again and says whether it was done.
    task join_now; begin ask = 0; pause(1); ask = 1; pause(1); end endtask
    // The cables: with the time to take notice.
    task cables(input [1:0] l); begin link = l; pause(1); end endtask
    // The question of the program to both sockets.
    task question; begin direct = 1; unit.say(ALL, US, 60); direct = 0; unit.say(ALL, US, 60); pause(60); end endtask

    // The two sides apart, joined, everything before forgotten.
    task whole; begin loop = 0; ask = 0; pause(200); clear = ~clear; pause(250); ask = 1; pause(1); expect(joined, "joined"); end endtask
    // The ring is closed and somebody says one frame.
    task ends_by_itself(input [47:0] to, input integer n, input [8*20-1:0] what);
        begin
            loop = 1; pause(20); forget; station.say(to, STATION, n); pause(1500);
            expect(storm && !joined && !ring && passed == 16, "8 copies each way, and the one that shows the danger goes nowhere"); $display("%0s: %0d copies went from one socket to the other before it was cut off", what, passed);
            was = passed; pause(500); expect(passed == was, "quiet"); was = to_us; pause(200); expect(to_us == was, "nothing goes round behind it either");
        end
    endtask

    initial begin
        pause(5); net_join = 1; pause(5);
        // Both cables in one network, from the start: nothing of others goes from one socket to the other, not one frame, whatever the program asks for before the question is answered.
        link = 2'b11; pause(1);
        expect(!joined && shut, "apart, B closed");
        ask = 1; pause(5); expect(!joined, "too early");
        for (n = 0; n < 5; n = n + 1) station.say(ALL, STATION, 60);
        pause(100); expect(passed == 0 && to_us == 5 && of_us[1] == 0, "each group frame reaches the unit once, and goes no further");
        expect(heard == 2'b11, "somebody was heard at both");
        question; expect(ring && of_us[0] == 1 && of_us[1] == 1, "a ring");
        pause(400); join_now; expect(!joined, "never joined in a ring");
        for (n = 0; n < 200; n = n + 1) begin station.say(n & 1 ? ALL : PTP, STATION, 60); if (n % 20 == 0) join_now; end
        pause(100); expect(passed == 0 && !joined, "and not later, asked ten times, with traffic");
        unit.say(STATION, US, 100); pause(50); expect(of_us[0] == 2, "the unit goes on over A");
        // A is pulled: no ring any more, the unit has B. A comes back: the one that was there stays, and A is the closed one.
        forget; cables(2'b10); expect(!ring && !joined, "forgotten");
        station.say(ALL, STATION, 60); unit.say(ALL, US, 60); pause(50); expect(to_us == 1 && of_us[1] == 1 && of_us[0] == 0, "the unit over B alone");
        pause(300); cables(2'b11); expect(!joined && !shut, "A came later and is closed");
        forget; station.say(ALL, STATION, 60); unit.say(ALL, US, 60); pause(50); expect(to_us == 1 && of_us[1] == 1 && passed == 0, "B goes on"); expect(ring, "and the ring is seen again");
        pause(300); join_now; expect(!joined, "A stays closed");

        // Two sides that are apart: joined after HOLD, and everything passes.
        cables(2'b00); loop = 0; link = 2'b11; pause(1); expect(shut && !joined, "both at once: B is closed");
        // What switches say among themselves, and a frame from our own address, are nobody that was heard, neither at A nor at B, the closed one.
        station.say(TREE, STATION, 60); far.say(TREE, FAR, 60); far.say(48'h01000CCCCCCD, FAR, 60); pause(50); expect(heard == 0, "spanning tree is nobody");
        far.say(ALL, US, 60); pause(50); expect(ring && heard == 0, "our own frame is nobody"); clear = ~clear; pause(1); expect(!ring, "forgotten");
        forget; station.say(ALL, STATION, 60); far.say(ALL, FAR, 60); question; expect(!ring && passed == 0 && heard == 2'b11 && of_us[0] == 1 && of_us[1] == 1 && to_us == 1, "asked, and no ring");
        join_now; expect(!joined, "not before HOLD"); ask = 0; pause(250); ask = 1; pause(1); expect(joined, "joined");
        forget; station.say(ALL, STATION, 60); far.say(PTP, FAR, 60); far.say(STATION, FAR, 300); unit.say(ALL, US, 60); pause(100);
        expect(passed == 3 && to_us == 2 && of_us[0] == 1 && of_us[1] == 1, "everybody reaches everybody");
        // As much multicast audio as fits is no storm, and 40 other group frames at once are none.
        for (n = 0; n < 200; n = n + 1) far.say(MUSIC, FAR, 60);
        for (n = 0; n < 40; n = n + 1) far.say(PTP, FAR, 60);
        pause(100); expect(joined && !storm && passed == 243, "no storm");
        // The ring is closed far away while they are joined, no cable of ours moves. Nobody speaks: nothing goes round. The next question comes back, and it is over before it was heard twice.
        loop = 1; pause(50); expect(joined, "nobody has spoken"); forget;
        unit.say(ALL, US, 60); pause(100); expect(ring && !joined && shut && passed == 0, "a frame of ours has come back");
        was = passed; for (n = 0; n < 20; n = n + 1) station.say(ALL, STATION, 60); pause(100); expect(passed == was, "apart for good"); pause(300); join_now; expect(!joined, "no other try");
        // The choice made again, with the ring gone.
        loop = 0; clear = ~clear; pause(2); expect(!ring, "forgotten"); join_now; expect(!joined, "HOLD again"); ask = 0; pause(250); ask = 1; pause(1); expect(joined, "joined");
        // The same ring, and it is somebody else who speaks first: the frame goes round, in both directions, until it was seen again 8 times at one socket, then the line is quiet. Whatever it is,
        // multicast audio and a frame to an address that nobody has too, and in the middle of a stream.
        ends_by_itself(ALL, 60, "a broadcast");
        pause(300); join_now; expect(!joined, "no other try");
        whole; ends_by_itself(MUSIC, 200, "multicast audio");
        whole; ends_by_itself(NOBODY, 200, "a frame to nobody");
        whole; for (n = 0; n < 60; n = n + 1) begin
            if (n == 20) begin loop = 1; forget; was = $time / 1000; end
            station.say(MUSIC, STATION, 700);
        end
        pause(8000); expect(storm && !joined && passed <= 500, "cut in a stream");
        $display("in a stream of half the line, 700 bytes each: cut after %0d us, %0d frames went through until then, copies among them", cut - was, passed);
        // No ring: the same frame 9 times, but slower than anything that goes round; and 8 times at once. Then more different ones than MOST: the count stands behind all that.
        whole; far.say(PTP, FAR, 60); far.again = 1; for (n = 0; n < 9; n = n + 1) begin pause(3100); far.say(PTP, FAR, 60); end
        expect(joined && !storm, "said again more slowly: no ring");
        pause(3100); for (n = 0; n < 8; n = n + 1) far.say(PTP, FAR, 60); far.again = 0; pause(50); expect(joined && !storm, "8 equal ones: no ring");
        pause(3100); for (n = 0; n < 60; n = n + 1) far.say(PTP, FAR, 60); pause(50); expect(joined && !storm, "less than MOST");
        for (n = 0; n < 140; n = n + 1) far.say(ALL, FAR, 60); pause(50); expect(!joined && storm, "more than MOST");
        // A cable is moved out of the ring: apart, looked at, joined.
        cables(2'b01); loop = 0; pause(20); cables(2'b11); expect(!storm && !joined, "from the start"); ask = 0; pause(250); ask = 1; pause(1); expect(joined, "joined");
        // The program stands still: apart, and only it can join them again.
        forget; alive = 0; pause(1); expect(!joined, "nobody at home"); far.say(ALL, FAR, 60); pause(50); expect(passed == 0, "nothing is passed on");
        alive = 1; pause(300); expect(!joined, "not by itself"); join_now; expect(joined, "asked for again");
        // Cut off in the middle of a frame that waits in the switch: that one may be on the wire, none behind it.
        forget; for (n = 0; n < 4; n = n + 1) far.say(PTP, FAR, 1000); ask = 0; was = passed; pause(400); expect(passed <= was + 1 && passed <= 4, "what waited is forgotten");
        // Two networks: the switch is off, whatever comes.
        ask = 1; pause(1); on = 0; pause(5); forget; station.say(ALL, STATION, 60); far.say(ALL, FAR, 60); unit.say(ALL, US, 60); pause(100);
        expect(passed == 0 && to_us == 0 && of_us[0] == 0 && of_us[1] == 0 && !joined, "off");
        if (failures == 0) $display("OK ring: never a group frame passed on in a ring that is there from the start; closed later it is cut at our first frame, or when any frame has come back 8 times");
        $finish;
    end
endmodule
