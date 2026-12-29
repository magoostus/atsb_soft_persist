// Copyright (c) 2026 Rieger Gergő and the OpenStagebox contributors
// What the simulations need of the ECP5 itself: the input cell for both edges of the clock.
`timescale 1ns/100ps
module IDDRX1F(input SCLK, input RST, input D, output reg Q0 = 0, output reg Q1 = 0);     // as in the data sheet: both edges together, on the next rising one
    reg p = 0, n = 0;
    always @(posedge SCLK) begin p <= D; Q0 <= p; Q1 <= n; end
    always @(negedge SCLK) n <= D;
endmodule
