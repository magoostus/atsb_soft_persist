// Copyright (c) 2026 Rieger Gergő and the OpenStagebox contributors
`timescale 1ns/1ps
// Management side (MDIO) of an Ethernet PHY LAN8720A, reduced to what the gateware reads: register 1 with its link bit, which
// stays at 0 after a loss until it has been read once. Every other register gives its own number. Silent in reset and for
// other addresses, so that the pull-up makes ones.
// KIND 1 and 2 say who they are as well (registers 2 and 3) and at which speed: a LAN8720A in register 31, a KSZ8081 in 30. A KSZ8081 answers at address 0 too, whatever its own is, from each
// reset on until bit 9 of its register 0x16 is written. Two of them that say different things then drive the wire against each other: x in Icarus Verilog.
module phy_model #(parameter [4:0] ADDR = 0, parameter KIND = 0, parameter [2:0] SPEED = 6)(input nrst, input mdc, inout mdio, input link);
    localparam LAN8720A = 1, KSZ8081 = 2;
    reg lost = 1;                        // link lost since the last read of register 1
    always @(negedge link) lost = 1;
    reg out = 1, oe = 0;
    assign mdio = oe ? out : 1'bz;
    reg [31:0] pre = 0; reg [5:0] n = 0; reg [13:0] h = 0; reg [15:0] v = 0; reg act = 0;
    wire [13:0] hn = {h[12:0], mdio};
    reg everybody = 1;                   // KSZ8081: address 0 is for all
    reg wr = 0; reg [4:0] ra = 0;        // a write, and to which register
    integer writes = 0;                  // seen on the wire, for whichever address: for the bench
    wire mine = hn[9:5] == ADDR || (KIND == KSZ8081 && everybody && hn[9:5] == 0);
    function [15:0] of_kind(input [4:0] r);
        case (r)
            2: of_kind = KIND == KSZ8081 ? 16'h0022 : 16'h0007;
            3: of_kind = KIND == KSZ8081 ? 16'h1561 : 16'hC0F1;
            22: of_kind = KIND == KSZ8081 ? {6'd0, !everybody, 9'h002} : 16'd0;
            30: of_kind = KIND == KSZ8081 ? {13'h0020, SPEED} : 16'd0;
            31: of_kind = KIND == KSZ8081 ? 16'h8100 : {11'h082, SPEED, 2'b00};
            default: of_kind = {11'd0, r};
        endcase
    endfunction
    // The gateware sets its bits on the falling edge of MDC and takes ours on the rising one: they change after the rising edge.
    always @(posedge mdc or negedge nrst)
        if (!nrst) begin act <= 0; oe <= 0; pre <= 0; everybody <= 1; end
        else if (!act) begin
            pre <= {pre[30:0], mdio}; h <= hn; oe <= 0;
            if (&pre && !mdio) begin act <= 1; n <= 1; h <= 0; wr <= 0; end      // 32 ones, then the first bit of the start
        end else begin
            n <= n + 1'b1; h <= hn;
            if (n == 13) begin
                if (hn[12:10] == 3'b101) writes = writes + 1;
                if (hn[12:10] == 3'b101 && mine && KIND == KSZ8081) wr <= 1;
                else if (hn[12:10] != 3'b110 || !mine) begin act <= 0; pre <= 0; end     // 1 of the start, read, address
                ra <= hn[4:0];
                v <= hn[4:0] == 1 ? (link && !lost ? 16'h782D : 16'h7829) : KIND != 0 ? of_kind(hn[4:0]) : {11'd0, hn[4:0]};
                if (hn[12:10] == 3'b110 && mine && hn[4:0] == 1) lost <= !link;
            end
            if (n == 14 && !wr) begin oe <= #20 1; out <= #20 0; end    // second bit of the turnaround
            if (n >= 15 && n < 31 && !wr) begin out <= #20 v[15]; v <= v << 1; end
            if (n == 31) begin oe <= #20 0; act <= 0; pre <= 0; if (wr && ra == 22) everybody <= !hn[9]; end
        end
endmodule
