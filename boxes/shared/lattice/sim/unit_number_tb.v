// Copyright (c) 2026 Rieger Gergő and the OpenStagebox contributors
// The number that the program of a box gets for its Ethernet address: the reader of the SD16 (dna.v, without SIM, as it is built) with the part that stands for DNA_PORT on the ECP5.
// Prints it for unit_numbers.c: box and kind, unit, number.
`timescale 1ns/100ps
module tb;
    reg clk = 0; always #31.25 clk = ~clk;
    wire [56:0] dna; wire done;
    dna_read dr (.clk(clk), .dna(dna), .done(done));
    initial begin wait (done); #200 $display("%s %0d %h", `WHO, `UNIT, dna); $finish; end
    initial #2000000 begin $display("FAILED: no number"); $finish; end
endmodule
