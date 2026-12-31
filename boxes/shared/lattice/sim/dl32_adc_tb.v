// Copyright (c) 2026 ATSB contributors
// Exercise the DL32 observer alone with a shortened model of a millisecond.
`timescale 1ns/1ps
module dl32_adc_tb;
    reg clk=0, aclk=0, ok=0, up=0, run=0, frame=0, latch=0;
    reg [3:0] pins=0, moving=0, nz=0;
    reg [31:0] ms=0;
    reg [4:0] idx=0;
    wire [15:0] value;
    reg [767:0] samples=0;
    always #5 clk=~clk;
    always #3 aclk=~aclk;
    always @(negedge aclk) pins <= pins ^ moving;
    dl32_adc dut(clk,ms,ok,up,up,run,aclk,pins,frame,samples,latch,idx,value);
    task step;
        input [31:0] t;
        integer j;
        begin
            @(negedge clk); ms=t; frame=1;
            for (j=0;j<4;j=j+1) samples[j*192+191]=nz[j];
            @(negedge clk); frame=0;
            repeat(12) @(negedge clk);
        end
    endtask
    task snap;
        begin @(negedge clk); idx=0; latch=1; @(negedge clk); latch=0; end
    endtask
    task check_word;
        input [4:0] word;
        input [15:0] want;
        begin idx=word; #1;
            if(value!==want) $fatal(1,"register %d got %d expected %d",word,value,want);
        end
    endtask
    integer k;
    initial begin
        step(0); snap; check_word(0,0); check_word(1,65535); check_word(2,65535);
        ms=4; up=1; step(4); ms=9; ok=1; step(9); ms=14; run=1; step(14);
        // Lane 0 active, lane 1 edges but no sample, lane 2 dead,
        // lane 3 a stuck nonzero value. Include boundary-adjacent samples.
        ms=15; moving=3; nz=9;
        for(k=15;k<=256;k=k+1) step(k);
        snap; check_word(0,16'h3f93);
        check_word(1,9); check_word(2,4); check_word(3,14); check_word(24,4); check_word(4,4);
        check_word(5,128); check_word(6,1); check_word(7,0);
        check_word(8,15); check_word(9,15); check_word(10,65535); check_word(11,65535);
        check_word(12,15); check_word(13,65535); check_word(14,65535); check_word(15,15);
        check_word(16,128); check_word(17,0); check_word(18,0); check_word(19,128);
        check_word(20,22); check_word(21,65535); check_word(22,65535); check_word(23,22);
        @(negedge clk); ms=257; ok=0; run=0; up=0; step(257);
        check_word(7,0); check_word(16,128); // coherent snapshot through a reset
        snap; check_word(7,1); check_word(16,0); check_word(1,9);
        @(negedge clk); ms=258; ok=1; up=1; moving=15; nz=3; step(258);
        snap; check_word(6,2); check_word(13,258); check_word(24,4); check_word(2,4);
        step(65534); nz=15; step(65540); snap; check_word(14,65534);
        step(0); snap; check_word(1,9); check_word(14,65534); check_word(31,0);
        $display("PASS DL32 ADC windows, raw/capture disagreement, reset, snapshot, late event, wrap");
        $finish;
    end
endmodule
