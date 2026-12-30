// Copyright (c) 2026 Norman Alié and the OpenStagebox contributors
// SD16 port: Rieger Gergő
// Audio packets to both networks. In place of the transmit half of ../../base/sd16/rtl/audio/audio.v.
//
// ONE SENDER FOR BOTH PORTS: a packet leaves through both at the same instant, bit by bit. Only a few bytes of the header differ (tx_head_b.v; byte 8, the
// third of our own address, is made here), and so does the check sequence, which each port works out for itself. So the second network costs no time: all that is
// said below about rounds holds as it is. A flow says with its size through which ports its packets go; a port that is left out is silent meanwhile.
//
// A packet: 43 bytes written by the processor (Ethernet, IPv4 with its checksum, UDP without one, the constant 0x02), the second and
// the sample number of its first sample (4 bytes each), then for each sample time all slots, 24 bits each, all of it high byte
// first. Second and sample are the only bytes of the head that change, and the checksum of IPv4 does not cover them.
//
// Every 8 samples audio.v starts a round. The flows are looked at in turn, and those of 16 samples only every second time: a packet
// ends with a sample whose number, counted through all seconds, plus 1, is a multiple of the size. So the pace is the same at every
// rate. 44,100 is no multiple of 8 and 88,200 none of 16: there a packet may go on into the next second, and what it carries is the
// second and the sample of its first sample. They are noted when that sample comes, one note for every 8 samples and for as long as the
// samples themselves are kept: 32 of them.
//
// Rounds that come while one is under way are counted and wait, 3 at most: they are 8 samples apart, so the number of the last one tells
// which they are. Above 48 kHz two do: a round of packets of 16 samples behind a frame of the processor may last longer than 16 samples.
// There is time for all of them as long as txflow.c keeps to what docs/interfaces.md allows for the flows together at each rate.
//
// The settings of a flow lie in the block RAM of the samples (input_ring.v). Its size is read again right before its packet starts,
// and with it the ports, the rest while it leaves: a flow that is switched off ends with its packet, and a header must not be rewritten during
// the 5 us in which it goes out (docs/interfaces.md, order of writing).
//
// The packet as it leaves, bytes after the SFD (the same as in audio_rx.v):
//
//    0..42  written by the processor for each flow (fw/txflow.c): Ethernet 14, IPv4 20, UDP 8, then 02
//   43..46  second       47..50  sample in it       both of the first sample
//   51..    slots x samples x 3 bytes             then 4 bytes FCS and 12 bytes of gap
//
// Four states: FREE waits for a round; LOOK reads the size of flow f and passes over what is not due; WAIT holds the transmitter of the processor back until its frame is
// out; SEND shifts out PRE, DATA, FCS, GAP. Then the next flow, 0 to 7.
//
// Another FPGA:
//  - Plain logic but for `notes`, 4 words of LUT RAM. The pads are in top.v, not here.
//  - The rhythm is the thing to keep: a byte lasts 8 cycles of `clk` (100 MHz, 2 bits every other cycle) and the address, the block RAM and its double read need 6 of
//    them. With RMII from a 50 MHz clock a byte lasts 4 cycles: then read one byte further ahead, or make the double read of input_ring.v unnecessary.
//  - For MII or RGMII keep the preparation of the bytes (`bnext`, `take`, `next`) and replace the last stage, `bcur` shifted out by 2 bits, `dib` counting them.
//  - The line sets the limit of channels, not the FPGA: all flows together may have 32 slots up to 48 kHz and some 20 at 96 (docs/interfaces.md, section 5).
//    32 inputs: IW = 5. `ch` and the address in input_ring.v have a bit more then, and the slot setting too (aud_tx_slot() in fw/hal.h). The S32 is built so.
//  - One network only: leave out what is `_b`, and `due` looks at `h` 4:0 only.
//  - `date` and `when_` cross from the slower clock like the times in audio_rx.v: `go` is a toggle with a synchroniser, they stand still for 8 samples.
module audio_tx #(parameter IW = 4)(      // bits of the number of an input: 4 for 16, 5 for 32
    input clk, input en,                 // 100 MHz, one cycle of two: the outputs change with `en` (eth_txq.v)
    input on,                            // no packet starts at 0; one under way ends properly
    input on_b,                          // the same for port B alone
    input c16, input head_we, input [2:0] head_f, input [5:0] head_n, input [7:0] head_d,          // settings of port B (tx_head_b.v)
    input go, input [4:0] date,          // a round (toggle), place of its last sample in the ring; stable until the next one
`ifdef DL32_LL
    input note, input [2:0] na, input [48:0] when_,         // {second, sample in it} of the first of 8 samples, whose place
`else
    input note, input [1:0] na, input [48:0] when_,         // {second, sample in it} of the first of 8 samples, whose place
`endif
                                                                       // in the ring is 8 x na
    output reg [IW+4:0] ra = 0, input [7:0] h, input [23:0] s,            // input_ring.v
    input idle, output reg hold = 0,     // transmitter of the processor: held back, and free
    output reg txen = 0, output reg [1:0] txd = 0, output reg txen_b = 0, output reg [1:0] txd_b = 0,
    output reg sent = 0);                // toggles at the end of each packet

    `include "crc2b_function.v"
    localparam FREE = 0, LOOK = 1, WAIT = 2, SEND = 3;
    localparam PRE = 0, DATA = 1, FCS = 2, GAP = 3;
    localparam [5:0] HEAD = 6'd43, BODY = 6'd51;

    reg [2:0] gos = 0;
`ifdef DL32_LL
    // Three independent cursors. Each counts rounds including the one
    // in progress. Return to the shortest packet at frame boundaries.
    reg [2:0] q4 = 0, q8 = 0, q16 = 0;
    reg [4:0] d4 = 0, d8 = 0, d16 = 0;
    reg [2:0] f4 = 0, f8 = 0, f16 = 0;
    reg [1:0] pass = 0;
    wire [2:0] pend = q4 | q8 | q16;
`else
    reg [1:0] pend = 0; reg [4:0] ldate = 0;             // rounds that wait, last sample of the last one
`endif
    reg [4:0] cdate = 0;                 // last sample of the round under way
    reg [1:0] st = FREE;
    wire come = gos[2] != gos[1], begins = st == FREE && pend != 0 && on;
    reg [2:0] f = 0;                     // its current flow
    reg [2:0] w = 0;                     // time for the ring to answer
    // The packet
    reg [1:0] seg = GAP; reg [3:0] sc = 0; reg [1:0] dib = 0;          // part, byte in it, dibit in that
    reg [31:0] crc = 0, crc_b = 0;
    reg [7:0] bcur = 0, bnext = 0, bcur_b = 0, bnext_b = 0; reg blast = 0;
    reg to_a = 0, to_b = 0;              // it leaves through port A, through port B
`ifdef DL32_LL
    reg four = 0; reg size = 0; reg [3:0] slots = 0;   // 16 samples; channels
`else
    reg size = 0; reg [3:0] slots = 0;   // 16 samples; channels
`endif
    reg [5:0] ni = 0;                    // rank of the byte being prepared, BODY from there on
    reg [1:0] ps = 0;                    // its place in the sample
    reg [23:0] scur = 0; reg last = 0;   // that sample; it is the last one
    // The sample after it, prepared: its slot, its place in time, its input
    reg [2:0] sl = 0; reg [3:0] n = 0; reg [4:0] t = 0;
    reg [3:0] pw = 0; reg son = 0; reg [IW-1:0] ch = 0;
    // `h`: the size of flow f; bit 5: on port B too, bit 6: not on port A
    wire want_b = h[5] && on_b;
`ifdef DL32_LL
    // Bit 7 requests four samples. Otherwise bit 4 selects 16 vs 8.
    wire due = h[3:0] != 0 && (!h[6] || want_b) &&
               (h[7] ? pass == 0 : h[4] ? pass == 2 : pass == 1);
    wire urgent = (pass != 0 && q4 != 0) || (pass == 2 && q8 != 0);
    wire advance = (st == LOOK && w == 7 && (!due || !on)) ||
                   (st == SEND && en && seg == GAP && dib == 3 && sc == 11);
    wire wrap = advance && f == 7;
    wire push4 = come && on, push8 = push4 && date[2], push16 = push8 && date[3];
`else
    wire due = h[3:0] != 0 && (!h[4] || cdate[3]) && (!h[6] || want_b);
`endif
    wire step = en && dib == 2'd3;
    // Decided in the cycle before `en`, since nothing that they look at changes in it: at once, these were the longest path of the audio.
    wire ends = dib == 2'd3 && (seg == PRE ? sc == 4'd7 : seg == DATA && !blast);
    reg next1 = 0, take1 = 0;
    always @(posedge clk) begin next1 <= ends; take1 <= ends && (ni == BODY - 1'b1 || (ni == BODY && ps == 2'd2)); end
    wire next = en && next1;             // the next byte is taken now
    wire take = en && take1;             // and the one after it starts a sample
`ifdef DL32_LL
    wire [3:0] nmax = four ? 4'd3 : size ? 4'd15 : 4'd7;
`else
    wire [3:0] nmax = size ? 4'd15 : 4'd7;
`endif

`ifdef DL32_LL
    (* ram_style = "distributed" *) reg [48:0] notes [0:7];
`else
    (* ram_style = "distributed" *) reg [48:0] notes [0:3];
`endif
`ifdef SIM
`ifdef DL32_LL
    integer i; initial for (i = 0; i < 8; i = i + 1) notes[i] = 0;
`else
    integer i; initial for (i = 0; i < 4; i = i + 1) notes[i] = 0;
`endif
`endif
    always @(posedge c16) if (note) notes[na] <= when_;
    wire [31:0] sec; wire [16:0] smp;
`ifdef DL32_LL
    assign {sec, smp} = notes[t[4:2]];   // of this packet: `t` stands at its first sample until byte 50 has been taken
`else
    assign {sec, smp} = notes[t[4:3]];   // of this packet: `t` stands at its first sample until byte 50 has been taken
`endif

    wire other; wire [7:0] hb;           // the byte is another one on port B
    tx_head_b head_b (.c16(c16), .we(head_we), .wf(head_f), .wn(head_n), .wd(head_d), .clk(clk), .f(f), .n(ni), .other(other), .q(hb));

    // A byte lasts 8 cycles. Address, block RAM and its check take 6, the byte is then ready in the seventh.
    reg [7:0] tb = 0;
    always @(posedge clk) begin
        ra <= st != SEND ? {f, 6'd56} : ni < HEAD ? {f, ni} : pw[3] ? {t, ch} : {f, 3'b110, sl};
        case (ni[2:0])                   // 43 to 50
            3'd3: tb <= sec[31:24];
            3'd4: tb <= sec[23:16];
            3'd5: tb <= sec[15:8];
            3'd6: tb <= sec[7:0];
            3'd0: tb <= {7'd0, smp[16]};
            3'd1: tb <= smp[15:8];
            3'd2: tb <= smp[7:0];
            default: tb <= 8'h00;
        endcase
        bnext <= ni < HEAD ? h : ni == BODY ? scur[23:16] : tb;
        bnext_b <= ni < HEAD ? (other ? hb : ni == 6'd8 ? h ^ 8'h03 : h) : ni == BODY ? scur[23:16] : tb;     // 8'h03: MAC_B_XOR in fw/hal.h
        // The input of the slot, then its sample: 15 cycles of the 24 that a sample lasts.
        if (pw != 4'd15) pw <= pw + 1'b1;
        if (pw == 4'd7) {son, ch} <= h[IW:0];
        if (next) begin
            if (ni != BODY) ni <= ni + 1'b1;
            if (ni == HEAD - 1'b1) pw <= 0;
            ps <= ps + 1'b1; scur <= {scur[15:0], 8'h00};
        end
        if (take) begin
            ps <= 0; scur <= son ? s : 24'h0;
            last <= sl == slots[2:0] - 3'd1 && n == nmax;
            pw <= 0;
            if (sl == slots[2:0] - 3'd1) begin sl <= 0; n <= n + 1'b1; t <= t + 1'b1; end else sl <= sl + 1'b1;
        end
        if (st == WAIT) begin
            ni <= 0; ps <= 0; sl <= 0; n <= 0; last <= 0;
`ifdef DL32_LL
            t <= cdate - {1'b0, h[7] ? 4'd3 : h[4] ? 4'd15 : 4'd7};
`else
            t <= cdate - {1'b0, h[4] ? 4'd15 : 4'd7};
`endif
        end
    end

    always @(posedge clk) begin
        gos <= {gos[1:0], go};
        if (en) begin
            dib <= dib + 1'b1;
            if (dib == 2'd3) sc <= sc + 1'b1;
        end
        case (st)
            FREE: begin
                f <= 0; w <= 0;
`ifdef DL32_LL
                if (begins) begin
                    st <= LOOK;
                    if (q4 != 0) begin
                        pass <= 0; f <= f4; cdate <= d4 - {q4 - 3'd1, 2'b00};
                    end else if (q8 != 0) begin
                        pass <= 1; f <= f8; cdate <= d8 - {q8[1:0] - 2'd1, 3'b000};
                    end else begin
                        pass <= 2; f <= f16; cdate <= d16 - {~q16[0], 4'b0000};
                    end
                end
`else
                if (begins) begin cdate <= ldate - {pend - 2'd1, 3'b000}; st <= LOOK; end
`endif
                else hold <= 0;
            end
            LOOK: begin
                w <= w + 1'b1;
                if (w == 3'd7) begin
                    if (due && on) st <= WAIT;
                    else if (f == 3'd7 || !on) st <= FREE;
                    else f <= f + 1'b1;
                end
            end
`ifdef DL32_LL
            WAIT: if (urgent && on) begin st <= FREE; w <= 0; end else if (en) begin
`else
            WAIT: if (en) begin
`endif
                if (!hold) hold <= 1;    // first hold the other transmitter, then wait for the end of its frame
                else if (idle) begin
`ifdef DL32_LL
                    four <= h[7]; size <= h[4]; slots <= h[3:0]; to_a <= !h[6]; to_b <= want_b;
`else
                    size <= h[4]; slots <= h[3:0]; to_a <= !h[6]; to_b <= want_b;
`endif
                    seg <= PRE; sc <= 0; dib <= 0; crc <= 32'hFFFFFFFF; crc_b <= 32'hFFFFFFFF;
                    st <= due && on ? SEND : LOOK;
                end
                w <= 0;
            end
            SEND: if (en) case (seg)
                PRE: begin
                    txen <= to_a; txd <= {sc == 4'd7 && dib == 2'd3, 1'b1} & {2{to_a}};
                    txen_b <= to_b; txd_b <= {sc == 4'd7 && dib == 2'd3, 1'b1} & {2{to_b}};
                    if (next) seg <= DATA;
                end
                DATA: begin
                    txd <= bcur[1:0] & {2{to_a}}; crc <= crc2b(crc, bcur[1:0]);
                    txd_b <= bcur_b[1:0] & {2{to_b}}; crc_b <= crc2b(crc_b, bcur_b[1:0]);
                    if (step && blast) begin seg <= FCS; sc <= 0; end
                end
                FCS: begin
                    txd <= ~crc[1:0] & {2{to_a}}; crc <= {2'b00, crc[31:2]};
                    txd_b <= ~crc_b[1:0] & {2{to_b}}; crc_b <= {2'b00, crc_b[31:2]};
                    if (step && sc == 4'd3) begin seg <= GAP; sc <= 0; sent <= ~sent; end
                end
                GAP: begin               // 12 bytes
                    txen <= 0; txd <= 0; txen_b <= 0; txd_b <= 0;
`ifdef DL32_LL
                    if (step && sc == 4'd11) begin w <= 0; st <= FREE; end
`else
                    if (step && sc == 4'd11) begin f <= f + 1'b1; w <= 0; st <= f == 3'd7 ? FREE : LOOK; end
`endif
                end
            endcase
        endcase
        if (next) begin bcur <= bnext; bcur_b <= bnext_b; blast <= ni == BODY && ps == 2'd2 && last; end
        else if (en) begin bcur <= {2'b00, bcur[7:2]}; bcur_b <= {2'b00, bcur_b[7:2]}; end
`ifdef DL32_LL
        if (push4) d4 <= date;
        if (push8) d8 <= date;
        if (push16) d16 <= date;
        if (!on) begin
            q4 <= 0; q8 <= 0; q16 <= 0;
            f4 <= 0; f8 <= 0; f16 <= 0;
        end else begin
            if (push4 != (wrap && pass == 0)) q4 <= push4 ? q4 + 1'b1 : q4 - 1'b1;
            if (push8 != (wrap && pass == 1)) q8 <= push8 ? q8 + 1'b1 : q8 - 1'b1;
            if (push16 != (wrap && pass == 2)) q16 <= push16 ? q16 + 1'b1 : q16 - 1'b1;
            if (advance) case (pass)
                0: f4 <= f + 1'b1;
                1: f8 <= f + 1'b1;
                2: f16 <= f + 1'b1;
                default: ;
            endcase
        end
`else
        if (come) ldate <= date;
        if (come != begins) pend <= come ? pend + 1'b1 : pend - 1'b1;
        if (!on) pend <= 0;
`endif
    end
endmodule
