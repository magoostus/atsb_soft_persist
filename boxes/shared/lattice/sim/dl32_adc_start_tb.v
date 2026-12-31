// Copyright (c) 2026 ATSB contributors
// Verify full-length intervals and the hand-off back to the controller.
`timescale 1ns/1ps
module dl32_adc_start_tb;
    reg clk = 0, ok = 0, request = 1, late = 1;
    wire released, started, late_released, late_started;
    always #31.25 clk = ~clk;
    dl32_adc_start early_request(clk, ok, request, released, started);
    dl32_adc_start late_request(clk, ok, late, late_released, late_started);
    task check;
        input [3:0] expected;
        begin
            @(posedge clk); #1;
            if ({released, started, late_released, late_started} !== expected) begin
                $display("FAIL at %t expected %b got %b", $time, expected,
                         {released, started, late_released, late_started});
                $stop;
            end
        end
    endtask
    initial begin
        repeat (100) check(4'b0000);
        ok = 1;
        repeat (319999) check(4'b0000);
        ok = 0;
        check(4'b0000);
        ok = 1;
        repeat (319999) check(4'b0000);
        late = 0; // withdrew request just before eligibility
        repeat (4) check(4'b1100);
        late = 1;
        check(4'b1111);
        ok = 0;
        repeat (100) check(4'b1111);
        request = 0;
        check(4'b0111);
        request = 1;
        check(4'b1111);
        ok = 1;
        repeat (10) check(4'b1111);
        $display("PASS ADC boot guard, interrupted last cycle, late and withdrawn requests, hand-off");
        $finish;
    end
endmodule
