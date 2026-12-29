// Copyright (c) 2026 Rieger Gergő and the OpenStagebox contributors
// The parts of the Spartan-3A that our gateware names, made of an ECP5 (LFE5U): so the sources of the SD16 run on the boxes with the Lattice chip unchanged.
// Only for synthesis. What each replacement does not do like the original is said at its module. The network inputs have their own file, rmii_in.v.

module IBUFG(input I, output O); assign O = I; endmodule
module IBUF(input I, output O); assign O = I; endmodule
// A global clock line: the ECP5 tools choose those themselves.
module BUFG(input I, output O); assign O = I; endmodule

// 100 MHz from the 16 MHz crystal, the only use of it here: the numbers of the instance must say so.
module DCM_SP #(parameter CLKIN_PERIOD = 62.5, parameter CLKFX_MULTIPLY = 25, parameter CLKFX_DIVIDE = 4, parameter CLK_FEEDBACK = "NONE",
                parameter STARTUP_WAIT = "FALSE")(
    input CLKIN, input CLKFB, input RST, input PSEN, input PSCLK, input PSINCDEC, input DSSEN, output CLKFX, output LOCKED);
    generate if (CLKFX_MULTIPLY != 25 || CLKFX_DIVIDE != 4) begin : refused
        only_100_MHz_from_16 stop();
    end endgenerate
    (* FREQUENCY_PIN_CLKI = "16" *) (* FREQUENCY_PIN_CLKOP = "100" *) (* ICP_CURRENT = "12" *) (* LPF_RESISTOR = "8" *)
    (* MFG_ENABLE_FILTEROPAMP = "1" *) (* MFG_GMCREF_SEL = "2" *)
    EHXPLLL #(.PLLRST_ENA("DISABLED"), .INTFB_WAKE("DISABLED"), .STDBY_ENABLE("DISABLED"), .DPHASE_SOURCE("DISABLED"), .OUTDIVIDER_MUXA("DIVA"),
              .CLKI_DIV(4), .CLKOP_ENABLE("ENABLED"), .CLKOP_DIV(6), .CLKOP_CPHASE(2), .CLKOP_FPHASE(0), .FEEDBK_PATH("CLKOP"), .CLKFB_DIV(25))
        pll (.RST(1'b0), .STDBY(1'b0), .CLKI(CLKIN), .CLKOP(CLKFX), .CLKFB(CLKFX), .LOCK(LOCKED), .PHASESEL0(1'b0), .PHASESEL1(1'b0), .PHASEDIR(1'b1),
             .PHASESTEP(1'b1), .PHASELOADREG(1'b1), .PLLWAKESYNC(1'b0), .ENCLKOP(1'b0));
endmodule

// An input on both edges of the clock, for the converters (adda.v) only. In flip-flops of the fabric, not of the pad: that keeps the instants of the original,
// which adda.v counts with, and IDDRX1F gives the rising edge one cycle later. The bits of the converters last 81 ns at 48 kHz.
module IDDR2 #(parameter DDR_ALIGNMENT = "NONE")(input C0, input C1, input CE, input D, input R, input S, output reg Q0 = 0, output reg Q1 = 0);
    always @(posedge C0) Q0 <= D;
    always @(negedge C0) Q1 <= D;
endmodule

// An output on both edges of the clock, D0 from the rising and D1 from the falling one (adda.v). Each edge turns its own flip-flop, and the output is their difference:
// no glitch, and the instants of the original, where ODDRX1F would be one cycle later.
module ODDR2 #(parameter DDR_ALIGNMENT = "NONE", parameter SRTYPE = "SYNC")(output Q, input C0, input C1, input CE, input D0, input D1, input R, input S);
    reg a = 0, b = 0;
    always @(posedge C0) a <= D0 ^ b;
    always @(negedge C0) b <= D1 ^ a;
    assign Q = a ^ b;
endmodule

// The ECP5 has no number of its own that the gateware can read: its factory number (TraceID) answers over JTAG only. The original controller has one and never says it. The
// flash beside the FPGA may have one too, and stays untouched: it is the way back to the original firmware. An address drawn at every start would make the box
// another device for a controller each time. So the number is given when the image is built: UNIT, 1 to 255, one for each unit of a network (../Makefile). Two units with
// the same one disturb each other. docs/lineup.md, "The network address".
`ifndef UNIT
`define UNIT 1
`endif
module DNA_PORT #(parameter [56:0] NUMBER = 57'h0A75B0000000000 + `UNIT)(input CLK, input READ, input SHIFT, input DIN, output DOUT);
    reg [56:0] m = 0;
    always @(posedge CLK) if (READ) m <= NUMBER; else if (SHIFT) m <= {m[55:0], DIN};
    assign DOUT = m[56];
endmodule

// The state over JTAG is not read on these boxes: nothing is asked for and nothing written.
module BSCAN_SPARTAN3A(output CAPTURE, output DRCK1, output DRCK2, output SEL1, output SEL2, output SHIFT, output TDI, output UPDATE, input TDO1, input TDO2);
    assign {CAPTURE, DRCK1, DRCK2, SEL1, SEL2, SHIFT, TDI, UPDATE} = 8'd0;
endmodule
