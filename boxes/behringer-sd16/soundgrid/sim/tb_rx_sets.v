// Copyright (c) 2026 Rieger Gergő and the OpenStagebox contributors
`timescale 1ns/1ps
// Bench of what is received (rtl/audio/audio.v) through the two receive sets, with the real eth_rxq: SAFETY, the fault was a full-scale spike at a patch.
//  - every sample of a packet goes to the output and the date that its own configuration gives it, once, and nothing else is ever written into the jitter buffer: neither the
//    check sequence, for a map with one channel more than the packet, nor a packet of one configuration through the map of the other;
//  - for every way in which a PHY can end a frame: CRS_DV high to the last dibit, or toggling over the last nibbles, as RMII allows; one that ends too early or too late has no right
//    check sequence, and nothing of it is written;
//  - a set that is closed and written again, at any moment of a packet of it;
//  - a set that is closed while the stream of a packet of it is looked for and the other set is open with another map, in steps of 2.5 ns, both ways round;
//  - a patch as the program makes it (fw/audio.c), with a channel added in front of one that plays, while packets of both configurations come: the two outputs that play do not move.
// -DWIDE_AUDIO, -DFEW_BLOCK_RAMS: the block of these boxes.
`ifdef WIDE_AUDIO
 `define NPL 128
 `define NOUT 16
 `define MAPW(s, pos, valid, o) {20'b0, o[3], s, pos[4:0], valid, o[2:0]}
 `define SIZE(lg) (32'h5555 | {12'b0, lg, 18'b0})
`else
 `define NPL 64
 `define NOUT 12
 `define MAPW(s, pos, valid, o) {21'b0, o[3], s, pos[3:0], valid, o[2:0]}
 `define SIZE(lg) (32'h55 | {20'b0, lg, 10'b0})
`endif
`ifdef FEW_BLOCK_RAMS
 `define JE dut.w3e
 `define JX dut.w3x
 `define JA dut.w3a
 `define JD {8'd0, dut.w3d[23:0]}
 `define STORED(f) {8'd0, f2s(f)}
`else
 `define JE dut.jwe
 `define JX dut.jwx
 `define JA dut.jwa
 `define JD dut.jwd[31:0]
 `define STORED(f) f
`endif
module tb_rx_sets;
    reg c16 = 0; always #31.25 c16 = ~c16;
    reg clk = 0; always #5 clk = ~clk;
    reg en = 0; always @(posedge clk) en <= ~en;
    reg [8:0] div = 0; reg tick = 0; reg [31:0] st = 1000;
    always @(posedge c16) begin tick <= 0; if (div == 166) begin div <= 0; tick <= 1; st <= st + 1; end else div <= div + 1; end
    // The wire: dibits that wait, {CRS_DV, two bits}
    reg [2:0] q [0:65535]; reg [15:0] qh = 0, qt = 0; reg dv = 0; reg [1:0] rxd = 0;
    always @(posedge clk) if (en) begin if (qh != qt) begin {dv, rxd} <= q[qh]; qh <= qh + 1'b1; end else begin dv <= 0; rxd <= 0; end end
    reg we = 0, re = 0; reg [6:0] ra = 0; reg [31:0] wd = 0; wire [31:0] rd;
    wire [191:0] dac; wire f_end, f_ok;
    localparam [47:0] MAC = 48'h010038445302;
    eth_rxq #(.LW(8)) rxq (.clk(clk), .en(en), .dv(dv), .d(rxd), .mac(MAC), .n_good(), .n_bad(), .n_lost(),
        .f_end(f_end), .f_ok(f_ok), .cclk(c16), .st(st), .avail(), .len(), .ts(), .raddr(9'd0), .rdata(), .pop(1'b0));
`ifdef WIDE_AUDIO
    audio dut (.reg_a(ra), .adc(768'd0),
`else
    audio dut (.reg_a(ra[4:0]), .adc(384'd0),
`endif
        .c16(c16), .tick(tick), .st(st), .reg_we(we), .reg_re(re), .reg_wd(wd), .reg_rd(rd), .dac(dac), .aes(), .aes_rate(), .busy(), .trims(1'b1), .quiet(1'b0), .restart(1'b0),
        .clk(clk), .rx_en(en), .rx_dv(dv), .rx_d(rxd), .mac(MAC), .rx_end(f_end), .rx_ok(f_ok),
        .tx_en(en), .txq_idle(1'b1), .tx_hold(), .txen(), .txd(), .mtx(), .mtt(), .spare_rd(1'b0), .spare());
    task wr(input [6:0] a, input [31:0] d); begin @(posedge c16); #1 we = 1; ra = a; wd = d; @(posedge c16); #1 we = 0; end endtask
    task rdr(input [6:0] a, output [31:0] v); begin @(posedge c16); #1 re = 1; ra = a; @(posedge c16); #1 re = 0; v = rd; end endtask

    integer errors = 0;
    task wrong(input [60*8-1:0] what); begin errors = errors + 1; if (errors < 12) $display("ERROR at %0t: %0s", $time, what); end endtask
    function [23:0] f2s(input [31:0] f);                 // as in audio.v
        reg [7:0] sh; reg [23:0] v;
        begin sh = 8'd127 - f[30:23]; v = f[30:23] >= 8'd127 ? 24'h7FFFFF : sh > 8'd23 ? 24'h0 : {1'b1, f[22:0]} >> sh; f2s = f[31] ? -v : v; end
    endfunction
    // Sample of a channel: says its channel and its date. Or steady: -0.25 for output 2, +0.25 for the others
    reg steady = 0;
    function [31:0] sample(input integer ch, input [31:0] date);
        sample = {ch[0], 4'hF, ch[4:1], ~ch[4:1] | 4'h8, date[8:0], 10'h155} & 32'hBFFFFFFF | 32'h3C000000;
    endfunction

    // What may be written: for each output and each of 256 dates the sample, whether it is due, and whether it must come
    reg [31:0] due [0:4095]; reg may [0:4095], must [0:4095]; integer left = 0, seen = 0, i;
    initial for (i = 0; i < 4096; i = i + 1) begin may[i] = 0; must[i] = 0; end
    always @(posedge clk) if (`JE || `JX) begin
        i = {`JX, `JA};
        seen = seen + 1;
        if (!may[i]) begin
            wrong("written for an output or a date that no packet has");
            if (errors < 12) $display("      output %0d, slot %0d: %h", i / 256 + 1, i % 256, `JD);
        end else if (`JD !== `STORED(due[i])) wrong("another sample than that of the packet");
        if (must[i]) left = left - 1;
        may[i] = 0; must[i] = 0;
    end

    // A configuration: its token, the number of the stream, its packet size, and the output of each of its channels, -1 for none
    reg [31:0] c_token [0:7]; reg [6:0] c_num [0:7]; reg [1:0] c_lg [0:7]; integer c_out [0:511];
    task to_outputs(input integer c, input integer from, input integer n, input integer first);              // channels from, from + 1, ... to n outputs, from `first` on
        integer k; for (k = 0; k < 64; k = k + 1) c_out[64 * c + k] = k >= from && k < from + n ? (k - from + first) % `NOUT : -1;
    endtask
    task write_set(input set, input integer c);          // as fw/audio.c: chosen, so closed; sizes, streams, map, token
        integer k; reg [3:0] o; reg [6:0] p; reg [1:0] s;
        begin
            wr(30, set); wr(18, `SIZE(c_lg[c]));
            wr(4, 0); wr(5, {1'b1, c_num[c], 24'hccbbaa}); wr(6, 0); wr(7, 0);
            for (k = 0; k < `NPL; k = k + 1) begin
                p = k; o = 0;
`ifdef WIDE_AUDIO
                s = p[6:5]; p = p[4:0];
`else
                s = p[5:4]; p = p[3:0];
`endif
                if (s == 1 && c_out[64 * c + p] >= 0) begin o = c_out[64 * c + p]; wr(12, `MAPW(s, p, 1'b1, o)); end
                else wr(12, `MAPW(s, p, 1'b0, o));
            end
            wr(3, c_token[c]);
        end
    endtask

    // A packet into the queue; does not wait for it. ending: 0 to 9: CRS_DV low on the first dibit of the last nibbles, as many; 11 to 19: so many
    // dibits more behind the last one; 21 to 29: so many dibits missing. sure: 0 a packet that may be dropped as a whole.
    reg [7:0] fb [0:2047]; reg [31:0] fcs;
    function [31:0] crc8(input [31:0] c, input [7:0] b);
        integer n; reg [31:0] x;
        begin x = c ^ {24'b0, b}; for (n = 0; n < 8; n = n + 1) x = x[0] ? (x >> 1) ^ 32'hEDB88320 : x >> 1; crc8 = x; end
    endfunction
    task dibit(input v, input [1:0] b); begin q[qt] = {v, b}; qt = qt + 1'b1; end endtask
    task packet(input integer c, input [31:0] date, input integer nch, input integer ending, input sure);
        integer n, k, s, fl, fpp, nd; reg [31:0] crc, v;
        begin
            fpp = 8 << c_lg[c];
            for (n = 0; n < 48; n = n + 1) fb[n] = 0;
            {fb[0], fb[1], fb[2], fb[3], fb[4], fb[5]} = 48'h025344380001; {fb[6], fb[7], fb[8], fb[9], fb[10], fb[11]} = 48'h001cd1aabbcc;
            fb[12] = 8'h89; fb[13] = 8'h08; fb[14] = 8'h01; fb[15] = 8'h05; fb[16] = 8'h03; fb[18] = 8'h01; fb[19] = 8'h10; fb[20] = 8'h01; fb[22] = 8'h01;
            {fb[31], fb[30], fb[29], fb[28]} = c_token[c]; {fb[43], fb[42], fb[41], fb[40]} = date; fb[44] = fpp; fb[46] = c_num[c];
            fl = 48;
            for (k = 0; k < nch; k = k + 1) for (s = 0; s < fpp; s = s + 1) begin
                v = steady ? {c_out[64 * c + k] == 1, 31'h3E800000} : sample(k, date + s); {fb[fl+3], fb[fl+2], fb[fl+1], fb[fl]} = v; fl = fl + 4;
                n = 256 * c_out[64 * c + k] + ((date + s) & 255);
                if (ending < 10 && n >= 0) begin
                    if (may[n] && must[n]) wrong("the packet before has not arrived whole");
                    due[n] = v; may[n] = 1; must[n] = sure; left = left + sure;
                end
            end
            while (fl < 60) begin fb[fl] = 0; fl = fl + 1; end
            crc = 32'hFFFFFFFF; for (n = 0; n < fl; n = n + 1) crc = crc8(crc, fb[n]); crc = ~crc; fcs = crc;
            {fb[fl+3], fb[fl+2], fb[fl+1], fb[fl]} = crc; fl = fl + 4;
            for (n = 0; n < 31; n = n + 1) dibit(1, 2'b01);
            dibit(1, 2'b11);
            nd = 4 * fl;
            for (n = 0; n < nd - (ending > 20 ? ending - 20 : 0); n = n + 1)
                dibit(!(ending < 10 && n % 2 == 0 && (nd - 1 - n) / 2 < ending), fb[n / 4] >> 2 * (n % 4));
            if (ending > 10 && ending < 20) for (n = 10; n < ending; n = n + 1) dibit(1, 2'b10);
            for (n = 0; n < 48; n = n + 1) dibit(0, 0);
        end
    endtask
    task arrived; begin while (qh != qt) @(posedge clk); repeat (600) @(posedge clk); if (left != 0) begin wrong("samples of a packet did not arrive"); left = 0; end end endtask
    task forget; integer n; for (n = 0; n < 4096; n = n + 1) begin may[n] = 0; must[n] = 0; end endtask

    // The two outputs that play through a patch, and the loudest value of all
    wire signed [23:0] o1 = dac[23:0], o2 = dac[47:24]; reg watch = 0; integer moved = 0, loud = 0, k8; reg signed [23:0] ok8;
    always @(posedge c16) if (tick && watch) begin
        if (o1 !== 24'sh200000 || o2 !== -24'sh200000) moved = moved + 1;
        for (k8 = 0; k8 < 8; k8 = k8 + 1) begin ok8 = dac[24*k8 +: 24]; if ((ok8 < 0 ? -ok8 : ok8) > loud) loud = ok8 < 0 ? -ok8 : ok8; end
    end

    event next; always @(next) write_set(1, 5);         // beside the packets
    integer n, e, t, c, nch, top, fpp, before; reg [31:0] d, g0, g1, v;
    task at(input [31:0] date); while ($signed(st - date) < 0) @(posedge tick); endtask
    initial begin
        for (n = 0; n < 8; n = n + 1) begin c_token[n] = 32'hA1A10000 + n * 32'h11110001; c_num[n] = 7 + n; c_lg[n] = 1; to_outputs(n, 0, 4, n); end
        #2000 wr(2, 32'd100); wr(0, 1);
        repeat (300) @(posedge tick);                    // every slot has been emptied once, as on the board

        // 1. Every size and every ending, with one channel fewer than the map, as many, one more. The map begins at the first channel, then ends at the last one that the block or a frame takes.
        for (n = 0; n < 6; n = n + 1) begin
            wr(30, ~n[0]);                               // one set at a time here: both would have one token
            c_lg[0] = n % 3; fpp = 8 << n % 3; top = 1466 / (4 * fpp);
`ifdef WIDE_AUDIO
            if (top > 32) top = 32;
`else
            if (top > 16) top = 16;
`endif
            if (n > 2) to_outputs(0, top - 4, 4, 0); else begin top = top < `NOUT ? top : `NOUT; to_outputs(0, 0, top, 0); end
            write_set(n[0], 0);
            for (e = 0; e < 30; e = e + 1) if (e != 10 && e != 20) for (nch = top - 1; nch <= top + 1; nch = nch + 1) if (48 + 4 * nch * fpp <= 1514) begin
                @(posedge tick); packet(0, st - fpp, nch, e, 1); arrived; at(st + fpp);
            end
            to_outputs(0, 0, 4, 0); write_set(n[0], 0);
            for (nch = 1; nch < 4; nch = nch + 1) for (e = 0; e < 4; e = e + 1) begin @(posedge tick); packet(0, st - fpp, nch, e, 1); arrived; at(st + fpp); end
        end
        if (seen < 20000) wrong("hardly anything arrived");
        $display("endings of a frame: %0d samples in their places, %0d errors", seen, errors); $fflush;

        // 2. Both sets open, packets of both in turn; the next configuration is written while they come. Another packet size, stream number and map each time.
        write_set(0, 1);
        for (c = 2; c < 8; c = c + 1) begin
            c_lg[c] = c % 3; to_outputs(c, 0, 4, 3 * c); fpp = 8 << c_lg[c-1];
            fork
                write_set(~c & 1, c);
                for (n = 0; n < 6; n = n + 1) begin @(posedge tick); packet(c - 1, st - fpp, 3, n % 3, 1); arrived; end
            join
            for (n = 0; n < 6; n = n + 1) begin
                at(st + 34); packet(c - 1, st - 32, 4, n % 3, 1); arrived;
                at(st + 34); packet(c, st - 32, 3, n % 3, 1); arrived;
            end
        end
        $display("two configurations at once: %0d errors", errors); $fflush;

        // 3. A set closed at every moment of a packet of it, written again at once with another map and opened with the same token: what comes is of the packet and its own map, or nothing.
        // Then the set works as before.
        c_token[3] = c_token[2]; c_num[3] = c_num[2]; c_lg[2] = 1; c_lg[3] = 1; to_outputs(2, 0, 4, 0); to_outputs(3, 0, 4, 6); wr(30, 1);
        for (t = 0; t < 160; t = t + 1) begin
            write_set(0, 2); at(st + 34);
            @(posedge tick); packet(2, st - 16, 4, t % 3, 0);
            #(t < 100 ? t * 252 : 25000 + (t - 100) * 20);                    // 316 bytes of 80 ns; then the end, the check and the copy, in fine steps
            write_set(0, 3); while (qh != qt) @(posedge clk); repeat (400) @(posedge clk);
            forget; at(st + 34); packet(3, st - 16, 3, t % 3, 1); arrived;
        end
        $display("a set closed during a packet: %0d errors", errors); $fflush;

        // 4. The same with the other set open, around byte 46 of the packet, where its stream is looked for: 25 places of the packet 20 ns apart and 8 of the write 62.5 ns apart are every 2.5 ns.
        // Every packet is dropped, because its set closes before its end. Some must have found their stream before and some not, or the steps have missed the place.
        to_outputs(6, 0, 4, 0); to_outputs(7, 0, 4, 6); c_lg[6] = 1; c_lg[7] = 1;
        for (c = 0; c < 2; c = c + 1) begin
            wr(30, c); write_set(~c & 1, 6); top = 0;    // open all the time, and never sent to
            for (n = 0; n < 25; n = n + 1) for (t = 0; t < 8; t = t + 1) begin
                write_set(c, 7); @(posedge tick); before = seen;
                #(n * 20) packet(7, st - 16, 4, 0, 0);
                #(4200 + t * 62.5) wr(30, c); while (qh != qt) @(posedge clk); repeat (600) @(posedge clk);
                if (seen != before) wrong("a packet was played although its set had been closed");
                if (dut.found) top = top + 1;
                forget;
            end
            $display("set %0d closed while a stream is looked for in it, the other one open: %0d packets of 200 had found it, %0d errors", c, top, errors); $fflush;
            if (top == 0 || top == 200) wrong("the set was not closed while the stream was looked for");
        end

        // 5. The patch: outputs 1 and 2 play, output 6 comes in front of 2. The next set is written while the old one plays, its first packets come beside the last ones, and the old set
        // is closed 9 packets later (fw/audio.c).
        steady = 1; to_outputs(4, 0, 2, 0); to_outputs(5, 0, 1, 0); c_out[64 * 5 + 1] = 5; c_out[64 * 5 + 2] = 1; c_num[5] = c_num[4]; c_lg[4] = 1; c_lg[5] = 1;
        for (e = 0; e < 3; e = e + 1) begin
            wr(30, 1); write_set(0, 4); at((st | 15) + 100); d = st & ~32'd15;
            for (n = 0; n < 60; n = n + 1) begin
                at(d + 16 + (n % 3) * 4);
                if (n == 20) begin watch = 1; moved = 0; loud = 0; rdr(2, g0); rdr(5, v); end
                if (n == 38) -> next;
                packet(n < 40 ? 4 : 5, d, n < 40 ? 2 : 3, e, 1);
                if (n == 48) wr(30, 0);
                d = d + 16;
            end
            watch = 0; arrived; rdr(2, g1); rdr(5, v);
            $display("a patch, ending %0d: outputs 1 and 2 moved %0d times, loudest value %0d, gaps %0d, packets lost %0d", e, moved, loud, g1 - g0, v[15:0]); $fflush;
            if (moved != 0 || loud > 32'h200000 || g1 != g0 || v != 0) wrong("the sound of outputs that go on playing changed at a patch");
            repeat (300) @(posedge tick); forget;
        end
        if (errors == 0) $display("OK receive sets: every sample in its place, nothing else, %0d in all", seen); else $display("FAILED: %0d errors", errors);
        $finish;
    end
endmodule
