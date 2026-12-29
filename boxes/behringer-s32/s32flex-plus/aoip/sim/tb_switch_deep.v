`timescale 1ns/1ps
// Copyright (c) 2026 Rieger Gergő and the OpenStagebox contributors
// License: PolyForm Noncommercial 1.0.0.
// A ring that is closed far away behind a switch with deep queues, with ROUND, TURNS, WINDOW and MOST of s32_switch.v as they are in the box. A stream of multicast audio fills half of the line, so
// in the ring the queues of that switch fill up, 512 KB for each port, and a frame needs some 40 ms to come back: longer than ROUND, and the count of equal frames never gets anywhere.
// What cuts it is the question of the program, every 100 ms (fw/s32_chain.c). It is played here at its worst: the ring is closed right behind one.
module tb_switch_deep;
    localparam [47:0] US = 48'h025348782267, STATION = 48'h001DC1000001, FAR = 48'h001DC1000002, ALL = {48{1'b1}}, MUSIC = 48'h01005E7F4001;
    localparam DEPTH = 524288, FRAMES = 8192, MUSIC_BYTES = 700, MUSIC_EVERY_NS = 112000, QUESTION_EVERY_US = 100000;
    reg clk = 0, tgl = 0; always #5 clk = ~clk; always @(posedge clk) tgl <= #1 ~tgl;

    reg ask = 0, link = 0, loop = 0, stream = 0;
    wire [2:0] o; wire [5:0] od; wire joined, ring, storm, udv; wire [1:0] ud;
    reg [1:0] ndv = 0; reg [3:0] nd = 0;
    talker unit (clk, tgl, udv, ud);
    s32_switch #(.HOLD(20000)) dut (.clk(clk), .tgl(tgl), .on(1'b1), .mac(US), .link({2{link}}), .join_t(ask), .alive(1'b1), .clear(1'b0), .en({3{tgl}}), .dv({udv, ndv}), .d({ud, nd}), .direct(1'b0),
        .txen(o), .txd(od), .joined(joined), .shut(), .ring(ring), .storm(storm), .heard(), .check(), .n_lost());

    // The outside switch: a queue towards each of our sockets, for what comes from the other one while the ring is closed, and for the stream, whose source hangs on a faster port.
    reg [7:0] mem [0:2*DEPTH-1], from [0:3*2048-1]; integer lens [0:2*FRAMES-1];       // `from`: the frame that comes in from socket A, B, and that of the stream
    integer wr [0:1], rd [0:1], used [0:1], lw [0:1], lr [0:1], frames [0:1], most = 0, passed = 0, k;
    initial for (k = 0; k < 2; k = k + 1) begin wr[k] = 0; rd[k] = 0; used[k] = 0; lw[k] = 0; lr[k] = 0; frames[k] = 0; end
    task put(input integer to, input integer source, input integer n);
        integer i;
        if (used[to] + n <= DEPTH && frames[to] < FRAMES) begin
            for (i = 0; i < n; i = i + 1) begin mem[to * DEPTH + wr[to]] = from[source * 2048 + i]; wr[to] = (wr[to] + 1) % DEPTH; end
            lens[to * FRAMES + lw[to]] = n; lw[to] = (lw[to] + 1) % FRAMES; used[to] = used[to] + n; frames[to] = frames[to] + 1;
            if (used[to] > most) most = used[to];
        end
    endtask
    genvar q;
    generate for (q = 0; q < 2; q = q + 1) begin : port
        wire stb, f_end, f_ok; wire [11:0] at, f_len; wire [7:0] b;
        eth_rx rx (.clk(clk), .en(tgl), .dv(o[q]), .d(od[2*q +: 2]), .sfd(), .start(), .stb(stb), .at(at), .b(b), .f_end(f_end), .f_ok(f_ok), .f_len(f_len));
        always @(posedge clk) begin
            if (stb) from[q * 2048 + at] = b;
            if (f_end && f_ok && loop) begin passed = passed + 1; put(1 - q, q, f_len); end
        end
        integer st = 0, n = 0, i = 0, len = 0; reg [7:0] sh = 0;
        always @(posedge clk) if (tgl) case (st)
            0: if (frames[q] != 0) begin len = lens[q * FRAMES + lr[q]]; n = 0; st = 1; end
            1: begin
                ndv[q] <= #1 1; nd[2*q +: 2] <= #1 n == 31 ? 2'b11 : 2'b01; n = n + 1;
                if (n == 32) begin st = 2; n = 0; i = 0; sh = mem[q * DEPTH + rd[q]]; end
            end
            2: begin
                nd[2*q +: 2] <= #1 sh[1:0]; sh = sh >> 2; n = n + 1;
                if (n == 4) begin n = 0; i = i + 1; rd[q] = (rd[q] + 1) % DEPTH; sh = mem[q * DEPTH + rd[q]]; if (i == len) st = 3; end
            end
            default: begin
                ndv[q] <= #1 0; nd[2*q +: 2] <= #1 0; n = n + 1;
                if (n == 48) begin st = 0; lr[q] = (lr[q] + 1) % FRAMES; used[q] = used[q] - len; frames[q] = frames[q] - 1; end
            end
        endcase
    end endgenerate

    // Frames that all differ: the stream, and one every ms from a box behind socket B, so that at B too some other frame is being watched when the ring is closed.
    integer number = 0, i, j; reg [31:0] crc; reg [111:0] head; reg [7:0] x;
    task make(input [47:0] sender, input integer n);
        begin
            number = number + 1; head = {MUSIC, sender, 16'h0800}; crc = 32'hFFFFFFFF;
            for (i = 0; i < n - 4; i = i + 1) begin
                x = i < 14 ? head[8 * (13 - i) +: 8] : i < 18 ? number >> 8 * (i - 14) : i;
                for (j = 0; j < 8; j = j + 1) crc = crc[0] ^ x[j] ? (crc >> 1) ^ 32'hEDB88320 : crc >> 1;
                from[2 * 2048 + i] = x;
            end
            for (i = 0; i < 4; i = i + 1) from[2 * 2048 + n - 4 + i] = ~crc >> 8 * i;
        end
    endtask
    integer beat = 0;
    always begin
        #(MUSIC_EVERY_NS); @(posedge clk);
        if (stream) begin
            make(STATION, MUSIC_BYTES); put(0, 2, MUSIC_BYTES); if (loop) put(1, 2, MUSIC_BYTES);
            beat = beat + 1; if (beat % 9 == 0) begin make(FAR, 200); put(1, 2, 200); end
        end
    end

    integer failures = 0, closed = 0, cut = 0, turns = 0;
    task expect(input ok, input [8*70-1:0] why); if (!ok) begin failures = failures + 1; $display("FAIL: %0s at %0d us", why, $time / 1000); end endtask
    always @(negedge joined) if (loop && cut == 0) cut = $time / 1000;
    always @(posedge clk) begin if (dut.turns[0] > turns) turns = dut.turns[0]; if (dut.turns[1] > turns) turns = dut.turns[1]; end
    initial begin
        #10000 link = 1; #300000 ask = 1; #1000 expect(joined, "joined");
        stream = 1; #5000000 unit.say(ALL, US, 60); #100000 expect(joined && !ring && !storm, "a stream without a ring");
        loop = 1; closed = $time / 1000;
        for (k = 0; k < 2 && joined; k = k + 1) begin #(QUESTION_EVERY_US * 1000) if (joined) unit.say(ALL, US, 60); end
        if (joined) #(QUESTION_EVERY_US * 1000);
        expect(!joined && ring && !storm, "cut by the question"); expect(cut - closed < 250000, "within a quarter of a second"); expect(turns < 8, "and not by equal frames");
        $display("deep queues: cut after %0d us, %0d frames went through until then, %0d KB waited outside, the same frame was seen again %0d times at most", cut - closed, passed, most / 1024, turns);
        if (failures == 0) $display("OK deep queues: a ring that holds frames back for longer than ROUND is cut by the question");
        $finish;
    end
endmodule
