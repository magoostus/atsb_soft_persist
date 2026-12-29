// Copyright (c) 2026 Rieger Gergő and the OpenStagebox contributors
// Models of the ECP5 cells that yosys has only as black boxes, for the simulation of a finished netlist: DP16KD, MULT18X18D, IDDRX1F, EHXPLLL and DCCA.
// Written from the public documents of Lattice: ECP5 Memory (FPGA-TN-02204), sysDSP (FPGA-TN-02205), sysCLOCK PLL (FPGA-TN-02200), High-Speed I/O (FPGA-TN-02035), and, for the layout of the
// start values, from what nextpnr writes into the configuration. No code of Lattice is in here.
//
// A model knows the settings that the images use, and ends the run with a message at every other one. It never guesses.
// $_TBUF_, a pad that also listens, is here too.
// LUT4, TRELLIS_FF, CCU2C, PFUMX, L6MUX21 and TRELLIS_DPR16X4 have models in yosys, which are taken from there (side_by_side.py).
`timescale 1ns/1ps

// Block RAM of 18 Kbit: 2,048 cells of 9 bits. Two ports of 4, 9 or 18 bits each, or (DATA_WIDTH_A = 36) A writes 36 bits and B reads 9, 18 or 36.
//  - address: 4 bits wide from ADx2 up, 9 from ADx3, 18 from ADx4, 36 from ADx5. A word of 4 bits is the lower or the upper half of a cell without its ninth bit. In a write of 18 or 36 bits the address bits below are the byte enables;
//  - WRITEMODE: what a port reads while it writes. NORMAL: its output stays. WRITETHROUGH: the new value. READBEFOREWRITE: the old one. The guide promises the last for 9, 18
//    and 36 bits only, and yosys uses it for 4 as well: there the port gets a wrong value while it writes, see below;
//  - 36 bits: DI17..0 are DIA, DI35..18 are DIB; the low half of a word that is read leaves on DOA, the high half on DOB. yosys connects them so today, and its earlier version did the
//    same through PDPW16KD, whose halves nextpnr crosses back;
//  - a port that reads a cell which the other one writes at the same edge gets "unknown" (FPGA-TN-02204, WRITEMODE). Here it gets the old value with every bit turned round, so that a circuit which
//    counts on it differs from its sources, and does not pass by luck. Only for one clock at both ports: edges of two clocks never fall together in this bench.
// Not here: x1, x2, CSDECODE other than 000, inverted clocks.
module DP16KD(
    input DIA17, DIA16, DIA15, DIA14, DIA13, DIA12, DIA11, DIA10, DIA9, DIA8, DIA7, DIA6, DIA5, DIA4, DIA3, DIA2, DIA1, DIA0,
    input ADA13, ADA12, ADA11, ADA10, ADA9, ADA8, ADA7, ADA6, ADA5, ADA4, ADA3, ADA2, ADA1, ADA0,
    input CEA, OCEA, CLKA, WEA, CSA2, CSA1, CSA0, RSTA,
    output DOA17, DOA16, DOA15, DOA14, DOA13, DOA12, DOA11, DOA10, DOA9, DOA8, DOA7, DOA6, DOA5, DOA4, DOA3, DOA2, DOA1, DOA0,
    input DIB17, DIB16, DIB15, DIB14, DIB13, DIB12, DIB11, DIB10, DIB9, DIB8, DIB7, DIB6, DIB5, DIB4, DIB3, DIB2, DIB1, DIB0,
    input ADB13, ADB12, ADB11, ADB10, ADB9, ADB8, ADB7, ADB6, ADB5, ADB4, ADB3, ADB2, ADB1, ADB0,
    input CEB, OCEB, CLKB, WEB, CSB2, CSB1, CSB0, RSTB,
    output DOB17, DOB16, DOB15, DOB14, DOB13, DOB12, DOB11, DOB10, DOB9, DOB8, DOB7, DOB6, DOB5, DOB4, DOB3, DOB2, DOB1, DOB0);
    parameter DATA_WIDTH_A = 18, DATA_WIDTH_B = 18;
    parameter REGMODE_A = "NOREG", REGMODE_B = "NOREG", RESETMODE = "SYNC", ASYNC_RESET_RELEASE = "SYNC", WRITEMODE_A = "NORMAL", WRITEMODE_B = "NORMAL";
    parameter CSDECODE_A = "0b000", CSDECODE_B = "0b000", GSR = "ENABLED", INIT_DATA = "STATIC", CLKAMUX = "CLKA", CLKBMUX = "CLKB";
    parameter [319:0]
        INITVAL_00 = 320'd0, INITVAL_01 = 320'd0, INITVAL_02 = 320'd0, INITVAL_03 = 320'd0, INITVAL_04 = 320'd0, INITVAL_05 = 320'd0, INITVAL_06 = 320'd0, INITVAL_07 = 320'd0,
        INITVAL_08 = 320'd0, INITVAL_09 = 320'd0, INITVAL_0A = 320'd0, INITVAL_0B = 320'd0, INITVAL_0C = 320'd0, INITVAL_0D = 320'd0, INITVAL_0E = 320'd0, INITVAL_0F = 320'd0,
        INITVAL_10 = 320'd0, INITVAL_11 = 320'd0, INITVAL_12 = 320'd0, INITVAL_13 = 320'd0, INITVAL_14 = 320'd0, INITVAL_15 = 320'd0, INITVAL_16 = 320'd0, INITVAL_17 = 320'd0,
        INITVAL_18 = 320'd0, INITVAL_19 = 320'd0, INITVAL_1A = 320'd0, INITVAL_1B = 320'd0, INITVAL_1C = 320'd0, INITVAL_1D = 320'd0, INITVAL_1E = 320'd0, INITVAL_1F = 320'd0,
        INITVAL_20 = 320'd0, INITVAL_21 = 320'd0, INITVAL_22 = 320'd0, INITVAL_23 = 320'd0, INITVAL_24 = 320'd0, INITVAL_25 = 320'd0, INITVAL_26 = 320'd0, INITVAL_27 = 320'd0,
        INITVAL_28 = 320'd0, INITVAL_29 = 320'd0, INITVAL_2A = 320'd0, INITVAL_2B = 320'd0, INITVAL_2C = 320'd0, INITVAL_2D = 320'd0, INITVAL_2E = 320'd0, INITVAL_2F = 320'd0,
        INITVAL_30 = 320'd0, INITVAL_31 = 320'd0, INITVAL_32 = 320'd0, INITVAL_33 = 320'd0, INITVAL_34 = 320'd0, INITVAL_35 = 320'd0, INITVAL_36 = 320'd0, INITVAL_37 = 320'd0,
        INITVAL_38 = 320'd0, INITVAL_39 = 320'd0, INITVAL_3A = 320'd0, INITVAL_3B = 320'd0, INITVAL_3C = 320'd0, INITVAL_3D = 320'd0, INITVAL_3E = 320'd0, INITVAL_3F = 320'd0;

    wire [17:0] dia = {DIA17, DIA16, DIA15, DIA14, DIA13, DIA12, DIA11, DIA10, DIA9, DIA8, DIA7, DIA6, DIA5, DIA4, DIA3, DIA2, DIA1, DIA0};
    wire [17:0] dib = {DIB17, DIB16, DIB15, DIB14, DIB13, DIB12, DIB11, DIB10, DIB9, DIB8, DIB7, DIB6, DIB5, DIB4, DIB3, DIB2, DIB1, DIB0};
    wire [13:0] ada = {ADA13, ADA12, ADA11, ADA10, ADA9, ADA8, ADA7, ADA6, ADA5, ADA4, ADA3, ADA2, ADA1, ADA0};
    wire [13:0] adb = {ADB13, ADB12, ADB11, ADB10, ADB9, ADB8, ADB7, ADB6, ADB5, ADB4, ADB3, ADB2, ADB1, ADB0};
    reg [8:0] m [0:2047];
    localparam PDP = DATA_WIDTH_A == 36;

    // INITVAL_xx: 16 words of 18 bits, each in 20 bits.
    integer i;
    task start(input integer row, input [319:0] v); integer j; for (j = 0; j < 16; j = j + 1) begin m[row * 32 + 2 * j] = v[20 * j +: 9]; m[row * 32 + 2 * j + 1] = v[20 * j + 9 +: 9]; end endtask
    initial begin
        start(0, INITVAL_00); start(1, INITVAL_01); start(2, INITVAL_02); start(3, INITVAL_03);
        start(4, INITVAL_04); start(5, INITVAL_05); start(6, INITVAL_06); start(7, INITVAL_07);
        start(8, INITVAL_08); start(9, INITVAL_09); start(10, INITVAL_0A); start(11, INITVAL_0B);
        start(12, INITVAL_0C); start(13, INITVAL_0D); start(14, INITVAL_0E); start(15, INITVAL_0F);
        start(16, INITVAL_10); start(17, INITVAL_11); start(18, INITVAL_12); start(19, INITVAL_13);
        start(20, INITVAL_14); start(21, INITVAL_15); start(22, INITVAL_16); start(23, INITVAL_17);
        start(24, INITVAL_18); start(25, INITVAL_19); start(26, INITVAL_1A); start(27, INITVAL_1B);
        start(28, INITVAL_1C); start(29, INITVAL_1D); start(30, INITVAL_1E); start(31, INITVAL_1F);
        start(32, INITVAL_20); start(33, INITVAL_21); start(34, INITVAL_22); start(35, INITVAL_23);
        start(36, INITVAL_24); start(37, INITVAL_25); start(38, INITVAL_26); start(39, INITVAL_27);
        start(40, INITVAL_28); start(41, INITVAL_29); start(42, INITVAL_2A); start(43, INITVAL_2B);
        start(44, INITVAL_2C); start(45, INITVAL_2D); start(46, INITVAL_2E); start(47, INITVAL_2F);
        start(48, INITVAL_30); start(49, INITVAL_31); start(50, INITVAL_32); start(51, INITVAL_33);
        start(52, INITVAL_34); start(53, INITVAL_35); start(54, INITVAL_36); start(55, INITVAL_37);
        start(56, INITVAL_38); start(57, INITVAL_39); start(58, INITVAL_3A); start(59, INITVAL_3B);
        start(60, INITVAL_3C); start(61, INITVAL_3D); start(62, INITVAL_3E); start(63, INITVAL_3F);
        if (!((DATA_WIDTH_A == 4 || DATA_WIDTH_A == 9 || DATA_WIDTH_A == 18 || PDP) && ((DATA_WIDTH_B == 4 && !PDP) || DATA_WIDTH_B == 9 || DATA_WIDTH_B == 18 || (PDP && DATA_WIDTH_B == 36))))
            stop("DATA_WIDTH");
        if (CSDECODE_A != "0b000" || CSDECODE_B != "0b000") stop("CSDECODE");
        if (CLKAMUX != "CLKA" || CLKBMUX != "CLKB") stop("CLKAMUX or CLKBMUX");
        if (GSR != "AUTO" && GSR != "DISABLED") stop("GSR");
        if (!known(WRITEMODE_A) || !known(WRITEMODE_B)) stop("WRITEMODE");
        if ((REGMODE_A != "NOREG" && REGMODE_A != "OUTREG") || (REGMODE_B != "NOREG" && REGMODE_B != "OUTREG")) stop("REGMODE");
        if ((RESETMODE != "SYNC" && RESETMODE != "ASYNC") || RESETMODE != ASYNC_RESET_RELEASE) stop("RESETMODE");
    end
    function known(input [16*8-1:0] mode); known = mode == "NORMAL" || mode == "WRITETHROUGH" || mode == "READBEFOREWRITE"; endfunction
    task stop(input [12*8-1:0] what); begin $display("NO MODEL: %m: DP16KD with this %0s", what); $finish; end endtask

    // What a port does at the next edge of its clock: cells it writes, as a mask of the bytes of its word, and the number of its first cell.
    wire on_a = CEA & ~CSA2 & ~CSA1 & ~CSA0 & ~(RESETMODE == "SYNC" && RSTA), on_b = CEB & ~CSB2 & ~CSB1 & ~CSB0 & ~(RESETMODE == "SYNC" && RSTB);
    wire [3:0] we_a = !on_a ? 4'd0 : PDP ? ada[3:0] : !WEA ? 4'd0 : DATA_WIDTH_A == 18 ? {2'd0, ada[1:0]} : 4'd1;
    wire [3:0] we_b = !on_b || PDP || !WEB ? 4'd0 : DATA_WIDTH_B == 18 ? {2'd0, adb[1:0]} : 4'd1;
    wire [10:0] at_a = PDP ? {ada[13:5], 2'd0} : DATA_WIDTH_A == 18 ? {ada[13:4], 1'b0} : ada[13:3];
    wire [10:0] at_b = DATA_WIDTH_B == 36 ? {adb[13:5], 2'd0} : DATA_WIDTH_B == 18 ? {adb[13:4], 1'b0} : adb[13:3];
    wire [35:0] di_a = {dib, dia}, di_b = {18'd0, dib};

    // For the question whether an edge of the other port is at the same instant: its clock is high, and this copy of a moment ago still low.
    reg was_a = 0, was_b = 0;
    always @(CLKA) was_a <= CLKA;
    always @(CLKB) was_b <= CLKB;

    // One cell as port A (B) reads it, whatever its WRITEMODE.
    function [8:0] seen(input [10:0] c, input other, input [3:0] we, input [10:0] at);
        seen = other && ((we[0] && c == at) || (we[1] && c == at + 11'd1) || (we[2] && c == at + 11'd2) || (we[3] && c == at + 11'd3)) ? ~m[c] : m[c];
    endfunction

    reg [35:0] la = 0, lb = 0, ra = 0, rb = 0;           // the output latches, and the output registers behind them
    integer j, k, n;
    always @(posedge CLKA) if (DATA_WIDTH_A == 4) begin if (we_a[0]) m[at_a][{ada[2], 2'd0} +: 4] <= dia[3:0]; end else for (n = 0; n < 4; n = n + 1) if (we_a[n]) m[at_a + n] <= di_a[9 * n +: 9];
    always @(posedge CLKB) if (DATA_WIDTH_B == 4) begin if (we_b[0]) m[at_b][{adb[2], 2'd0} +: 4] <= dib[3:0]; end else for (n = 0; n < 2; n = n + 1) if (we_b[n]) m[at_b + n] <= di_b[9 * n +: 9];
    // Two ports of 4 bits at the two halves of one cell do not meet.
    wire apart = DATA_WIDTH_A == 4 && DATA_WIDTH_B == 4 && ada[2] != adb[2];
    // A reset clears latch and register, with the clock (SYNC, whatever the enables say; it also keeps the port from writing) or at once (ASYNC).
    wire now_a = RESETMODE == "ASYNC" & RSTA, now_b = RESETMODE == "ASYNC" & RSTB;
    always @(posedge CLKA or posedge now_a) if (now_a) begin la <= 0; ra <= 0; end else if (RSTA) begin la <= 0; ra <= 0; end else begin
        if (OCEA) ra <= la;
        if (on_a && DATA_WIDTH_A == 4) begin
            if (!WEA) la[3:0] <= seen(at_a, CLKB & ~was_b & ~apart, we_b, at_b) >> {ada[2], 2'd0};
            else if (WRITEMODE_A == "READBEFOREWRITE") la[3:0] <= ~(m[at_a] >> {ada[2], 2'd0});
            else if (WRITEMODE_A == "WRITETHROUGH") la[3:0] <= dia[3:0];
        end else if (on_a && !PDP) for (j = 0; j < DATA_WIDTH_A / 9; j = j + 1)
            if (!WEA || WRITEMODE_A == "READBEFOREWRITE") la[9 * j +: 9] <= seen(at_a + j, CLKB & ~was_b, we_b, at_b);
            else if (WRITEMODE_A == "WRITETHROUGH") la[9 * j +: 9] <= we_a[j] ? di_a[9 * j +: 9] : m[at_a + j];
    end
    always @(posedge CLKB or posedge now_b) if (now_b) begin lb <= 0; rb <= 0; end else if (RSTB) begin lb <= 0; rb <= 0; end else begin
        if (OCEB) rb <= lb;
        if (on_b && DATA_WIDTH_B == 4) begin
            if (!WEB) lb[3:0] <= seen(at_b, CLKA & ~was_a & ~apart, we_a, at_a) >> {adb[2], 2'd0};
            else if (WRITEMODE_B == "READBEFOREWRITE") lb[3:0] <= ~(m[at_b] >> {adb[2], 2'd0});
            else if (WRITEMODE_B == "WRITETHROUGH") lb[3:0] <= dib[3:0];
        end else if (on_b) for (k = 0; k < DATA_WIDTH_B / 9; k = k + 1)
            if (!WEB || PDP || WRITEMODE_B == "READBEFOREWRITE") lb[9 * k +: 9] <= seen(at_b + k, CLKA & ~was_a, we_a, at_a);
            else if (WRITEMODE_B == "WRITETHROUGH") lb[9 * k +: 9] <= we_b[k] ? di_b[9 * k +: 9] : m[at_b + k];
    end
    wire [35:0] oa = REGMODE_A == "OUTREG" ? ra : la, ob = REGMODE_B == "OUTREG" ? rb : lb;
    assign {DOA17, DOA16, DOA15, DOA14, DOA13, DOA12, DOA11, DOA10, DOA9, DOA8, DOA7, DOA6, DOA5, DOA4, DOA3, DOA2, DOA1, DOA0} = DATA_WIDTH_B == 36 ? ob[17:0] : oa[17:0];
    assign {DOB17, DOB16, DOB15, DOB14, DOB13, DOB12, DOB11, DOB10, DOB9, DOB8, DOB7, DOB6, DOB5, DOB4, DOB3, DOB2, DOB1, DOB0} = DATA_WIDTH_B == 36 ? ob[35:18] : ob[17:0];
endmodule

// 18 x 18 bits, each factor signed or not, without any register: that is how yosys maps a product. SIGNEDA and SIGNEDB are inputs of the block. With one of its registers in use the run ends.
module MULT18X18D(
    input A17, A16, A15, A14, A13, A12, A11, A10, A9, A8, A7, A6, A5, A4, A3, A2, A1, A0,
    input B17, B16, B15, B14, B13, B12, B11, B10, B9, B8, B7, B6, B5, B4, B3, B2, B1, B0,
    input C17, C16, C15, C14, C13, C12, C11, C10, C9, C8, C7, C6, C5, C4, C3, C2, C1, C0,
    input SIGNEDA, SIGNEDB, SOURCEA, SOURCEB, CLK3, CLK2, CLK1, CLK0, CE3, CE2, CE1, CE0, RST3, RST2, RST1, RST0,
    output P35, P34, P33, P32, P31, P30, P29, P28, P27, P26, P25, P24, P23, P22, P21, P20, P19, P18, P17, P16, P15, P14, P13, P12, P11, P10, P9, P8, P7, P6, P5, P4, P3, P2, P1, P0);
    parameter REG_INPUTA_CLK = "NONE", REG_INPUTB_CLK = "NONE", REG_INPUTC_CLK = "NONE", REG_PIPELINE_CLK = "NONE", REG_OUTPUT_CLK = "NONE", MULT_BYPASS = "DISABLED", GSR = "ENABLED";
    wire [17:0] a = {A17, A16, A15, A14, A13, A12, A11, A10, A9, A8, A7, A6, A5, A4, A3, A2, A1, A0};
    wire [17:0] b = {B17, B16, B15, B14, B13, B12, B11, B10, B9, B8, B7, B6, B5, B4, B3, B2, B1, B0};
    wire signed [18:0] sa = {SIGNEDA & a[17], a}, sb = {SIGNEDB & b[17], b};
    wire signed [37:0] p = sa * sb;
    assign {P35, P34, P33, P32, P31, P30, P29, P28, P27, P26, P25, P24, P23, P22, P21, P20, P19, P18, P17, P16, P15, P14, P13, P12, P11, P10, P9, P8, P7, P6, P5, P4, P3, P2, P1, P0} = p[35:0];
    initial #1 begin
        if (REG_INPUTA_CLK != "NONE" || REG_INPUTB_CLK != "NONE" || REG_INPUTC_CLK != "NONE" || REG_PIPELINE_CLK != "NONE" || REG_OUTPUT_CLK != "NONE" || MULT_BYPASS != "DISABLED") begin
            $display("NO MODEL: %m: MULT18X18D with a register or as a bypass"); $finish; end
        if (SOURCEA !== 1'b0 || SOURCEB !== 1'b0) begin $display("NO MODEL: %m: MULT18X18D with a shifted input"); $finish; end
    end
endmodule

// An input on both edges of the clock: Q0 has what came with the rising edge, Q1 with the falling one after it, both from the next rising edge on.
module IDDRX1F(input SCLK, input RST, input D, output reg Q0 = 0, output reg Q1 = 0);
    parameter GSR = "ENABLED";
    reg p = 0, n = 0;
    always @(posedge SCLK or posedge RST) if (RST) begin p <= 0; Q0 <= 0; Q1 <= 0; end else begin p <= D; Q0 <= p; Q1 <= n; end
    always @(negedge SCLK or posedge RST) if (RST) n <= 0; else n <= D;
endmodule

// The PLL as clocks of the frequency that follows from its numbers, for the 16 MHz of the crystal. Every output that is not only the feedback must give 100 MHz, or the run ends: an image with
// other numbers is another circuit than its sources say. The VCO must run at 400 to 800 MHz. Phases, jitter and the time until LOCK are not those of the chip: LOCK comes after 20 us, and the
// edges lie 0.6 ns beside the raster of the crystal, so that no edge of 100 MHz falls on one of 16 MHz. In the chip they do, and what crosses there has two flip-flops.
module EHXPLLL(input CLKI, CLKFB, PHASESEL1, PHASESEL0, PHASEDIR, PHASESTEP, PHASELOADREG, STDBY, PLLWAKESYNC, RST, ENCLKOP, ENCLKOS, ENCLKOS2, ENCLKOS3,
               output CLKOP, CLKOS, CLKOS2, CLKOS3, output reg LOCK = 0, output INTLOCK, REFCLK, CLKINTFB);
    parameter CLKI_DIV = 1, CLKFB_DIV = 1, CLKOP_DIV = 8, CLKOS_DIV = 8, CLKOS2_DIV = 8, CLKOS3_DIV = 8;
    parameter CLKOP_ENABLE = "ENABLED", CLKOS_ENABLE = "DISABLED", CLKOS2_ENABLE = "DISABLED", CLKOS3_ENABLE = "DISABLED";
    parameter CLKOP_CPHASE = 0, CLKOS_CPHASE = 0, CLKOS2_CPHASE = 0, CLKOS3_CPHASE = 0, CLKOP_FPHASE = 0, CLKOS_FPHASE = 0, CLKOS2_FPHASE = 0, CLKOS3_FPHASE = 0;
    parameter FEEDBK_PATH = "CLKOP", CLKOP_TRIM_POL = "RISING", CLKOS_TRIM_POL = "RISING", OUTDIVIDER_MUXA = "DIVA", OUTDIVIDER_MUXB = "DIVB", OUTDIVIDER_MUXC = "DIVC", OUTDIVIDER_MUXD = "DIVD";
    parameter CLKOP_TRIM_DELAY = 0, CLKOS_TRIM_DELAY = 0, PLL_LOCK_MODE = 0, PLL_LOCK_DELAY = 200;
    parameter STDBY_ENABLE = "DISABLED", REFIN_RESET = "DISABLED", SYNC_ENABLE = "DISABLED", INT_LOCK_STICKY = "ENABLED", DPHASE_SOURCE = "DISABLED", PLLRST_ENA = "DISABLED", INTFB_WAKE = "DISABLED";
    localparam OP = CLKOP_ENABLE == "ENABLED", OS = CLKOS_ENABLE == "ENABLED", OS2 = CLKOS2_ENABLE == "ENABLED", OS3 = CLKOS3_ENABLE == "ENABLED";
    localparam FB_DIV = FEEDBK_PATH == "CLKOP" ? CLKOP_DIV : FEEDBK_PATH == "CLKOS" ? CLKOS_DIV : 0;
    localparam real VCO = 16.0 * CLKFB_DIV * FB_DIV / CLKI_DIV;                  // MHz
    task stop(input [40*8-1:0] what); begin $display("NO MODEL: %m: EHXPLLL %0s. CLKI_DIV %0d, CLKFB_DIV %0d, dividers %0d %0d %0d %0d", what, CLKI_DIV, CLKFB_DIV, CLKOP_DIV, CLKOS_DIV, CLKOS2_DIV,
        CLKOS3_DIV); $finish; end endtask
    localparam MORE = OS || OS2 || OS3;                                          // with other outputs in use CLKOP is the feedback alone: side_by_side.py looks at the wire
    // CLKFB must be the output that FEEDBK_PATH names, and its frequency times CLKFB_DIV / CLKI_DIV that of the crystal: a wire elsewhere would be another circuit.
    initial begin
        if (FB_DIV == 0) stop("with this FEEDBK_PATH");
        else if (VCO < 400.0 || VCO > 800.0) stop("whose VCO is not at 400 to 800 MHz");
        else if ((OP && !(MORE && FEEDBK_PATH == "CLKOP") && VCO != 100.0 * CLKOP_DIV) || (OS && FEEDBK_PATH != "CLKOS" && VCO != 100.0 * CLKOS_DIV) || (OS2 && VCO != 100.0 * CLKOS2_DIV) ||
                 (OS3 && VCO != 100.0 * CLKOS3_DIV)) stop("that does not give 100 MHz from 16 MHz");
        else $display("PLL: %0.1f MHz at the phase detector, VCO %0.0f MHz", 16.0 / CLKI_DIV, VCO);
    end
    reg vp = 0, vs = 0, vs2 = 0, vs3 = 0;
    generate
        if (OP) begin : p initial begin @(posedge CLKI) #0.6; forever #(500.0 * CLKOP_DIV / VCO) vp = ~vp; end end
        if (OS) begin : s initial begin @(posedge CLKI) #0.6; forever #(500.0 * CLKOS_DIV / VCO) vs = ~vs; end end
        if (OS2) begin : s2 initial begin @(posedge CLKI) #0.6; forever #(500.0 * CLKOS2_DIV / VCO) vs2 = ~vs2; end end
        if (OS3) begin : s3 initial begin @(posedge CLKI) #0.6; forever #(500.0 * CLKOS3_DIV / VCO) vs3 = ~vs3; end end
    endgenerate
    assign CLKOP = vp, CLKOS = vs, CLKOS2 = vs2, CLKOS3 = vs3, INTLOCK = LOCK, REFCLK = CLKI, CLKINTFB = 1'b0;
    initial begin
        @(posedge CLKI) #20000 LOCK = 1;
        if (CLKFB !== (FEEDBK_PATH == "CLKOS" ? CLKOS : CLKOP)) stop("whose CLKFB is not its FEEDBK_PATH");
        if (RST === 1'b1 || STDBY === 1'b1) stop("held in reset or standby");
    end
endmodule

// A global clock line, on all the time. One that is switched has no model.
module DCCA(input CLKI, input CE, output CLKO);
    assign CLKO = CLKI;
    always begin #1 if (CE !== 1'b1) begin $display("NO MODEL: %m: DCCA that is switched by CE"); $finish; end @(CE); end
endmodule

module \$_TBUF_ (input A, input E, output Y); assign Y = E ? A : 1'bz; endmodule
