// Copyright (c) 2026 S32 AoIP port contributors
// Copyright (c) 2026 Rieger Gergő and the OpenStagebox contributors
// License: PolyForm Noncommercial 1.0.0.
//
// One network on both sockets: a small Ethernet switch between socket A, socket B and the unit itself. The queues, the table of addresses and the senders are those of Eq-Libre, on whose S32 they
// ran (public issue 3 of ATSB); when the sockets are joined and what cuts them apart is new.
//
//   socket A  ==\                      Every frame is received whole, checked, and only then sent on: a damaged one goes no further. For each way (A to B, A to the
//   socket B  ===>  6 queues  ==>      unit, ...) there is a queue of 4 KB, so a slow way never holds up another one; a frame that finds no room is lost and counted.
//   the unit  ==/                      Two queues lead to each sender, which takes them in turns.
//
// Where a frame goes: to our address only to us, to a group to everybody, to the address of a unit that has been heard only to its socket, to an unknown one to both sockets. Addresses are kept
// in a table of 512 places, found by a hash; who moves to the other socket is found again with its first frame, and a cable that comes or goes empties the table.
//
// A RING. Both sockets in one network would send every group frame round for ever, and stop everybody there. So the sockets are apart until the program joins them, and that is refused while
//   - one of them has no cable, or a cable came or went less than HOLD cycles ago;
//   - `ring`: since then a frame from our own address has come in at a socket. The program sends some while they are apart, out of both sockets (`direct` for the one that is closed), and goes on
//     when they are joined;
//   - `storm`: since then, while they were joined, the same frame has come in at a socket TURNS times again, never more than ROUND cycles after the time before. Watched is one frame at a time
//     of those that go on to everybody, groups with multicast audio and frames to an address that nobody has been heard with, by its FCS: in a ring any of them comes back, some 10,000 times a
//     second. If it does not come back within ROUND, the next one is watched. Who really says the same thing again and again, such as a light desk that sends the same levels 44 times a second,
//     is slower than that; TURNS + 1 equal frames in one burst are taken for a ring;
//   - `storm` too: more than MOST group frames have come in at a socket within WINDOW cycles, without those of multicast audio. It stands behind the others, for what they do not see, and far above
//     what a network has by itself: 48,000 a second, which only frames of less than 232 bytes can reach on such a line at all.
// Each of these also parts them at once, and so does a program that has stood still (`alive`), or wants them apart. Nothing here joins them again: `join` has to rise anew, and `ring` and `storm`
// stay until a cable has come or gone, or `clear` changes.
//
// While they are apart with a cable in each, the unit talks to one of them and the other one is closed (`shut`): it is listened to for the two dangers and for `heard`, and only `direct` frames
// leave there. B is closed; but a cable that comes to A when B has been in use for longer closes A, so that nothing stops. With one cable the unit has that socket, whichever it is.
//
// clk = 100 MHz, one dibit every other cycle, 100 Mbit/s everywhere. Streams that come in are {dv, d} with an `en` of their own. Those that go out change in cycles with `tgl`.
module s32_switch #(parameter HOLD = 200000000, WINDOW = 8388608, MOST = 4096, ROUND = 1048575, TURNS = 8)(
    input clk, input tgl, input on, input [47:0] mac,    // `mac`: first byte highest. It and `on` stand still while the PHYs run
    input [1:0] link, input join_t, input alive, input clear,    // from any clock. `join_t`: a level, whose rise joins; `clear`: every change
    input [2:0] en, input [2:0] dv, input [5:0] d,       // from A, B and the unit
    input direct,                                        // with a frame of the unit: for the closed socket alone
    output [2:0] txen, output [5:0] txd,                 // to A, B and the unit
    output reg joined = 0, output reg shut = 1,          // `shut`: B, else A, is the closed one while they are apart
    output reg ring = 0, output reg storm = 0,
    output reg [1:0] heard = 0,                          // somebody else has spoken at A, B since a cable came or went: a switch that holds a new port back for half a minute lets nothing through
    output [63:0] check,                                 // of B and A: as register 0x78 has it (R_RXCHECK, hal.h), of the pads themselves
    output reg [15:0] n_lost = 0);

    localparam A = 0, B = 1, U = 2;

    // ---------------------------------------------------------------- what the program and the cables say
    reg [1:0] l1 = 0, l2 = 0, l3 = 0; reg [2:0] j = 0, c = 0; reg [1:0] al = 0;
    always @(posedge clk) begin l1 <= link & {2{on}}; l2 <= l1; l3 <= l2; j <= {j[1:0], join_t}; c <= {c[1:0], clear}; al <= {al[0], alive}; end
    wire away = l3 != l2, both = l2 == 2'b11, fresh = away || c[2] != c[1];
    reg [27:0] held = HOLD;              // cycles until the sockets may be joined
    reg rings = 0, storms = 0;           // one cycle: found
    always @(posedge clk) begin
        if (!on || fresh) held <= HOLD; else if (held != 0) held <= held - 1'b1;
        if (!on || fresh) begin ring <= 0; storm <= 0; end
        else begin if (rings && both) ring <= 1; if (storms && both) storm <= 1; end
        if (!on || fresh || !both || !j[1] || !al[1] || rings || storms) joined <= 0;
        else if (j[1] && !j[2] && held == 0 && !ring && !storm) joined <= 1;
        if (!on) shut <= 1;
        else if (away && both) shut <= !(l3 == 2'b10 && held == 0);
        else if (joined && (rings || storms)) shut <= 1;
    end
    // The sockets that the unit talks to.
    wire [1:0] open = !both ? l2 : joined ? 2'b11 : shut ? 2'b01 : 2'b10;

    // ---------------------------------------------------------------- the frames come in
    wire [2:0] start, stb, f_end, f_ok; wire [35:0] at, f_len; wire [23:0] b;
    reg [95:0] head [0:2];               // both addresses, the first byte highest
    reg [31:0] tail [0:2];               // the last four bytes, which at the end of a frame are its FCS
    reg [2:0] asks = 0;                  // a whole frame waits for its decision
    reg [2:0] done = 0;                  // one cycle: decided
    reg alone = 0;                       // the frame of the unit is a `direct` one
    genvar p, q;
    generate for (p = 0; p < 3; p = p + 1) begin : in
        eth_rx rx (.clk(clk), .en(en[p]), .dv(dv[p] && on), .d(d[2*p +: 2]), .sfd(), .start(start[p]), .stb(stb[p]), .at(at[12*p +: 12]), .b(b[8*p +: 8]),
            .f_end(f_end[p]), .f_ok(f_ok[p]), .f_len(f_len[12*p +: 12]));
        always @(posedge clk) begin
            if (stb[p] && at[12*p +: 12] < 12) head[p] <= {head[p][87:0], b[8*p +: 8]};
            if (stb[p]) tail[p] <= {tail[p][23:0], b[8*p +: 8]};
            if (f_end[p]) asks[p] <= f_ok[p] && f_len[12*p +: 12] >= 64 && f_len[12*p +: 12] <= 1530;
            else if (done[p]) asks[p] <= 0;
        end
    end
    // Whether the sockets hear at all, for the choice of the sampling instant: as rx_front.v counts it.
    for (p = 0; p < 2; p = p + 1) begin : pads
        reg [15:0] good = 0; reg [7:0] bad = 0, starts = 0; reg [4:0] idle = 0;
        always @(posedge clk) begin
            if (f_end[p]) begin if (f_ok[p]) good <= good + 1'b1; else bad <= bad + 1'b1; end
            if (en[p]) begin
                if (dv[p]) idle <= 0; else if (!idle[4]) idle <= idle + 1'b1;
                if (dv[p] && idle[4]) starts <= starts + 1'b1;
            end
        end
        assign check[32*p +: 32] = {starts, bad, good};
    end endgenerate
    always @(posedge clk) if (start[U]) alone <= direct;

    // ---------------------------------------------------------------- where to: some 10 cycles for a frame, and the next one of a port is 600 away
    // A place in the table: {generation, socket, address}. Another generation is an empty place: there are 65,535 of them, so none comes back while anybody remembers it.
    reg [64:0] table_m [0:511];
    integer i;
    initial for (i = 0; i < 512; i = i + 1) table_m[i] = 0;
    function [8:0] hash(input [47:0] m); hash = m[8:0] ^ m[17:9] ^ m[26:18] ^ m[35:27] ^ m[44:36] ^ {6'd0, m[47:45]}; endfunction
    reg [15:0] age = 1;
    reg [3:0] s = 0; reg [1:0] who = 0; reg [47:0] to = 0, from = 0; reg [8:0] ta = 0; reg [64:0] tq = 0, place = 0; reg twe = 0;
    reg known = 0, side = 0, ours = 0, own = 0;
    reg busy = 0, quiet = 0, bridge = 0; // group frames: not multicast audio; of the switches among themselves; of those the ones that no switch passes on
    reg [2:0] way = 0;                   // to A, B, the unit
    reg [23:0] window = 0; reg [12:0] groups [0:1];      // group frames of each socket in this window
    initial begin groups[0] = 0; groups[1] = 0; end
    // The frame that is watched at each socket: its FCS, the cycles until it is given up, 0 for none, and how often it has come again.
    reg [31:0] watched [0:1]; reg [19:0] waits [0:1]; reg [3:0] turns [0:1]; reg [31:0] fcs = 0; reg same = 0;
    initial begin watched[0] = 0; watched[1] = 0; waits[0] = 0; waits[1] = 0; turns[0] = 0; turns[1] = 0; end
    wire outside = who != U;
    always @(posedge clk) begin
        tq <= table_m[ta]; place <= tq;
        if (twe) table_m[ta] <= {age, who[0], from};
        twe <= 0; done <= 0; rings <= 0; storms <= 0;
        for (i = 0; i < 2; i = i + 1) if (fresh || !joined) waits[i] <= 0; else if (waits[i] != 0) waits[i] <= waits[i] - 1'b1;
        if (window == WINDOW - 1 || fresh) begin window <= 0; groups[0] <= 0; groups[1] <= 0; end else window <= window + 1'b1;
        case (s)
            0: if (|(asks & ~done)) begin
                who <= asks[A] && !done[A] ? A : asks[B] && !done[B] ? B : U;
                s <= 1;
            end
            1: begin {to, from} <= head[who]; fcs <= tail[who]; s <= 2; end
            2: begin
                ta <= hash(to); ours <= to == mac; own <= from == mac;
                bridge <= to[47:4] == 44'h0180C200000 && to[3:0] != 0;                       // 802.1D: pause, link aggregation, LLDP ... of the next neighbour alone
                quiet <= to[47:4] == 44'h0180C200000 || to[47:4] == 44'h01000CCCCCC;         // spanning tree, and what other makers have in its place
                busy <= to[40] && to[47:16] != 32'h01005E7F && to[47:16] != 32'h01005E45;    // 239.255.x.y and 239.69.x.y
                s <= 3;
            end
            3: begin same <= fcs == watched[who[0]]; s <= 4; end               // `tq`, then `place` are being read
            4: s <= 5;
            5: begin known <= place[64:49] == age && place[47:0] == to; side <= place[48]; s <= 6; end
            6: begin
                if (bridge) way <= 3'b000;
                else if (to[40]) way <= 3'b111;                          // a group, or everybody
                else if (ours) way <= 3'b100;
                else way <= known ? (side ? 3'b010 : 3'b001) : 3'b011;
                if (outside && own) rings <= 1;
                if (outside && busy) begin
                    if (groups[who[0]] == MOST) storms <= 1; else groups[who[0]] <= groups[who[0]] + 1'b1;
                end
                if (outside && joined && !own && (to[40] || !known) && !ours && !bridge) begin
                    if (waits[who[0]] == 0) begin watched[who[0]] <= fcs; turns[who[0]] <= 0; waits[who[0]] <= ROUND; end
                    else if (same) begin
                        waits[who[0]] <= ROUND; turns[who[0]] <= turns[who[0]] + 1'b1;
                        if (turns[who[0]] == TURNS - 1) storms <= 1;
                    end
                end
                if (outside && !own && !quiet) heard[who[0]] <= 1;
                ta <= hash(from);
                s <= 7;
            end
            7: begin                     // behind `rings` and `storms`, so that the frame that shows the danger goes nowhere
                way[1:0] <= way[1:0] & open;
                way[who] <= 0;           // never back
                if (outside) begin
                    if (own || !open[who[0]]) way <= 0;
                    else if (!joined || rings || storms) way[1:0] <= 0;
                end else if (alone) way <= both && !joined ? {1'b0, shut, !shut} : 3'b000;
                twe <= outside && !from[40] && !own && open[who[0]];
                done[who] <= 1;
                s <= 8;
            end
            default: s <= 0;             // the queues take `way` with `done`; the table is written
        endcase
        if (fresh || !on) heard <= 0;
        if (fresh || (joined && (rings || storms))) age <= age == 16'hffff ? 16'd1 : age + 1'b1;
    end

    // ---------------------------------------------------------------- the queues, and a sender for each way out
    wire [5:0] lost;
    generate for (q = 0; q < 3; q = q + 1) begin : out
        // The two that can send there: for A the socket B and the unit, for B the socket A and the unit, for the unit both sockets.
        localparam P0 = q == A ? B : A, P1 = q == U ? B : U;
        wire [1:0] has, over; wire [15:0] byt; reg [1:0] next = 0; wire pick;
        reg [1:0] st = 0; reg [5:0] n = 0; reg [7:0] sh = 0; reg fin = 0, turn = 0, src = 0; reg en1 = 0; reg [1:0] d1 = 0;
        // Apart, nothing of the other socket leaves any more, but for a frame that is on the wire already.
        s32_switch_queue f0 (.clk(clk), .drop(q != U && !joined && !(st != 0 && !src)), .start(start[P0]), .stb(stb[P0]), .b(b[8*P0 +: 8]), .f_len(f_len[12*P0 +: 12]), .take(done[P0] && way[q]),
            .lost(lost[2*q]), .has(has[0]), .next(next[0]), .q(byt[7:0]), .last(over[0]));
        s32_switch_queue f1 (.clk(clk), .drop(1'b0), .start(start[P1]), .stb(stb[P1]), .b(b[8*P1 +: 8]), .f_len(f_len[12*P1 +: 12]), .take(done[P1] && way[q]),
            .lost(lost[2*q + 1]), .has(has[1]), .next(next[1]), .q(byt[15:8]), .last(over[1]));
        // Preamble, the bytes as they came, with their FCS, and a gap of 12 bytes. All steps are taken in cycles with `tgl`.
        assign pick = has[0] && !(turn && has[1]) ? 1'b0 : 1'b1;
        always @(posedge clk) begin
            next <= 0;
            if (tgl) case (st)
                0: begin
                    en1 <= 0; d1 <= 0; n <= 0;
                    if (|has && (q == U || joined || has[1])) begin src <= joined || q == U ? pick : 1'b1; turn <= ~pick; st <= 1; end
                end
                1: begin
                    en1 <= 1; d1 <= n == 31 ? 2'b11 : 2'b01; n <= n + 1'b1;
                    if (n == 31) begin st <= 2; n <= 0; sh <= src ? byt[15:8] : byt[7:0]; fin <= over[src]; next[src] <= 1; end
                end
                2: begin
                    d1 <= sh[1:0]; sh <= sh >> 2; n[1:0] <= n[1:0] + 1'b1;
                    if (n[1:0] == 3) begin
                        if (fin) begin st <= 3; n <= 0; end
                        else begin sh <= src ? byt[15:8] : byt[7:0]; fin <= over[src]; next[src] <= 1; end
                    end
                end
                3: begin en1 <= 0; d1 <= 0; n <= n + 1'b1; if (n == 48) st <= 0; end
            endcase
        end
        assign txen[q] = en1; assign txd[2*q +: 2] = d1;
    end endgenerate
    always @(posedge clk) n_lost <= n_lost + lost[0] + lost[1] + lost[2] + lost[3] + lost[4] + lost[5];
endmodule

// One way through the switch: 4 KB of bytes, and the lengths of up to 31 whole frames. A frame is written as it comes; it counts with `take`, long after its last byte and long before the
// next `start`, and else the next one is written over it. `drop`: what waits is forgotten. By Eq-Libre.
module s32_switch_queue(
    input clk, input drop, input start, input stb, input [7:0] b, input [11:0] f_len, input take, output reg lost = 0,
    output has, input next, output [7:0] q, output last);        // `q`: the first byte that has not gone, `last`: it is the last one of its frame. Both stand 4 cycles after `next`
    reg [7:0] mem [0:4095];
    (* ram_style = "distributed" *) reg [10:0] lens [0:31];
    integer i;
`ifndef SYNTHESIS
    initial begin for (i = 0; i < 4096; i = i + 1) mem[i] = 0; for (i = 0; i < 32; i = i + 1) lens[i] = 0; end
`endif
    reg [12:0] base = 0, w = 0, r = 0;   // one bit more than the memory, to tell full from empty
    reg [5:0] wp = 0, rp = 0;
    reg full = 0;                        // no room for the frame that comes in
    reg [7:0] rd = 0; reg [10:0] left = 0; reg fresh = 1;
    wire [12:0] fill = w - r;
    always @(posedge clk) begin
        lost <= 0;
        if (start) begin w <= base; full <= wp - rp >= 6'd31; end
        else if (stb) begin
            if (fill >= 13'd4095) full <= 1;
            else if (!full) begin mem[w[11:0]] <= b; w <= w + 1'b1; end
        end
        if (take) begin
            if (full) lost <= 1;
            else begin lens[wp[4:0]] <= f_len[10:0]; base <= base + f_len; wp <= wp + 1'b1; end
        end
        rd <= mem[r[11:0]];
        if (fresh) begin if (has) begin left <= lens[rp[4:0]]; fresh <= 0; end end
        else if (next) begin
            r <= r + 1'b1; left <= left - 1'b1;
            if (left == 1) begin rp <= rp + 1'b1; fresh <= 1; end
        end
        if (drop) begin r <= base; rp <= wp; fresh <= 1; end
    end
    assign has = wp != rp;
    assign q = rd;
    assign last = left == 1;
endmodule
