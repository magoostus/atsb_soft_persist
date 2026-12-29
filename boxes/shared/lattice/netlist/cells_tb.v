// Copyright (c) 2026 Rieger Gergő and the OpenStagebox contributors
// The models of cells.v, each against small cases whose results are worked out by hand from the documents of Lattice.
`timescale 1ns/1ps
module tb;
    integer bad = 0, done = 0;
    task is(input [30*8-1:0] what, input [35:0] got, input [35:0] want);
        begin done = done + 1; if (got !== want) begin bad = bad + 1; $display("WRONG %0s: %h, not %h", what, got, want); end end
    endtask

    // ---------------------------------------------------------------- DP16KD: 18 bits at A and 9 at B, one clock for each, every WRITEMODE at A, with and without the output register
    reg ca = 0, cb = 0, cea = 1, wea = 0, web = 0, rsta = 0, ocea = 1; reg [13:0] aa = 0, ab = 0; reg [17:0] da = 0, db = 0;
    wire [17:0] qn, qw, qr, qo, qs, qb, qx;
`define PORTS(q, p) .CLKA(ca), .CEA(cea), .OCEA(ocea), .WEA(wea), .RSTA(rsta), .CSA0(1'b0), .CSA1(1'b0), .CSA2(1'b0), .CLKB(cb), .CEB(1'b1), .OCEB(1'b1), .WEB(web), .RSTB(1'b0), .CSB0(1'b0), \
    .CSB1(1'b0), .CSB2(1'b0), \
    .ADA13(aa[13]), .ADA12(aa[12]), .ADA11(aa[11]), .ADA10(aa[10]), .ADA9(aa[9]), .ADA8(aa[8]), .ADA7(aa[7]), .ADA6(aa[6]), .ADA5(aa[5]), .ADA4(aa[4]), .ADA3(aa[3]), .ADA2(aa[2]), .ADA1(aa[1]), .ADA0(aa[0]), \
    .ADB13(ab[13]), .ADB12(ab[12]), .ADB11(ab[11]), .ADB10(ab[10]), .ADB9(ab[9]), .ADB8(ab[8]), .ADB7(ab[7]), .ADB6(ab[6]), .ADB5(ab[5]), .ADB4(ab[4]), .ADB3(ab[3]), .ADB2(ab[2]), .ADB1(ab[1]), .ADB0(ab[0]), \
    .DIA17(da[17]), .DIA16(da[16]), .DIA15(da[15]), .DIA14(da[14]), .DIA13(da[13]), .DIA12(da[12]), .DIA11(da[11]), .DIA10(da[10]), .DIA9(da[9]), .DIA8(da[8]), .DIA7(da[7]), .DIA6(da[6]), .DIA5(da[5]), \
    .DIA4(da[4]), .DIA3(da[3]), .DIA2(da[2]), .DIA1(da[1]), .DIA0(da[0]), \
    .DIB17(db[17]), .DIB16(db[16]), .DIB15(db[15]), .DIB14(db[14]), .DIB13(db[13]), .DIB12(db[12]), .DIB11(db[11]), .DIB10(db[10]), .DIB9(db[9]), .DIB8(db[8]), .DIB7(db[7]), .DIB6(db[6]), .DIB5(db[5]), \
    .DIB4(db[4]), .DIB3(db[3]), .DIB2(db[2]), .DIB1(db[1]), .DIB0(db[0]), \
    .DOA17(q[17]), .DOA16(q[16]), .DOA15(q[15]), .DOA14(q[14]), .DOA13(q[13]), .DOA12(q[12]), .DOA11(q[11]), .DOA10(q[10]), .DOA9(q[9]), .DOA8(q[8]), .DOA7(q[7]), .DOA6(q[6]), .DOA5(q[5]), .DOA4(q[4]), \
    .DOA3(q[3]), .DOA2(q[2]), .DOA1(q[1]), .DOA0(q[0]), \
    .DOB17(p[17]), .DOB16(p[16]), .DOB15(p[15]), .DOB14(p[14]), .DOB13(p[13]), .DOB12(p[12]), .DOB11(p[11]), .DOB10(p[10]), .DOB9(p[9]), .DOB8(p[8]), .DOB7(p[7]), .DOB6(p[6]), .DOB5(p[5]), .DOB4(p[4]), \
    .DOB3(p[3]), .DOB2(p[2]), .DOB1(p[1]), .DOB0(p[0])
    // word 0 is 2_1111, word 1 is 1_2345 (two cells: low 9 bits, high 9 bits), and the last word of row 3F is 3_0F0F
    localparam [319:0] ROW0 = {280'd0, 2'd0, 18'h12345, 2'd0, 18'h21111}, ROW3F = {2'd0, 18'h30F0F, 300'd0};
`define RAM #(.DATA_WIDTH_A(18), .DATA_WIDTH_B(9), .GSR("DISABLED"), .INITVAL_00(ROW0), .INITVAL_3F(ROW3F)
    DP16KD `RAM, .WRITEMODE_A("NORMAL")) n (`PORTS(qn, qb));
    DP16KD `RAM, .WRITEMODE_A("WRITETHROUGH")) w (`PORTS(qw, qx));
    DP16KD `RAM, .WRITEMODE_A("READBEFOREWRITE"), .RESETMODE("ASYNC"), .ASYNC_RESET_RELEASE("ASYNC")) r (`PORTS(qr, qx));
    DP16KD `RAM, .WRITEMODE_A("READBEFOREWRITE"), .REGMODE_A("OUTREG")) o (`PORTS(qo, qx));
    // 36 bits: A writes, B reads. With the same nets DIA is the low half and DIB the high one; the low half comes out on DOA
    wire [17:0] lo36, hi36, no36, half36; reg one = 0;
    DP16KD #(.DATA_WIDTH_A(36), .DATA_WIDTH_B(36), .GSR("DISABLED"), .INITVAL_00(ROW0)) p (`PORTS(lo36, hi36));
    DP16KD #(.DATA_WIDTH_A(36), .DATA_WIDTH_B(18), .GSR("DISABLED"), .INITVAL_00(ROW0)) h (`PORTS(no36, half36));
    // 4 bits at both: the halves of the cells of ROW0. The writes of B above reach this one too
    wire [17:0] a4, b4;
    DP16KD #(.DATA_WIDTH_A(4), .DATA_WIDTH_B(4), .GSR("DISABLED"), .WRITEMODE_A("READBEFOREWRITE"), .INITVAL_00(ROW0)) f (`PORTS(a4, b4));
    task edge_a; begin #5 ca = 1; #5 ca = 0; end endtask
    task edge_b; begin #5 cb = 1; #5 cb = 0; end endtask
    task both; begin #5 begin ca = 1; cb = 1; end #5 begin ca = 0; cb = 0; end end endtask

    // ---------------------------------------------------------------- MULT18X18D
    reg [17:0] a = 0, b = 0; reg sa = 0, sb = 0; wire [35:0] y;
`define X(n) .A``n(a[n]), .B``n(b[n]), .C``n(1'b0)
    MULT18X18D m (`X(0), `X(1), `X(2), `X(3), `X(4), `X(5), `X(6), `X(7), `X(8), `X(9), `X(10), `X(11), `X(12), `X(13), `X(14), `X(15), `X(16), `X(17), .SIGNEDA(sa), .SIGNEDB(sb), .SOURCEA(1'b0), .SOURCEB(1'b0),
        .P0(y[0]), .P1(y[1]), .P2(y[2]), .P3(y[3]), .P4(y[4]), .P5(y[5]), .P6(y[6]), .P7(y[7]), .P8(y[8]), .P9(y[9]), .P10(y[10]), .P11(y[11]), .P12(y[12]), .P13(y[13]), .P14(y[14]), .P15(y[15]), .P16(y[16]),
        .P17(y[17]), .P18(y[18]), .P19(y[19]), .P20(y[20]), .P21(y[21]), .P22(y[22]), .P23(y[23]), .P24(y[24]), .P25(y[25]), .P26(y[26]), .P27(y[27]), .P28(y[28]), .P29(y[29]), .P30(y[30]), .P31(y[31]),
        .P32(y[32]), .P33(y[33]), .P34(y[34]), .P35(y[35]));

    // ---------------------------------------------------------------- IDDRX1F
    reg sc = 0, d = 0; wire q0, q1;
    IDDRX1F i (.SCLK(sc), .RST(1'b0), .D(d), .Q0(q0), .Q1(q1));

    // ---------------------------------------------------------------- EHXPLLL: 100 MHz from 16 MHz with both sets of numbers, feedback alone on CLKOP in the second one, over a global line
    reg x = 0; always #31.25 x = ~x;
    wire c1, c2, f2, r2, l1, l2; integer n1 = 0, n2 = 0;
    EHXPLLL #(.CLKI_DIV(4), .CLKFB_DIV(25), .CLKOP_DIV(6)) pll1 (.CLKI(x), .CLKFB(c1), .RST(1'b0), .STDBY(1'b0), .CLKOP(c1), .LOCK(l1));
    EHXPLLL #(.CLKI_DIV(1), .CLKFB_DIV(25), .CLKOP_DIV(2), .CLKOS_DIV(8), .CLKOS_ENABLE("ENABLED")) pll2 (.CLKI(x), .CLKFB(r2), .RST(1'b0), .STDBY(1'b0), .CLKOP(f2), .CLKOS(c2), .LOCK(l2));
    DCCA back (.CLKI(f2), .CE(1'b1), .CLKO(r2));
    always @(posedge c1) if (l1) n1 = n1 + 1;
    always @(posedge c2) if (l2) n2 = n2 + 1;

    initial begin
        // 36 bits first: such a block writes at every edge of A by its byte enables, ADA3 to ADA0, whatever WEA says
        ab = 0; edge_b; is("36 bits, start value", {hi36, lo36}, {18'h12345, 18'h21111}); is("36 to 18 bits", half36, 18'h21111);
        aa = 14'h0010; edge_a; is("18 bits, word 1", qn, 18'h12345); is("output register, one edge late", qo, 0); edge_a; is("output register", qo, 18'h12345);
        aa = 14'h3FF0; edge_a; is("18 bits, last word", qn, 18'h30F0F);
        ab = 14'h0010; edge_b; is("9 bits, cell 2", qb[8:0], 9'h145); ab = 14'h0018; edge_b; is("9 bits, cell 3", qb[8:0], 9'h091);
        // both bytes, then one: what the port shows meanwhile
        aa = 14'h0010; edge_a; wea = 1; aa = 14'h0003; da = 18'h2AAAA; edge_a;
        is("NORMAL keeps its output", qn, 18'h12345); is("WRITETHROUGH", qw, 18'h2AAAA); is("READBEFOREWRITE", qr, 18'h21111);
        aa = 14'h0002; da = 18'h15555; edge_a; is("one byte, the old word", qr, 18'h2AAAA); is("one byte, the new one", qw, 18'h154AA & 18'h3FE00 | 18'h2AAAA & 18'h001FF);
        wea = 0; aa = 0; edge_a; is("after the write of the high byte", qn, 18'h15555 & 18'h3FE00 | 18'h2AAAA & 18'h001FF);
        cea = 0; aa = 14'h0010; edge_a; is("no clock enable", qn, 18'h15555 & 18'h3FE00 | 18'h2AAAA & 18'h001FF); cea = 1;
        // the other port, 9 bits
        web = 1; ab = 14'h0010; db = 9'h0F0; edge_b; web = 0; edge_a; is("written by B, read by A", qn, {9'h091, 9'h0F0});
        // a cell that B writes while A reads it with the same edge is unknown: every bit turned round; the other byte is right
        web = 1; db = 9'h111; both; web = 0; is("read beside a write", qn, {9'h091, ~9'h0F0}); edge_a; is("one edge later", qn, {9'h091, 9'h111});
        ocea = 0; aa = 0; edge_a; edge_a; is("output register held, one edge behind", qo, {9'h091, ~9'h0F0}); ocea = 1;
        rsta = 1; #1 is("ASYNC reset at once", qr, 0); is("SYNC reset waits", qn, 18'h15555 & 18'h3FE00 | 18'h2AAAA & 18'h001FF); edge_a; is("SYNC reset", qn, 0); rsta = 0;
        // 36 bits again
        aa = 14'h002F; da = 18'h0ABCD; db = 18'h3FEDC; edge_a; ab = 14'h0020; edge_b; is("36 bits written and read", {hi36, lo36}, {18'h3FEDC, 18'h0ABCD});
        ab = 14'h0030; edge_b; is("36 bits written, 18 read, high half", half36, 18'h3FEDC);
        aa = 14'h0021; da = 18'h3FFFF; db = 0; edge_a; edge_b; is("36 bits, lowest byte alone", {hi36, lo36}, {18'h3FEDC, 18'h0ABCD | 18'h001FF});

        // 4 bits: address 2_0 is the low half of cell 2, 2_4 its high half. The write goes to one half alone, and what the port reads meanwhile counts as unknown
        aa = 14'h0010; edge_a; is("4 bits, low half, as B wrote it", a4[3:0], 4'h1); ab = 14'h0014; edge_b; is("4 bits, high half", b4[3:0], 4'h4);
        aa = 14'h0014; wea = 1; da = 18'h00009; edge_a; wea = 0; is("4 bits, read during its own write", a4[3:0], ~4'h4 & 4'hF); edge_a; is("4 bits written", a4[3:0], 4'h9);
        ab = 14'h0010; edge_b; is("the other half as it was", b4[3:0], 4'h1);

        a = 18'h3FFFF; b = 18'h00002; #1 is("unsigned", y, 36'h7FFFE); sa = 1; #1 is("signed times unsigned", y, 36'hFFFFFFFFE); b = 18'h3FFFE; sb = 1; #1 is("signed", y, 36'd2);
        sa = 0; #1 is("unsigned times signed", y, -36'sd524286); a = 18'h20000; b = 18'h20000; sa = 1; #1 is("lowest times lowest", y, 36'h400000000); sb = 0; #1 is("lowest times unsigned", y, 36'hC00000000);

        // D is 1 at the first rising edge, 0 at the falling one after it, 1 at the next rising one: the pair (1, 0) comes with the third edge that rises after them, both bits together
        #1 d = 1; #1 sc = 1; #1 d = 0; #1 sc = 0; is("nothing yet", {q1, q0}, 0); #1 d = 1; #1 sc = 1; #0.1 is("Q0 the rising, Q1 the falling edge", {q1, q0}, 2'b01);
        #1 d = 1; #1 sc = 0; #1 d = 0; #1 sc = 1; #0.1 is("the second pair", {q1, q0}, 2'b11);

        #30000 n1 = 0; n2 = 0; #10000 is("PLL as it is, edges in 10 us", n1, 1000); is("PLL with 16 MHz at its detector", n2, 1000);
        if (bad == 0) $display("OK models of the cells, %0d cases", done); else $display("FAILED, %0d of %0d", bad, done);
        $finish;
    end
endmodule
