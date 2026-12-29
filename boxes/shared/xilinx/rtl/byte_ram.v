// Copyright (c) 2026 Rieger Gergő and the OpenStagebox contributors
// Block RAMs of 32 bits whose four bytes are written each by itself on one side, and read on the other side with another clock: 2^AW words, AW 9 or 10, a block RAM for each 512.
//
// Only for the Spartan-3A, and only where a design needs all of its 32 block RAMs (FEW_BLOCK_RAMS): elsewhere four memories of 8 bits do the same and say more clearly what is meant, but
// they take a block RAM each.
//
// The block RAMs are named one by one and not left to XST 14.7, which builds a wrong circuit from the description under SIM: it enabled the side of the processor during writes only, so every
// plain read gave an old word, and with 1,024 words it gave two bytes one write enable. In the netlist of the first SoundGrid image the program starts again for ever, and a real DL32 stayed dark with it (2026-12-28).
// No simulation of the sources can show such a thing: only one of the netlist (netgen) does.
(* keep_hierarchy = "yes" *)
module byte_ram #(parameter AW = 10)(
    input ca, input [3:0] we, input [AW-1:0] a, input [31:0] d, output [31:0] aq,          // aq: the word at `a` as it was before a write
    input cb, input [AW-1:0] b, output [31:0] q);

`ifdef SIM
    reg [31:0] aq_m = 0, q_m = 0;
    assign aq = aq_m, q = q_m;
    reg [31:0] mem [0:(1 << AW) - 1];
    wire [31:0] was = mem[a];
    always @(posedge ca) begin
        aq_m <= mem[a];
        if (we != 0) mem[a] <= {we[3] ? d[31:24] : was[31:24], we[2] ? d[23:16] : was[23:16], we[1] ? d[15:8] : was[15:8], we[0] ? d[7:0] : was[7:0]};
    end
    integer i; initial for (i = 0; i < 1 << AW; i = i + 1) mem[i] = 0;
    // The block RAM as its data sheet has it: a read within 5 ns of a write of the same word gives anything.
    realtime tw = -100, tr = -100; reg [AW-1:0] w = 0, r = 0; integer hits = 0;      // last write and read: time, word
    always @(posedge ca) if (we != 0) begin
        tw = $realtime; w = a;
        if ($realtime - tr < 5.0 && r == a) begin q_m = $random; hits = hits + 1; end
    end
    always @(posedge cb) begin
        tr = $realtime; r = b;
        if ($realtime - tw < 5.0 && w == b) begin q_m <= $random; hits = hits + 1; end else q_m <= mem[b];
    end
`else
    generate if (AW == 9) begin : one
        RAMB16BWE #(.DATA_WIDTH_A(36), .DATA_WIDTH_B(36), .WRITE_MODE_A("READ_FIRST"), .WRITE_MODE_B("READ_FIRST"), .SIM_COLLISION_CHECK("NONE")) ram (
            .CLKA(ca), .ENA(1'b1), .SSRA(1'b0), .WEA(we), .ADDRA({a, 5'b0}), .DIA(d), .DIPA(4'b0), .DOA(aq), .DOPA(),
            .CLKB(cb), .ENB(1'b1), .SSRB(1'b0), .WEB(4'b0), .ADDRB({b, 5'b0}), .DIB(32'b0), .DIPB(4'b0), .DOB(q), .DOPB());
    end else begin : two
        // 1,024 words of 18 bits each: such a port wants its two write enables twice.
        wire [31:0] a0, a1, b0, b1;
        assign aq = {a1[15:0], a0[15:0]}, q = {b1[15:0], b0[15:0]};
        RAMB16BWE #(.DATA_WIDTH_A(18), .DATA_WIDTH_B(18), .WRITE_MODE_A("READ_FIRST"), .WRITE_MODE_B("READ_FIRST"), .SIM_COLLISION_CHECK("NONE")) low (
            .CLKA(ca), .ENA(1'b1), .SSRA(1'b0), .WEA({we[1:0], we[1:0]}), .ADDRA({a, 4'b0}), .DIA({16'b0, d[15:0]}), .DIPA(4'b0), .DOA(a0), .DOPA(),
            .CLKB(cb), .ENB(1'b1), .SSRB(1'b0), .WEB(4'b0), .ADDRB({b, 4'b0}), .DIB(32'b0), .DIPB(4'b0), .DOB(b0), .DOPB());
        RAMB16BWE #(.DATA_WIDTH_A(18), .DATA_WIDTH_B(18), .WRITE_MODE_A("READ_FIRST"), .WRITE_MODE_B("READ_FIRST"), .SIM_COLLISION_CHECK("NONE")) high (
            .CLKA(ca), .ENA(1'b1), .SSRA(1'b0), .WEA({we[3:2], we[3:2]}), .ADDRA({a, 4'b0}), .DIA({16'b0, d[31:16]}), .DIPA(4'b0), .DOA(a1), .DOPA(),
            .CLKB(cb), .ENB(1'b1), .SSRB(1'b0), .WEB(4'b0), .ADDRB({b, 4'b0}), .DIB(32'b0), .DIPB(4'b0), .DOB(b1), .DOPB());
    end endgenerate
`endif
endmodule
