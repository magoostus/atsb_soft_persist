// Copyright (c) 2026 Rieger Gergő and the OpenStagebox contributors
// One box twice at the same signals: `dut_s`, the module `board` of the sources, and `dut_n`, the same module as the finished netlist. Every output pad is compared after each of its changes, and
// every register that the netlist still has, under each of its names in the sources, at each edge of the 16 MHz clock. The first difference is written with its time and name, and ends the run.
//
// Around the FPGA: the crystal, the audio PLL as a free 24.576 MHz clock, the original controller on its register bus, converters that send noise, a PHY with a link on port A (MDIO address 0) and
// one without on B (1 and 3), and a computer at port A, which learns the address of the box from the box itself: so nothing here belongs to one image. What the bench needs of the circuit
// stands in pads.vh, which side_by_side.py writes for each build: the instances, the names of the pads, the registers, and how the clock of the program is moved.
//
// The two circuits hear the answers to the pads of `dut_s`. As long as nothing differs these are the answers to `dut_n` too.
// Time flies: the program waits for seconds. WARP milliseconds are added to its counter every 62.5 us, in both circuits at the same instant, and the reset of the PHYs, 42 ms, is cut short.
// No two clocks have an edge at the same instant: which of two registers would be first is no question for a simulation.
`timescale 1ns/1ps
`ifndef WARP
`define WARP 500
`endif
module tb;
    reg clk16 = 0, pll_out = 0;
    initial begin #200 forever #31.25 clk16 = ~clk16; end
    initial begin #200.002 forever #20.345 pll_out = ~pll_out; end
    reg sck = 0, mosi = 0, s0 = 1, s1 = 1;
    reg a_dv = 0; reg [1:0] a_rxd = 0;
    reg [31:0] noise = 32'h1D872B41;                     // to the converter lines, and what else only listens
    wire a_clk, a_txen, b_txen, mdc, bit_clock; wire [1:0] a_txd, b_txd;
    wire miso_s, miso_n, mdio_s, mdio_n;
    // The pull resistors, down at MISO and up at MDIO. Behind every falling edge of the 16 MHz clock they pull the other way for 2 ps, between all edges that take the lines: a circuit that drives the
    // level of the resistor and one that lets the pad go look the same otherwise.
    reg turned = 0, turning = 0;
    assign (weak0, weak1) miso_s = turned, miso_n = turned, mdio_s = !turned, mdio_n = !turned;
    always @(negedge clk16) begin #0.002 turning = 1; #0.001 turned = 1; #0.002 turned = 0; #0.002 turning = 0; end
    integer steps = 0, pad_changes = 0, frames_out = 0, bad = 0, sound = 0; reg over = 0;
    reg [40*8-1:0] reached = "start";
    reg [8*80-1:0] still_file; initial if (!$value$plusargs("still=%s", still_file)) still_file = "still.txt";
    `include "pads.vh"

    // ---------------------------------------------------------------- the comparison
    always @(out_s or out_n) begin
        #0.001 if (!turning) begin pad_changes = pad_changes + 1; high = high | out_s; low = low | ~out_s; end
        if (out_s !== out_n && !over) begin pads_differ(out_s, out_n); verdict; end
    end
    reg [31:0] asked = 32'hFFFFFFFF;
    always @(clk16) begin
        #0.001 if (!over) begin registers; if (bad != 0) verdict; end
        if (address !== asked) begin asked = address; steps = steps + 1; end
    end
    task differs(input [80*8-1:0] what, input [1023:0] s, input [1023:0] n);
        begin if (bad < 20) $display("DIFFERENT at %0.3f ns: %0s: sources %0h, netlist %0h", $realtime, what, s, n); bad = bad + 1; end
    endtask
    task verdict;
        begin
            over = 1; what_moved;
            $display("%0s at %0.3f ms: %0d addresses of the processor, %0d changes of pads, %0d registers with %0d bits at each edge of 16 MHz, %0d frames sent, reached: %0s",
                bad != 0 ? "DIFFERENT" : "SAME", $realtime / 1e6, steps, pad_changes, REGISTERS, REGISTER_BITS, frames_out, reached);
            $finish;
        end
    endtask
    task reach(input [40*8-1:0] what); begin reached = what; $display("%0.3f ms: %0s", $realtime / 1e6, what); $fflush; end endtask
    real last_a = 0; integer a_edges = 0;                // 50 MHz to the PHY, whatever the numbers of the PLL say
    always @(posedge a_clk) begin
        if (a_edges > 2 && ($realtime - last_a < 19.99 || $realtime - last_a > 20.01) && !over) begin $display("STOP: the clock of the PHY has a period of %0.3f ns, not 20", $realtime - last_a); over = 1; $finish; end
        last_a = $realtime; a_edges = a_edges + 1;
    end

    // ---------------------------------------------------------------- the original controller: 33 bits a frame, first the address with its flag, then the value
    reg [31:0] got; integer k;
    task fr(input f, input [31:0] v); reg [32:0] x; begin x = {f, v}; s0 = 0; #400; for (k = 32; k >= 0; k = k - 1) begin mosi = x[k]; #190 sck = 1; if (k < 32) got[k] = miso_s; #190 sck = 0; end #200 s0 = 1; #400; end endtask
    task wr(input [31:0] a, input [31:0] v); begin fr(1, a); fr(0, v); end endtask
    task rd(input [31:0] a); begin fr(1, a | 32'h80000000); fr(0, 0); end endtask
    task peri(input [2:0] who); begin wr(32'h0B, who); s1 = 0; #400; for (k = 15; k >= 0; k = k - 1) begin mosi = 16'hA5C3 >> k; #190 sck = 1; #190 sck = 0; end #200 s1 = 1; #400; end endtask
    integer i, turn = 0; reg [479:0] msg; reg [31:0] r0e;
    initial begin
        if (!$value$plusargs("r0e=%h", r0e)) r0e = 32'hFA000001;
        #60000.1 rd(32'h10); $display("%0.3f ms: version %h", $realtime / 1e6, got);
        rd(32'h0F); $display("%0.3f ms: status %h", $realtime / 1e6, got);
        reach("the program waits for the controller");
        #140000 wr(32'h0E, 32'h0); wr(32'h0E, r0e);
        for (i = 0; i < 4; i = i + 1) peri(i);
        reach("first words of the controller");
        forever begin
            #230000 rd(32'h43002); turn = turn + 1;
            if (got[0] === 1'b1) begin
                for (i = 0; i < 15; i = i + 1) begin rd(32'h42000 + i); msg = {msg[447:0], got}; end
                $display("%0.3f ms: message to the controller %h", $realtime / 1e6, msg); wr(32'h43002, 32'h1);
            end
            if (turn % 4 == 0) rd(32'h0F);
        end
    end

    // ---------------------------------------------------------------- MDIO: register 1 has the link, 31 (LAN8720A) and 30 (KSZ8081) speed and duplex, every other one gives its number
    reg mo = 1, moe = 0; assign mdio_s = moe ? mo : 1'bz, mdio_n = moe ? mo : 1'bz;
    reg [31:0] pre = 0; reg [5:0] mn = 0; reg [13:0] mh = 0; reg [15:0] mv = 0; reg act = 0;
    wire [13:0] hn = {mh[12:0], mdio_s};
    always @(posedge mdc)
        if (!act) begin
            pre <= {pre[30:0], mdio_s}; moe <= 0;
            if (&pre && !mdio_s) begin act <= 1; mn <= 1; mh <= 0; end
        end else begin
            mn <= mn + 1'b1; mh <= hn;
            if (mn == 13) begin
                if (hn[12:10] != 3'b110 || (hn[9:5] != 0 && hn[9:5] != 1 && hn[9:5] != 3)) begin act <= 0; pre <= 0; end
                case (hn[4:0]) 1: mv <= hn[9:5] == 0 ? 16'h782D : 16'h7809; 31: mv <= 16'h1058; 30: mv <= 16'h0006; default: mv <= {11'd0, hn[4:0]}; endcase
            end
            if (mn == 14) begin moe <= #20 1; mo <= #20 0; end
            if (mn >= 15 && mn < 31) begin mo <= #20 mv[15]; mv <= mv << 1; end
            if (mn == 31) begin moe <= #20 0; act <= 0; pre <= 0; end
        end

    always @(negedge bit_clock) #3 noise = {noise[30:0], noise[31] ^ noise[21] ^ noise[1] ^ noise[0]};

    // ---------------------------------------------------------------- the computer at port A. The PHY changes its lines 21 ns after the rising edge of its clock
    reg [7:0] to [0:2047]; integer fl = 0, fi, fk; reg [31:0] crc; reg [7:0] fb;
    function automatic [31:0] crc8(input [31:0] c, input [7:0] b); integer j; reg [31:0] r; begin r = c ^ b; for (j = 0; j < 8; j = j + 1) r = r[0] ? (r >> 1) ^ 32'hEDB88320 : r >> 1; crc8 = r; end endfunction
    task dibit(input v, input [1:0] x); begin @(posedge a_clk); a_dv <= #21 v; a_rxd <= #21 x; end endtask
    task out(input [7:0] x); for (fk = 0; fk < 4; fk = fk + 1) dibit(1, x >> (2 * fk)); endtask
    task put(input integer n, input [127:0] v); integer q; for (q = n - 1; q >= 0; q = q - 1) begin to[fl] = v >> (8 * q); fl = fl + 1; end endtask
    task play;
        begin
            while (fl < 60) put(1, 0);
            for (fi = 0; fi < 7; fi = fi + 1) out(8'h55);
            out(8'hD5); crc = 32'hFFFFFFFF;
            for (fi = 0; fi < fl; fi = fi + 1) begin out(to[fi]); crc = crc8(crc, to[fi]); end
            crc = ~crc;
            for (fi = 0; fi < 4; fi = fi + 1) begin fb = crc >> (8 * fi); out(fb); end
            for (fi = 0; fi < 48; fi = fi + 1) dibit(0, 0);
        end
    endtask
    reg [47:0] box_mac = 0; reg [31:0] box_ip = 0;       // learnt in whole_frame
    localparam [47:0] OURS = 48'h020000000001;
    wire [31:0] our_ip = {box_ip[31:8], box_ip[7:0] == 8'd1 ? 8'd2 : 8'd1};
    task ask_arp; begin fl = 0; put(6, 48'hFFFFFFFFFFFF); put(6, OURS); put(10, 80'h08060001080006040001); put(6, OURS); put(4, our_ip); put(6, 0); put(4, box_ip); play; end endtask
    function [15:0] sum20(input [159:0] h); integer q; reg [31:0] s; begin s = 0; for (q = 0; q < 10; q = q + 1) s = s + h[16 * q +: 16]; s = s[15:0] + s[31:16]; s = s[15:0] + s[31:16]; sum20 = ~s[15:0]; end endfunction
    task ask_echo;                       // 32 bytes of data, 00 to 1f
        integer q; reg [31:0] s;
        begin
            fl = 0; put(6, box_mac); put(6, OURS); put(2, 16'h0800);
            put(10, 80'h4500003C123400004001); put(2, sum20({80'h4500003C123400004001, 16'h0, our_ip, box_ip})); put(4, our_ip); put(4, box_ip);
            s = 32'h0800 + 32'h1234 + 32'h0001; for (q = 0; q < 32; q = q + 2) s = s + {q[7:0], q[7:0] + 8'd1};
            s = s[15:0] + s[31:16]; put(2, 16'h0800); put(2, ~s[15:0]); put(4, 32'h12340001);
            for (q = 0; q < 32; q = q + 1) put(1, q); play;
        end
    endtask

    // What leaves at a port: taken on the rising edge of the RMII clock, in the middle between two changes.
    reg [7:0] m [0:2047]; integer len = 0; reg [7:0] b = 0; reg [1:0] n = 0; reg body = 0, was = 0;
    reg arp_back = 0, echo_back = 0, speaks = 0; integer z; reg [31:0] seen_ip;
    always @(posedge a_clk) begin
        was <= a_txen;
        if (a_txen) begin
            if (!was) len = 0;
            b = {a_txd, b[7:2]};
            if (!body) begin if (a_txd == 2'b11) begin body <= 1; n <= 0; end end
            else begin n <= n + 1'b1; if (n == 2'd3) begin m[len] = b; len = len + 1; end end
        end else if (was) begin
            body <= 0; frames_out = frames_out + 1; whole_frame;
        end
    end
    // With a check sum of its own: the computer often sends at the same time.
    task whole_frame;
        reg [31:0] sum;
        begin
            sum = 32'hFFFFFFFF; for (z = 0; z < len; z = z + 1) sum = crc8(sum, m[z]);
            if (frames_out <= 40) $display("%0.3f ms: frame %0d, %0d bytes, type %h%h, FCS %0s", $realtime / 1e6, frames_out, len, m[12], m[13], sum == 32'hDEBB20E3 ? "right" : "WRONG");
            if (sum != 32'hDEBB20E3) begin $display("STOP: the box sends a frame with a wrong check sum"); over = 1; $finish; end
            if (!speaks) begin speaks = 1; reach("the box sends"); end
            if ({m[12], m[13]} == 16'h0806) begin
                seen_ip = {m[28], m[29], m[30], m[31]};
                if (m[21] == 1 && seen_ip != 0) begin box_ip = seen_ip; box_mac = {m[6], m[7], m[8], m[9], m[10], m[11]}; end
                if (m[21] == 2 && {m[0], m[1], m[2], m[3], m[4], m[5]} == OURS) arp_back = 1;
            end
            if ({m[12], m[13], m[23]} == 24'h080001 && m[34] == 0 && {m[38], m[39]} == 16'h1234 && m[42 + 31] == 8'h1f) echo_back = 1;
        end
    endtask
    // A file of frames in place of the computer: for each one 4 bytes with its start in periods of 10 ns, 2 of its length, one of faults (not played here), then its bytes. Length 0 ends it.
    reg [8*200-1:0] file; reg playing; reg [7:0] rows [0:1048575]; integer at = 0, q;
    initial playing = $value$plusargs("frames=%s", file);
    initial begin
        #1 if (playing) begin
            $readmemh(file, rows);
            while (!over && {rows[at + 4], rows[at + 5]} != 0) begin
                while ($realtime < 10.0 * {rows[at], rows[at + 1], rows[at + 2], rows[at + 3]}) #100;
                fl = {rows[at + 4], rows[at + 5]}; for (q = 0; q < fl; q = q + 1) to[q] = rows[at + 7 + q];
                at = at + 7 + fl; play;
            end
            reach("every frame of the file played"); #1500000 verdict;
        end
    end
    integer tries;
    initial begin
        wait (box_ip != 0 && !playing); $display("%0.3f ms: the box has the address %0d.%0d.%0d.%0d", $realtime / 1e6, box_ip[31:24], box_ip[23:16], box_ip[15:8], box_ip[7:0]); reach("the box has an address");
        for (tries = 0; tries < 20 && !arp_back; tries = tries + 1) begin #100000 ask_arp; #300000; end
        if (arp_back) reach("ARP answered");
        for (tries = 0; tries < 20 && !echo_back; tries = tries + 1) begin #100000 ask_echo; #300000; end
        if (echo_back) begin reach("ping answered"); #200000 verdict; end
    end

    // ---------------------------------------------------------------- time
    integer wc = 0;
    always @(negedge clk16) if ($realtime > 400000) begin wc = wc + 1; if (wc == 1000) begin wc = 0; #1.5 time_flies(`WARP); end end
    real end_at;
    initial begin
        if (!$value$plusargs("ms=%f", end_at)) end_at = 20.0;
        #(end_at * 1e6) if (!over) verdict;
    end
endmodule
