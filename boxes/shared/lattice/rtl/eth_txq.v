// Copyright (c) 2026 Norman Alié and the OpenStagebox contributors
// Copyright (c) 2026 S32 AoIP port contributors
// Queue of the processor to the network on an ECP5: in place of base/sd16/rtl/eth/eth_txq.v, with the same ports, for EXT = 1 only (the frame lies in the RAM of the
// processor) and without the time stamp in the frame, which the AoIP program does not ask for. Same frames, to the cycle: ../sim/eth_txq_tb.v.
//
// Why another one: a block RAM of the ECP5 needs 4.3 ns to answer, and word, byte, dibit and check sum in one cycle of 100 MHz are then too much. `en` is high every
// other cycle, so the next word is asked for a cycle earlier and the dibit has a register in the cycle between. As in the S32 port.
module eth_txq #(parameter EXT = 1)(
    input cclk, input we, input [8:0] waddr, input [31:0] wdata,                     // not used
    input send, input [10:0] len, input [9:0] stamp, output busy,                    // stamp: not used
    input [31:0] mt, input mtt,                                                      // not used
    input clk, input en, input hold, output idle,
    output reg txen = 0, output reg [1:0] txd = 0, output reg [15:0] n_sent = 0,
    output [8:0] raddr, input [31:0] rdata);         // the word `raddr`, one `clk` later

    `include "crc2b_function.v"
    reg req = 0;                         // toggles at each request
    reg ack = 0;                         // toggles at each frame sent (RMII side)
    reg [10:0] lenr = 0;
    reg [1:0] ack_s = 0;
    assign busy = req != ack_s[1];
    always @(posedge cclk) begin
        if (send && !busy) begin req <= ~req; lenr <= len; end
        ack_s <= {ack_s[0], ack};
    end

    // ---------------------------------------------------------------- RMII side
    reg [2:0] req_s = 0;
    reg [13:0] k = 0;                    // current dibit
    reg act = 0;
    reg [5:0] gap = 0;
    reg [31:0] crc = 0;
    reg [10:0] L = 0;                    // data bytes, padding included
    reg [10:0] lr = 0;                   // length given
    wire [13:0] kd = k - 14'd32;
    wire [10:0] bidx = kd[12:2];
    wire [13:0] kdn = k + 14'd1 - 14'd32;                // of the next dibit
    assign raddr = kdn[12:4];
    assign idle = !act && gap == 0;
    wire [7:0] b = (bidx < lr) ? (rdata >> {bidx[1:0], 3'b000}) : 8'h00;
    wire [1:0] dd = b >> {kd[1:0], 1'b0};
    reg [1:0] dd_r = 0;
    always @(posedge clk) if (!en) dd_r <= dd;
    wire [13:0] kf = 14'd32 + {1'b0, L, 2'b00};          // start of the FCS
    wire [13:0] kfo = k - kf;
    wire [31:0] ncrc = ~crc;
    wire [1:0] df = ncrc >> {kfo[3:0], 1'b0};

    always @(posedge clk) begin
        req_s <= {req_s[1:0], req};
        if (en) begin
            if (!act) begin
                txen <= 0; txd <= 0;
                if (gap != 0) gap <= gap - 1'b1;         // gap of 12 bytes between frames
                else if (req_s[2] != ack && !hold) begin
                    act <= 1; k <= 0; crc <= 32'hFFFFFFFF;
                    lr <= lenr; L <= (lenr < 11'd60) ? 11'd60 : lenr;
                end
            end else begin
                k <= k + 1'b1;
                txen <= 1;
                if (k < 31) txd <= 2'b01;
                else if (k == 31) txd <= 2'b11;
                else if (k < kf) begin txd <= dd_r; crc <= crc2b(crc, dd_r); end
                else if (k < kf + 14'd16) txd <= df;
                else begin
                    txen <= 0; txd <= 0; act <= 0; gap <= 6'd48;
                    ack <= ~ack; n_sent <= n_sent + 1'b1;
                end
            end
        end
    end
endmodule
