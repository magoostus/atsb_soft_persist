// Copyright (c) 2026 ATSB contributors
// Clock unit bench, real gate length. Stop, change and double the return
// independently of the oscillator. The full system bench derives it from REF.
`timescale 1ns/1ps
module dl32_pll8_tb;
    reg clk16=0, clk100=0, resetn=0, pll_clk=0;
    always #31.25 clk16=~clk16;
    always #5 clk100=~clk100;
    real half_period = 20.345;
    reg returning=0;
    always begin #(half_period) if (returning) pll_clk=~pll_clk; end
    reg [17:0] rate=48000;
    reg [23:0] trim=0;
    reg [2:0] ctl=0;
    wire ref64, pll_cs_n, pll_sck, pll_din, speed_ok;
    dl32_pll8 uut(clk16,clk100,resetn,rate,trim,ctl,pll_clk,ref64,pll_cs_n,pll_sck,pll_din,speed_ok);
`include "pll8_spi.v"
    integer edges=0;
    always @(posedge ref64) edges=edges+1;
    task check_ref;
        input integer samples;
        input integer delta;
        integer start_at;
        reg signed [63:0] expected;
        begin
            #3000;
            expected = samples * 64'sd46116860184 + delta * 64'sd2814750;
            if (uut.applied !== expected[55:0]) $fatal(1,"bad trim step %h expected %h",uut.applied,expected);
            start_at=edges;
            #1000000;
            if (edges-start_at < (samples*64)/1000-1 || edges-start_at > (samples*64)/1000+1) $fatal(1,"bad reference");
            $display("REF %0d Hz trim %0d units: %0d edges/ms, step %h",samples,delta,edges-start_at,uut.applied);
        end
    endtask
    initial begin
        #10000;
        if ({speed_ok,pll_cs_n,pll_sck,ref64} !== 4'b0100) $fatal(1,"bad boot state");
        @(negedge clk16); resetn=1; ctl=1;
        check_ref(48000,0);
        if (pll8_configured !== 1 || speed_ok !== 0) $fatal(1,"missing SPI or silence accepted");
        $display("OK 12 SPI commands of 24 bits, 781250 Hz, no return rejected");
        returning=1;
        #3500000; if (speed_ok !== 1) $fatal(1,"48 rejected");
        @(negedge clk16); trim=32768; check_ref(48000,32768);
        @(negedge clk16); trim=-32768; check_ref(48000,-32768);
        if (!speed_ok) $fatal(1,"lost good speed after trim");
        returning=0; #2100000; if (speed_ok !== 0) $fatal(1,"stopped clock accepted");
        half_period=10.173; returning=1; #3200000; if (speed_ok !== 0) $fatal(1,"double return accepted");
        @(negedge clk16); trim=0; rate=44100; half_period=22.144;
        check_ref(44100,0); #2400000; if (speed_ok !== 1) $fatal(1,"44.1 rejected");
        @(negedge clk16); rate=48000;
        #3200000; if (speed_ok !== 0) $fatal(1,"44.1 accepted as 48");
        half_period=20.345;
        #3400000; if (speed_ok !== 1) $fatal(1,"48 recovery failed");
        @(negedge clk16); rate=96000; ctl=5;
        #1000; if (speed_ok !== 0 || ref64 !== 0 || pll_cs_n !== 1) $fatal(1,"unsupported rate");
        $display("OK 44.1 and 48, signed trim, clock loss and recovery, wrong speed, 2x return and 96 kHz rejected");
        $finish;
    end
endmodule
