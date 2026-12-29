// Copyright (c) 2026 Rieger Gergő and the OpenStagebox contributors
// What the simulations need of the Spartan-3A itself: the cells of a pad for both edges of the clock, without alignment, as adda_s32.v uses them. Each half is a flip-flop of its own clock.
// And the JTAG port, for a gateware that leaves it alone (NO_JTAG): no adapter is there.
`timescale 1ns/100ps
module IDDR2 #(parameter DDR_ALIGNMENT = "NONE")(input C0, input C1, input CE, input D, input R, input S, output reg Q0 = 0, output reg Q1 = 0);
    always @(posedge C0) if (CE) Q0 <= D;
    always @(posedge C1) if (CE) Q1 <= D;
endmodule
module ODDR2 #(parameter DDR_ALIGNMENT = "NONE", parameter SRTYPE = "SYNC")(input C0, input C1, input CE, input D0, input D1, input R, input S, output reg Q = 0);
    always @(posedge C0) if (CE) Q <= D0;
    always @(posedge C1) if (CE) Q <= D1;
endmodule
module BSCAN_SPARTAN3A(output CAPTURE, output DRCK1, output DRCK2, output SEL1, output SEL2, output SHIFT, output TDI, output UPDATE, input TDO1, input TDO2);
    assign {CAPTURE, DRCK1, DRCK2, SEL1, SEL2, SHIFT, TDI, UPDATE} = 8'd0;
endmodule
