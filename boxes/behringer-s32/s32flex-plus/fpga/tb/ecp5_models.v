// Copyright (c) 2026 xiaoyu and the S32Flex+ contributors
`timescale 1ns/1ps

// Functional models for Lattice ECP5 primitives in Icarus Verilog simulation
module EHXPLLL #(
 parameter integer CLKI_DIV = 1, CLKFB_DIV = 1,
 parameter integer CLKOP_DIV = 1, CLKOS_DIV = 1,
 parameter integer CLKOP_CPHASE = 0, CLKOS_CPHASE = 0,
 parameter integer CLKOP_FPHASE = 0, CLKOS_FPHASE = 0,
 parameter FEEDBK_PATH = "CLKOP",
 parameter CLKOP_ENABLE = "ENABLED", CLKOS_ENABLE = "ENABLED",
 parameter CLKOP_TRIM_POL = "FALLING", CLKOP_TRIM_DELAY = 0,
 parameter CLKOS_TRIM_POL = "FALLING", CLKOS_TRIM_DELAY = 0,
 parameter OUTDIVIDER_MUXA = "DIVA", OUTDIVIDER_MUXB = "DIVB",
 parameter OUTDIVIDER_MUXC = "DIVC", OUTDIVIDER_MUXD = "DIVD",
 parameter PLL_LOCK_MODE = 0,
 parameter PLLRST_ENA = "DISABLED",
 parameter INTFB_WAKE = "DISABLED",
 parameter STDBY_ENABLE = "DISABLED",
 parameter DPHASE_SOURCE = "DISABLED",
 parameter PLUW_ENABLE = "DISABLED"
)(
 input CLKI, input CLKFB, input PHASESEL1, input PHASESEL0, input PHASEDIR,
 input PHASESTEP, input PHASELOADREG, input STDBY, input PLLWAKESYNC,
 input RST, input ENCLKOP, input ENCLKOS, input ENCLKOS2, input ENCLKOS3,
 output reg CLKOP, output reg CLKOS, output CLKOS2, output CLKOS3,
 output reg LOCK, output INTLOCK, output REFCLK, output CLKINTFB
);
 initial begin CLKOP = 0; CLKOS = 0; LOCK = 0; #100 LOCK = 1; end
 always #5  CLKOP = ~CLKOP; // 100 MHz
 always @(posedge CLKOP) CLKOS <= ~CLKOS; // 50 MHz phase-aligned 2:1
 assign CLKOS2 = 0; assign CLKOS3 = 0; assign INTLOCK = LOCK; assign REFCLK = CLKI; assign CLKINTFB = CLKOP;
endmodule

module ODDRX1F(input SCLK, input RST, input D0, input D1, output reg Q);
 initial Q = 0;
 always @(posedge SCLK) Q <= D0;
 always @(negedge SCLK) Q <= D1;
endmodule

module IDDRX1F(input SCLK, input RST, input D, output reg Q0, output reg Q1);
 initial begin Q0 = 0; Q1 = 0; end
 always @(posedge SCLK) Q0 <= D;
 always @(negedge SCLK) Q1 <= D;
endmodule
