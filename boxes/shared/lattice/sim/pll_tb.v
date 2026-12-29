// Copyright (c) 2026 Rieger Gergő and the OpenStagebox contributors
// The clock of the network and of the PHYs, 100 MHz from the crystal (rtl/xilinx_parts.v, DCM_SP): its PLL against the limits of the data sheet of the ECP5, FPGA-DS-02012-3.4, table 3.23.
// The model does the arithmetic of the divider numbers and no more: whether the PLL of a real chip locks, and how quietly it runs, only a box can say.
`timescale 1ns/1ps
module EHXPLLL #(parameter CLKI_DIV = 1, parameter CLKFB_DIV = 1, parameter CLKOP_DIV = 8, parameter CLKOS_DIV = 8, parameter CLKOP_ENABLE = "ENABLED", parameter CLKOS_ENABLE = "DISABLED", parameter CLKOS2_ENABLE = "DISABLED", parameter CLKOS3_ENABLE = "DISABLED",
                 parameter CLKOP_CPHASE = 0, parameter CLKOP_FPHASE = 0, parameter CLKOS_CPHASE = 0, parameter CLKOS_FPHASE = 0, parameter FEEDBK_PATH = "CLKOP", parameter PLLRST_ENA = "DISABLED",
                 parameter INTFB_WAKE = "DISABLED", parameter STDBY_ENABLE = "DISABLED", parameter DPHASE_SOURCE = "DISABLED", parameter OUTDIVIDER_MUXA = "DIVA")(
    input CLKI, input CLKFB, input RST, input STDBY, input PHASESEL0, input PHASESEL1, input PHASEDIR, input PHASESTEP, input PHASELOADREG, input PLLWAKESYNC, input ENCLKOP,
    output reg CLKOP, output reg CLKOS, output LOCK);
    real detector, vco, op, os;                          // MHz
    initial begin CLKOP = 0; CLKOS = 0;
        detector = 16.0 / CLKI_DIV; op = detector * CLKFB_DIV; vco = op * CLKOP_DIV; os = vco / CLKOS_DIV;
        fork
            forever #(500.0 / op) CLKOP = ~CLKOP;
            if (CLKOS_ENABLE == "ENABLED") begin #(1000.0 / vco * (CLKOS_CPHASE + 1 - CLKOS_DIV + CLKOP_DIV - 1 - CLKOP_CPHASE)); forever #(500.0 / os) CLKOS = ~CLKOS; end
        join
    end
    assign LOCK = 1'b1;
endmodule
module DCCA(input CLKI, input CE, output CLKO); assign CLKO = CLKI & CE; endmodule       // the driver of a global clock line
module tb;
    reg clk16 = 0; always #31.25 clk16 = ~clk16;
    wire clk, locked;
    DCM_SP #(.CLKIN_PERIOD(62.5), .CLKFX_MULTIPLY(25), .CLKFX_DIVIDE(4), .CLK_FEEDBACK("NONE"), .STARTUP_WAIT("FALSE"))
        dcm (.CLKIN(clk16), .CLKFB(1'b0), .RST(1'b0), .PSEN(1'b0), .PSCLK(1'b0), .PSINCDEC(1'b0), .DSSEN(1'b0), .CLKFX(clk), .LOCKED(locked));
    integer n = 0, back = 0, wrong = 0;
    always @(posedge clk) n = n + 1;
    always @(posedge dcm.pll.CLKFB) back = back + 1;
    task must(input ok, input [8*60-1:0] what); if (ok !== 1'b1) begin wrong = wrong + 1; $display("FAILED: %0s", what); end endtask
    initial begin
        #1000 n = 0; back = 0; #100000;
        $display("detector %0.2f MHz, CLKOP %0.2f, VCO %0.2f; to the gateware %0.2f MHz", dcm.pll.detector, dcm.pll.op, dcm.pll.vco, n / 100.0);
        must(n >= 9999 && n <= 10001, "the gateware does not get 100 MHz");
        must(back / 100.0 > dcm.pll.op - 0.1 && back / 100.0 < dcm.pll.op + 0.1, "CLKOP is not what is fed back");
        must(dcm.pll.detector >= 10 && dcm.pll.detector <= 400, "phase detector outside of 10 to 400 MHz");
        must(dcm.pll.vco >= 400 && dcm.pll.vco <= 800, "VCO outside of 400 to 800 MHz");
        must(dcm.pll.op >= 3.125 && dcm.pll.op <= 400, "CLKOP outside of 3.125 to 400 MHz");
        if (!wrong) $display("OK PLL");
        $finish;
    end
endmodule
