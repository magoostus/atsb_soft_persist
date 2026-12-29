// Copyright (c) 2026 Norman Alié and the OpenStagebox contributors
// SD16 port: Rieger Gergő
// SoundGrid audio path, entirely in hardware: the processor only configures it.
//
// Packet format (stream.audio, recorded with LV1 16.5): Ethernet header, SoundGrid header of 22 bytes (service 1 to
// 1, opcode 0), configuration token (bytes 28 to 31 of the frame), sample counter of the first sample (40 to 43),
// samples per packet (44, 45), stream number (46, 47), then the samples as little-endian 32-bit floats, channel by
// channel. 8, 16 or 32 samples per packet (FPP), chosen per stream by the processor (register 18): LV1 picks them
// from the network buffer of its server (40 and 56: 8; 80 and 112: 16; 160 and 224: 32); the SoundGrid driver of the
// PC stays at 32, hence mixed sizes.
//
// Reception (clk domain, 100 MHz): a packet addressed to us is kept if its token is that of an open receive set and if (source
// address, stream number, FPP) is in the table of the 4 streams of that set. Each sample is stored as it is in the jitter buffer,
// at the address {output, date}: the date is the master counter, so the order and the delay of arrival do not matter.
// The samples of a packet wait in `sb` until eth_rxq has checked the CRC of the frame, then go to the jitter
// buffer; a damaged packet is dropped and counted. The last word of a frame is its check sequence: it is never given to the copy. A slot is emptied once played, and also says which lap of 256 dates
// its sample is for: one that came after its date would else be played 256 dates later. A sample that never came or
// came too late is replaced by the previous output fading to zero, and what comes after it fades in (level.v).
// Losses and time to spare of each stream: rx_stat.v.
//
// SAFETY. There are two receive sets, each with its token, its table of streams, their packet sizes and its map, for the configuration that plays and for
// the next one. The token of a packet says which of them it goes through, from its header to the jitter buffer, so a packet of one configuration can never be placed by the map of another: with
// one map that was written while packets came, an output played the wrong channel for a packet, or a check sequence, which is full scale half of the time. Both are open around the
// date of a switch, when packets of both still come. A set is closed from the moment in which the program chooses it (register 30) until it writes its token, and what
// was on its way through it is dropped.
//
// Playback (c16 domain): at each sample, output c plays the slot of date (master counter - lat; lat < 256 - the
// largest FPP received: 256 dates hold the same 1.7 ms of delay at 96 kHz, 160 samples, as 80 at 48 kHz). An output
// that has received nothing for 255 samples is silent.
//
// Transmission: at each sample the 16 inputs are converted to float and stored; every 8 dates, each of the 4 transmit
// streams, if it is on and if its FPP divides the next date, leaves in its turn: 48 bytes of header prepared by the
// processor (the date is inserted), then the listed channels. Rounds that come while one is being sent wait
// their turn, up to 7. At 96 kHz a round comes every 83 us, while 16 channels of 32 samples take 175 us on the
// wire and a control frame of the processor up to 123 us before them: with a single place, a round was lost.
// The transmit buffer keeps the last 128 dates of each input: the first date of a packet is overwritten 128 - FPP
// samples after the packet is ready, at worst 96 samples or 1 ms at 96 kHz. 7 rounds late is 56 samples: what is
// sent is never overwritten.
//
// SD16: 16 inputs, 8 analogue outputs, and outputs 9 to 12, digital (aes3_tx.v). These have a playback memory of their own
// (play_bank.v) and the same date, so the same delay up to here. A transmitted stream carries up to 16 channels: LV1 asks for
// the 16 inputs as 11 + 5, and for 12 of them as 10 + 2 (seen on a unit). The firmware refuses what does not fit in an Ethernet frame.
//
// Between the converters and the network, both ways, each sample goes through level.v: trim of the inputs, level of the
// outputs. That and the float <-> 24-bit conversions are done at 16 MHz, where time is not short.
// Written for XST (Spartan-3A): no write with a variable index into a vector, memories described after the block RAM
// templates, initial content in simulation only.
//
// WIDE_AUDIO (macro): the same block for a box with 32 inputs and 16 outputs (DL32), with 8 transmit streams of up to 32 channels each, because LV1 asks for 32 inputs in three
// streams and a recorder for three more. FEW_BLOCK_RAMS beside it: on an FPGA with 32 block RAMs. The jitter buffer and the transmit buffer then hold the samples as 24 bits and not as floats, so
// each takes 6 of them instead of 8. The same two functions make the same numbers of them, only on the other side of the memory and in steps, because 100 MHz leave no time for one.
// The headers lie in LUTs. What is different in both: the sizes below, where the settings of the transmit streams lie (in memories, see the registers), and the
// sequence, 64 steps instead of 40. Outputs 9 to 16 take the place of the digital ones, `aes`. All else is one text, so a repair here is one for every box.
`ifdef WIDE_AUDIO
`define AU_ADC 767                       // last bit of `adc`
`define AU_FAR 191                       // last bit of `aes`
`define AU_REG 6                         // last bit of a register number
`define AU_LOW && reg_a[6:5] == 2'd0     // the registers that both have
`define AU_IN 5                          // bits of an input or output number
`define AU_TCH 5                         // last bit of the channel count of a transmit stream
`define AU_SLOT 2                        // last bit of a transmit stream number
`define AU_STREAMS 7                     // last transmit stream
`define AU_MAP 255                       // last place of the reception map, both sets
`define AU_LAST_IN 7'd31                 // step of the last input
`define AU_NONE 6'd0
`define AU_LAST 3'd7                     // last transmit stream, as it is compared
`else
`define AU_ADC 383
`define AU_FAR 95
`define AU_REG 4
`define AU_LOW
`define AU_IN 4
`define AU_TCH 4
`define AU_SLOT 1
`define AU_STREAMS 3
`define AU_MAP 127
`define AU_LAST_IN 6'd15
`define AU_LAST 2'd3
`define AU_NONE 5'd0
`endif
module audio (
    input c16,
    input tick, input [31:0] st,         // one sample; local counter
    // registers (processor)
    input reg_we, input reg_re, input [`AU_REG:0] reg_a, input [31:0] reg_wd, output reg [31:0] reg_rd = 0,
    // converters: inputs taken and outputs given at each tick (24 signed bits per channel)
    input [`AU_ADC:0] adc, output [191:0] dac,
    output busy,                         // the inputs are being read: adc must not change
    input spare_rd, output [31:0] spare, // time to spare of the received streams, read by the processor: rx_stat.v
    input trims,                         // preamps released: the inputs follow their digital trim
    input quiet,                         // inputs silent: the converter link does not work (soc.v)
    input restart,                       // the processor is in its reset: no more audio packets, 48 V goes off now and nobody can mute it
    output [`AU_FAR:0] aes, output reg [1:0] aes_rate = 2'd1,     // outputs 9 to 12, given with `dac`; what aes3_tx.v says of the rate
    // RMII
    input clk, input rx_en, input rx_dv, input [1:0] rx_d, input [47:0] mac,
    input rx_end, input rx_ok,           // end of each frame, CRC right (eth_rxq)
    input tx_en, input txq_idle, output reg tx_hold = 0,
    output reg txen = 0, output reg [1:0] txd = 0,
    // master counter for other domains: value, and a toggle at each change (c16)
    output reg [31:0] mtx = 0, output reg mtt = 0);


    function [31:0] crc2b(input [31:0] c, input [1:0] b);
        reg [31:0] x;
        begin
            x = c;
            x = (x >> 1) ^ ((x[0] ^ b[0]) ? 32'hEDB88320 : 32'h0);
            x = (x >> 1) ^ ((x[0] ^ b[1]) ? 32'hEDB88320 : 32'h0);
            crc2b = x;
        end
    endfunction

    // Single-precision float to 24 signed bits (1.0 = full scale, saturated).
    function [23:0] f2s(input [31:0] f);
        reg [7:0] e; reg [23:0] m; reg [7:0] sh; reg [23:0] v;
        begin
            e = f[30:23]; m = {1'b1, f[22:0]}; sh = 8'd127 - e;
            if (e >= 8'd127) v = 24'h7FFFFF;
            else if (sh > 8'd23) v = 24'h0;
            else v = m >> sh[4:0];
            f2s = f[31] ? -v : v;
        end
    endfunction

    // 24 signed bits to float (cascaded priority of the first 1, no loop).
    function [31:0] s2f(input [23:0] s);
        reg [23:0] a; reg [4:0] lz; integer k;
        begin
            a = s[23] ? -s : s;
            lz = 5'd0;
            for (k = 0; k < 24; k = k + 1) if (a[k]) lz = 23 - k;
            a = a << lz;
            s2f = (s == 0) ? 32'h0 : {s[23], 8'd127 - {3'b0, lz}, a[22:0]};
        end
    endfunction

    // ---------------------------------------------------------------- registers (W: write, R: read)
    //  0 W: bit 0 reception, bits 23:8 test signal on input i
    //  1 W: offset (master counter = st + offset)
    //  2 W: [7:0] playback delay
    //  3 W: token of the receive set chosen by 30, and opens it
    //  4 to 7 W: received stream i of that set: bit 31 valid, [30:24] stream number, [23:0] end of the source address. Clears its counts (4 to 7 R)
    //  8 to 11 W: transmit streams 0 to 3: bit 5 on, [4:0] number of channels (0: header only, 60 bytes)
    //   Off leaves the number as it was: the 100 MHz side may still take it for a packet that starts at this moment.
    // 12 W: reception map of that set {stream[1:0], position[3:0], valid, output[2:0]}; bit 10 is output[3]
    // 13 W: transmit header byte {stream[1:0], rank[5:0], byte[7:0]}
    // 14 to 17 W: transmit streams 0 to 3, inputs of channels 1 to 8 (8 x 4 bits); 19 to 22 W: of channels 9 to 16
    // 18 W: samples per packet, 2 bits per stream (0: 8, 1: 16, 2: 32; 3 counts as 1):
    //   [7:0] transmit streams 0 to 3, [15:8] received streams 0 to 3 of the receive set chosen; at start-up, 16 everywhere
    // 23 to 26 W: transmit streams 0 to 3, silent channels (16 bits)
    // 27 W: digital level {channel[20:16], gain[15:0]}: inputs 0 to 15, outputs 16 to 27; 8192 is 0 dB (level.v)
    // 28 W: rate said by the digital outputs (aes3_tx.v)
    // 29 W: bit 0: 24 to 27 R give the peaks of outputs 9 to 12 instead of 1 to 4
    // 30 W: bit 0: the receive set that 3 to 7, 12 and 18 write from now on. It is closed until its token is written (3)
    // WIDE_AUDIO: 8 to 11, 14 to 17 and 19 to 26 are not there. Instead:
    // 40 to 47 W: transmit streams 0 to 7: bit 6 on, [5:0] number of channels
    // 64 to 127 W: {stream[2:0], n[2:0]}: channels 4n+1 to 4n+4 of it, a byte each: bit 7 silent, [4:0] input
    // 12 W: {stream[1:0], position[4:0], valid, output[2:0]}, bit 11 is output[3];  13 W: {stream[2:0], rank[5:0], byte[7:0]}
    // 18 W: [15:0] transmit streams, [23:16] received streams;  27 W: channel[21:16], inputs 0 to 31, outputs 32 to 47
    // 8 to 31 R: peaks of channels 0 to 23, or 24 to 47 with 29 W at 1
    //
    //  0 R: packets received [31:16] and sent [15:0]
    //  1 R: damaged packets received, dropped
    //  2 R: gaps heard: an output ran out of samples then played again (loss or delay)
    //  3 R: cuts to digital silence inside good packets (cut_watch.v), its outputs and longest since the last read
    //  4 to 7 R: received stream i, since the last read: [31:16] gaps, [15:0] packets lost, damaged or late
    //  8 to 31 R: peaks since the last read: 8 to 15 inputs 9 to 16, 16 to 23 inputs 1 to 8, 24 to 31 outputs 1 to 8 (29 W). A
    //   write to these addresses does not touch the peaks
    reg [23:0] ctl = 0;
    reg [31:0] off = 0, token0 = 0, token1 = 0;
    reg set = 0; reg [1:0] open = 0;     // the receive set that is written, and which are open
    reg [7:0] lat = 8'd48;
`ifdef WIDE_AUDIO
    reg [15:0] tlg = 16'h5555;
`else
    reg [7:0] tlg = 8'h55;               // samples per packet of each stream: 8 << lg
`endif
    reg [7:0] rlg0 = 8'h55, rlg1 = 8'h55;                // the same of the received streams, for each set
    function [1:0] lgv(input [1:0] v); lgv = v == 2'd3 ? 2'd1 : v; endfunction
    function [7:0] fppof(input [1:0] g); fppof = g == 2'd0 ? 8'd8 : g == 2'd1 ? 8'd16 : 8'd32; endfunction
`ifdef WIDE_AUDIO
    reg [`AU_STREAMS:0] tonr = 0;                        // transmit streams on
    reg [47:0] tnum = 0;                                 // channels of each
    (* ram_style = "distributed" *) reg [31:0] tmap [0:63];
    integer qt;
    always @(posedge c16) begin
        if (reg_we && reg_a[6]) tmap[reg_a[5:0]] <= reg_wd;
        if (reg_we) begin
            for (qt = 0; qt < 8; qt = qt + 1) if (reg_a == 40 + qt) begin
                tonr[qt] <= reg_wd[6];
                if (reg_wd[6]) tnum[6*qt +: 6] <= reg_wd[5:0];
            end
        end else if (restart) tonr <= 0;
    end
`else
    reg [31:0] tcfg0 = 0, tcfg1 = 0, tcfg2 = 0, tcfg3 = 0;
    reg [31:0] tch0 = 0, tch1 = 0, tch2 = 0, tch3 = 0;   // channels 9 to 16
    reg [15:0] tsl0 = 0, tsl1 = 0, tsl2 = 0, tsl3 = 0;   // silent channels
    reg [5:0] tctl0 = 0, tctl1 = 0, tctl2 = 0, tctl3 = 0;
`endif
    always @(posedge c16) if (reg_we) begin
        case (reg_a)
            5'd0: ctl <= reg_wd[23:0];
            5'd1: off <= reg_wd;
            5'd2: lat <= reg_wd[7:0];
            5'd3: if (set) begin token1 <= reg_wd; open[1] <= 1; end else begin token0 <= reg_wd; open[0] <= 1; end
            5'd30: begin set <= reg_wd[0]; if (reg_wd[0]) open[1] <= 0; else open[0] <= 0; end
`ifndef WIDE_AUDIO
            5'd8: begin tctl0[5] <= reg_wd[5]; if (reg_wd[5]) tctl0[4:0] <= reg_wd[4:0]; end
            5'd9: begin tctl1[5] <= reg_wd[5]; if (reg_wd[5]) tctl1[4:0] <= reg_wd[4:0]; end
            5'd10: begin tctl2[5] <= reg_wd[5]; if (reg_wd[5]) tctl2[4:0] <= reg_wd[4:0]; end
            5'd11: begin tctl3[5] <= reg_wd[5]; if (reg_wd[5]) tctl3[4:0] <= reg_wd[4:0]; end
            5'd14: tcfg0 <= reg_wd;
            5'd15: tcfg1 <= reg_wd;
            5'd16: tcfg2 <= reg_wd;
            5'd17: tcfg3 <= reg_wd;
            5'd19: tch0 <= reg_wd;
            5'd20: tch1 <= reg_wd;
            5'd21: tch2 <= reg_wd;
            5'd22: tch3 <= reg_wd;
            5'd23: tsl0 <= reg_wd[15:0];
            5'd24: tsl1 <= reg_wd[15:0];
            5'd25: tsl2 <= reg_wd[15:0];
            5'd26: tsl3 <= reg_wd[15:0];
`endif
            5'd18: begin
`ifdef WIDE_AUDIO
                tlg <= {lgv(reg_wd[15:14]), lgv(reg_wd[13:12]), lgv(reg_wd[11:10]), lgv(reg_wd[9:8]),
                        lgv(reg_wd[7:6]), lgv(reg_wd[5:4]), lgv(reg_wd[3:2]), lgv(reg_wd[1:0])};
                if (set) rlg1 <= {lgv(reg_wd[23:22]), lgv(reg_wd[21:20]), lgv(reg_wd[19:18]), lgv(reg_wd[17:16])};
                else rlg0 <= {lgv(reg_wd[23:22]), lgv(reg_wd[21:20]), lgv(reg_wd[19:18]), lgv(reg_wd[17:16])};
`else
                tlg <= {lgv(reg_wd[7:6]), lgv(reg_wd[5:4]), lgv(reg_wd[3:2]), lgv(reg_wd[1:0])};
                if (set) rlg1 <= {lgv(reg_wd[15:14]), lgv(reg_wd[13:12]), lgv(reg_wd[11:10]), lgv(reg_wd[9:8])};
                else rlg0 <= {lgv(reg_wd[15:14]), lgv(reg_wd[13:12]), lgv(reg_wd[11:10]), lgv(reg_wd[9:8])};
`endif
            end
            default: ;
        endcase
`ifndef WIDE_AUDIO
    end else if (restart) begin tctl0[5] <= 0; tctl1[5] <= 0; tctl2[5] <= 0; tctl3[5] <= 0; end
`else
    end
`endif
    // Configuration memories (LUTs): written at 16 MHz, read without a clock in the clk domain. Those of a receive set only change
    // while it is closed; the headers in the gap between two packets, or with the stream off (fw/audio.c).
    (* ram_style = "distributed" *) reg [4:0] map [0:`AU_MAP];           // {set, stream, position}: output[3], valid, output[2:0]
    (* ram_style = "distributed" *) reg [31:0] from [0:7];               // {set, stream}: registers 4 to 7
    // Transmitted headers: one memory of 64 bytes per stream, so that the choice of the stream is a register
    // stage of its own (100 MHz, see hbq). In LUTs: 256 bytes do not deserve a block RAM.
`ifndef FEW_BLOCK_RAMS
`ifdef WIDE_AUDIO
    reg [7:0] hdr [0:511];               // {stream, rank}: a block RAM, 8 small memories would need another register stage
`else
    (* ram_style = "distributed" *) reg [7:0] hdr0 [0:63];
    (* ram_style = "distributed" *) reg [7:0] hdr1 [0:63];
    (* ram_style = "distributed" *) reg [7:0] hdr2 [0:63];
    (* ram_style = "distributed" *) reg [7:0] hdr3 [0:63];
`endif
`endif
    integer q;
`ifdef SIM
`ifdef WIDE_AUDIO
    initial begin
        for (q = 0; q < 256; q = q + 1) map[q] = 0;
        for (q = 0; q < 8; q = q + 1) from[q] = 0;
`ifndef FEW_BLOCK_RAMS
        for (q = 0; q < 512; q = q + 1) hdr[q] = 0;
`endif
        for (q = 0; q < 64; q = q + 1) tmap[q] = 0;
    end
`else
    initial begin
        for (q = 0; q < 128; q = q + 1) map[q] = 0;
        for (q = 0; q < 8; q = q + 1) from[q] = 0;
        for (q = 0; q < 64; q = q + 1) begin hdr0[q] = 0; hdr1[q] = 0; hdr2[q] = 0; hdr3[q] = 0; end
    end
`endif
`endif
`ifdef WIDE_AUDIO
    always @(posedge c16) if (reg_we && reg_a == 5'd12) map[{set, reg_wd[10:4]}] <= {reg_wd[11], reg_wd[3:0]};
`ifndef FEW_BLOCK_RAMS
    always @(posedge c16) if (reg_we && reg_a == 5'd13) hdr[reg_wd[16:8]] <= reg_wd[7:0];
`endif
`else
    always @(posedge c16) if (reg_we && reg_a == 5'd12) map[{set, reg_wd[9:4]}] <= {reg_wd[10], reg_wd[3:0]};
    wire hwe = reg_we && reg_a == 5'd13;
    always @(posedge c16) begin
        if (hwe && reg_wd[15:14] == 2'd0) hdr0[reg_wd[13:8]] <= reg_wd[7:0];
        if (hwe && reg_wd[15:14] == 2'd1) hdr1[reg_wd[13:8]] <= reg_wd[7:0];
        if (hwe && reg_wd[15:14] == 2'd2) hdr2[reg_wd[13:8]] <= reg_wd[7:0];
        if (hwe && reg_wd[15:14] == 2'd3) hdr3[reg_wd[13:8]] <= reg_wd[7:0];
    end
`endif

    wire rx_set = reg_we && reg_a[4:2] == 3'd1 `AU_LOW;
    always @(posedge c16) if (rx_set) from[{set, reg_a[1:0]}] <= reg_wd;

    // ---------------------------------------------------------------- reception (clk)
    // rn: dibits (2 bits) of the frame so far; bi: rank of the byte; bv: its value; rok: the frame may still be one of ours; src, tok,
    // rts, num, rfpp: source, token, date, stream number and packet size out of its header; hit, pset, slot, slg: a stream that we play, its receive set, which
    // one, its packet size.
    reg [1:0] rs = 0;                    // 0 idle, 1 preamble, 2 data, 3 rejected
    reg [13:0] rn = 0;
    reg [5:0] bsh = 0; reg [23:0] wsh = 0;
    wire [7:0] bv = {rx_d, bsh};
    wire [11:0] bi = rn[13:2];
    wire [47:0] macsh = mac >> {bi[2:0], 3'b000};
    reg rok = 0;
    reg [23:0] src = 0; reg [31:0] tok = 0, rts = 0; reg [7:0] num = 0, rfpp = 0;
    reg pset = 0; reg [1:0] slot = 0, slg = 0; reg hit = 0;
    // The token chooses the set: bytes 28 to 31, long before it is asked for. A set that opens or closes is seen here two cycles later, when its token stands still.
    // One token in both: the configuration that runs has been activated once more, so both hold the same, and either will do.
    reg [1:0] op1 = 0, op = 0, tokq = 0;
    always @(posedge clk) begin op1 <= open; op <= op1; tokq <= {op[1] && tok == token1, op[0] && tok == token0}; end
    // The stream number (byte 46; byte 47 must be 0) starts a search through the 4 streams of that set, one a cycle and three steps each: read, compared, taken. It is over 7
    // cycles later, and asked for after 16. One after the other, because they lie in a memory, and four comparisons at once were among the longest paths.
    // What the search sets belongs to the packet before until then, whose copy is over by that time (`sb` below).
    // SAFETY. The set in which the stream was found goes with it (ls1, ls2) and is not asked for again: when this set closes in between while the other one is open, `tokq` names the other one, and the
    // whole packet would go through a map that is not its own.
    reg [2:0] look = 3'd4;               // stream that is read; 4: none
    reg lk1 = 0, lk2 = 0, found = 0, ls1 = 0, ls2 = 0; reg [1:0] li1 = 0, li2 = 0, lg1 = 0, lg2 = 0; reg [31:0] fr1 = 0;
    wire [15:0] rlgs = {rlg1, rlg0} >> {tokq[1], look[1:0], 1'b0};
    always @(posedge clk) begin
        fr1 <= from[{tokq[1], look[1:0]}]; ls1 <= tokq[1]; lg1 <= rlgs[1:0]; li1 <= look[1:0]; lk1 <= !look[2] && tokq != 0;
        lk2 <= lk1 && fr1[31] && fr1[23:0] == src && {1'b0, fr1[30:24]} == num && rfpp == fppof(lg1); li2 <= li1; lg2 <= lg1; ls2 <= ls1;
    end
    wire known = rok && found;
    // Decided ahead of use, or these were among the longest paths: what a byte is for is known one dibit before its last one.
    reg at_mac = 0, at12 = 0, at13 = 0, at_one = 0, at_zero = 0, at46 = 0, at48 = 0;
    reg dv1 = 0;                         // CRS_DV of the dibit before
    // Stored in three steps (the path word -> map -> address does not fit in 10 ns): p1 with the word read back,
    // read of the map, then write of the buffer.
    // Packet waiting for its CRC (block RAM), then copy: 352 words at most, over before the next header
    // reaches the date (byte 40, that is 384 cycles after the start of the preamble).
    // The end of the samples is only known when the frame ends: its last word is the check sequence. So a word counts for the copy (`nw`) when the next one is complete, and
    // the last one, stored or not (`room`), never does. That needs the frame to end where it ends for eth_rxq, which has checked it: two dibits of CRS_DV low, because it may toggle over the last ones.
    reg [31:0] sb [0:511]; reg [31:0] sbq = 0;
    reg sw = 0; reg [8:0] swa = 0; reg [31:0] swd = 0;
    reg wait_crc = 0; reg [9:0] na = 0, nw = 0;          // a known packet is in progress; rank of the next word; words for the copy
    reg cpy = 0, cv = 0; reg [9:0] ci = 0; reg [8:0] cq = 0;
    reg [15:0] n_err = 0;
    always @(posedge clk) begin if (sw) sb[swa] <= swd; sbq <= sb[ci[8:0]]; end
    reg p1 = 0, p2 = 0; reg [31:0] p1d = 0, p2d = 0;
    reg [4:0] mvq = 0; reg [7:0] p2t = 0;
    // Rank of the word -> channel of the stream and position in the packet, according to the packet size. In registers: the map with its two sets leaves no time for it.
`ifdef WIDE_AUDIO
    reg [4:0] p1ch = 0; wire [4:0] cch = slg == 2'd0 ? cq[7:3] : slg == 2'd1 ? cq[8:4] : {1'b0, cq[8:5]};
`else
    reg [3:0] p1ch = 0; wire [3:0] cch = slg == 2'd0 ? cq[6:3] : slg == 2'd1 ? cq[7:4] : cq[8:5];
`endif
    reg [4:0] p1pos = 0;
`ifdef WIDE_AUDIO
    wire room = slg == 2'd0 ? na[9:8] == 0 : !na[9];     // the next word is of a channel < 32, or fits into `sb`: a frame has no more than 22 or 11 channels then
`else
    wire room = slg == 2'd0 ? na[9:7] == 0 : slg == 2'd1 ? na[9:8] == 0 : !na[9];        // the next word is of a channel < 16
`endif
    wire [4:0] mv = map[{pset, slot, p1ch}];
    reg [31:0] played = 0;               // date being played, and a toggle when it changes: nothing else may move it within a sample
    reg ptt = 0;
    // SAFETY. The slot that is being played is never written. Both sides of that memory have clocks of their own, and a block RAM gives any
    // value when they meet in one word (jitter_ram.v): a bang at full scale in the loudspeakers, or a slot left with such a value. The date being
    // played changes with the tick and is known here within 40 ns; what was on its way is written 40 ns later at most, and the
    // first slot is read 1 us after the tick. A sample that comes for the date being played is too late: it is left out.
    reg [2:0] pts = 0; reg [7:0] pnow = 0;               // date being played, low bits
    always @(posedge clk) begin pts <= {pts[1:0], ptt}; if (pts[2] != pts[1]) pnow <= played[7:0]; end
    reg jwe = 0, jwx = 0;                // write of the first or of the second bank
    reg [10:0] jwa = 0; reg [33:0] jwd = 0;
    reg p2f = 0, jwf = 0, jwb = 0;       // first sample of a packet; for the second bank
`ifdef FEW_BLOCK_RAMS
    // f2s() in three steps behind these registers: the shift by 8 and 16, the shift by 1 to 7, the sign. An exponent of 255 is no sample, and marks the place empty as it does in a memory
    // of floats. The write comes 30 ns later than without: the slot played is read 1 us after the date changes.
    reg w1e = 0, w1x = 0, w1f = 0, w1b = 0, w2e = 0, w2x = 0, w2f = 0, w2b = 0, w3e = 0, w3x = 0, w3f = 0, w3b = 0;
    reg [10:0] w1a = 0, w2a = 0, w3a = 0; reg [1:0] w1l = 0, w2l = 0; reg w1n = 0, w2n = 0, w1o = 0, w2o = 0; reg [2:0] w1h = 0; reg [23:0] w1v = 0, w2v = 0; reg [26:0] w3d = 0;
    wire [7:0] wsht = 8'd127 - jwd[30:23]; wire [23:0] wman = {1'b1, jwd[22:0]};
    always @(posedge clk) begin
        w1e <= jwe; w1x <= jwx; w1f <= jwf; w1b <= jwb; w1a <= jwa; w1l <= jwd[33:32]; w1n <= jwd[31]; w1o <= !(&jwd[30:23]); w1h <= jwd[30:23] >= 8'd127 ? 3'd0 : wsht[2:0];
        w1v <= jwd[30:23] >= 8'd127 ? 24'h7FFFFF : wsht > 8'd23 ? 24'h0 : wsht[4] ? wman >> 16 : wsht[3] ? wman >> 8 : wman;
        w2e <= w1e; w2x <= w1x; w2f <= w1f; w2b <= w1b; w2a <= w1a; w2l <= w1l; w2n <= w1n; w2o <= w1o; w2v <= w1v >> w1h;
        w3e <= w2e; w3x <= w2x; w3f <= w2f; w3b <= w2b; w3a <= w2a; w3d <= {w2o, w2l, w2n ? -w2v : w2v};
    end
`define AU_JE w3e
`define AU_JX w3x
`define AU_JF w3f
`define AU_JB w3b
`define AU_JA w3a
`define AU_JD w3d
`define AU_JS [23:0]
`define AU_HEARD
`else
`define AU_JE jwe
`define AU_JX jwx
`define AU_JF jwf
`define AU_JB jwb
`define AU_JA jwa
`define AU_JD jwd
`define AU_JS [31:0]
`define AU_HEARD f2s
`endif
    reg [15:0] n_rx = 0;
    always @(posedge clk) begin
        jwe <= 0; jwx <= 0; p2 <= p1; sw <= 0;
        // copy: address, read, then stages p1 and p2
        cv <= cpy; cq <= ci[8:0];
        p1 <= cv; p1ch <= cch; p1pos <= {cq[4] & slg[1], cq[3] & (slg != 0), cq[2:0]}; p1d <= sbq;
        if (cpy) begin ci <= ci + 1'b1; if (ci + 1'b1 >= nw) cpy <= 0; end
        if (rx_end) begin
            wait_crc <= 0;
            if (wait_crc && rx_ok) begin cpy <= nw != 0; ci <= 0; n_rx <= n_rx + 1'b1; end
            else if (wait_crc) n_err <= n_err + 1'b1;
        end
        p2f <= p1pos == 0;
        mvq <= mv; p2d <= p1d; p2t <= rts[7:0] + {3'b0, p1pos};
        jwf <= p2 && mvq[3] && p2f;                      // also when the sample itself is left out: the stream is there
        if (p2 && mvq[3]) begin
            jwe <= !mvq[4] && p2t != pnow; jwx <= mvq[4] && p2t != pnow;
            jwb <= mvq[4]; jwa <= {mvq[2:0], p2t}; jwd <= {rts[8:7], p2d};
        end
        if (rx_en) case (rs)
            2'd0: if (rx_dv && rx_d == 2'b01) rs <= 2'd1;
            2'd1: if (!rx_dv) rs <= 2'd0;
                  else if (rx_d == 2'b11) begin rs <= 2'd2; rn <= 0; rok <= ctl[0]; hit <= 0; dv1 <= 1; end
                  else if (rx_d != 2'b01) rs <= 2'd3;
            2'd2: begin
                rn <= rn + 1'b1; dv1 <= rx_dv;
                bsh <= {rx_d, bsh[5:2]};
                at_mac <= rn[1:0] == 2'b10 && bi < 6; at12 <= rn == 4 * 12 + 2; at13 <= rn == 4 * 13 + 2; at46 <= rn == 4 * 46 + 2; at48 <= rn == 4 * 48 + 2;
                // service 1 to service 1, opcode 0; fewer than 256 samples per packet, and streams
                at_one <= rn == 4 * 20 + 2 || rn == 4 * 22 + 2;
                at_zero <= rn == 4 * 21 + 2 || rn == 4 * 23 + 2 || rn == 4 * 24 + 2 || rn == 4 * 45 + 2 || rn == 4 * 47 + 2;
                if (rn[1:0] == 2'b11) begin
                    wsh <= {bv, wsh[23:8]};
                    if (at_mac && bv != macsh[7:0]) rok <= 0;
                    if (bi >= 9 && bi < 12) src <= {bv, src[23:8]};
                    if (at12 && bv != 8'h89) rok <= 0;
                    if (at13 && bv != 8'h08) rok <= 0;
                    if (at_one && bv != 8'h01) rok <= 0;
                    if (at_zero && bv != 8'h00) rok <= 0;
                    if (bi >= 28 && bi < 32) tok <= {bv, tok[31:8]};
                    if (bi >= 40 && bi < 44) rts <= {bv, rts[31:8]};
                    if (bi == 44) rfpp <= bv;
                    if (at46) begin num <= bv; look <= 3'd0; found <= 0; end
                    if (at48) begin                      // header complete: known stream?
                        hit <= known;
                        if (known) begin wait_crc <= 1; na <= 0; nw <= 0; end
                    end
                    // word complete: put on hold, and the one before it is a sample. `hit` comes with byte 48, the first of the samples, and `na` is 0 then
                    if (hit && bi[1:0] == 2'b11) begin
                        nw <= na;
                        if (room) begin sw <= 1; swa <= na[8:0]; swd <= {bv, wsh}; na <= na + 1'b1; end
                    end
                end
                if (!rx_dv && !dv1) rs <= 2'd0;
            end
            2'd3: if (!rx_dv) rs <= 2'd0;
        endcase
        if (!look[2]) look <= look + 1'b1;
        if (lk2 && !found) begin found <= 1; pset <= ls2; slot <= li2; slg <= lg2; end
        // The set of the packet has been closed: nothing more of it. The stages behind `cpy` are empty 70 ns after the write that closes; the processor needs longer for its next one.
        // `found` is left alone: cleared here, the set of the packet before, closed since then, would refuse every packet of the other one. A packet found just before its set closes is dropped all the same,
        // because the set stays closed until byte 48, 130 ns later: it opens with its token, and the processor needs 250 ns for a write.
        if (!op[pset]) begin wait_crc <= 0; hit <= 0; cpy <= 0; end
    end

    // ---------------------------------------------------------------- sequencer (c16)
    // After each tick, 40 steps: 16 for the inputs, each stored for the transmission; 8 for the outputs, read from the
    // jitter buffer and given at the next tick; 8 to empty the slots just played. A sample comes every 166 cycles at
    // least. level.v takes one channel per step, so inputs and outputs do not overlap. Then 4 to read outputs 9 to 12 and 4 to
    // empty their slots.
    wire [31:0] mt = st + off;           // master counter
    reg [31:0] mtl = 0;                  // its value for the sample being processed
    always @(posedge c16) if (mtx != mt) begin mtx <= mt; mtt <= ~mtt; end
    // WIDE_AUDIO: 32 for the inputs, 8 and 8 for outputs 1 to 8, the same for 9 to 16, and 64 is idle.
`ifdef WIDE_AUDIO
    reg [6:0] ph = 7'd64;
    wire idle = ph[6];
    wire p_in = ph[6:5] == 2'd0, p_out = ph[6:3] == 4'd4, p_clr = ph[6:3] == 4'd5, f_out = ph[6:3] == 4'd6, f_clr = ph[6:3] == 4'd7;
`define AU_FAR_RD f_out
`define AU_FAR_CLR f_clr
`else
`define AU_FAR_RD ph[5:2] == 4'd8
`define AU_FAR_CLR ph[5:2] == 4'd9
    reg [5:0] ph = 6'd40;                // 0 to 15: input read; 16 to 23: output; 24 to 31: slot emptied; 32 to 35: output 9 to
                                         // 12; 36 to 39: slot emptied; 40: idle
    wire idle = ph[5] & ph[3];
    wire p_in = ph[5:4] == 2'd0, p_out = ph[5:3] == 3'd2, p_clr = ph[5:3] == 3'd3;
`endif
    assign busy = p_in;
    // transmit buffer: 16 inputs x 128 dates, as a ring (block RAM, written at 16 MHz, read at 100 MHz). WIDE_AUDIO: 32 inputs
`ifdef WIDE_AUDIO
`define AU_TB 4095
`define AU_TA 11
`define AU_INPUT qch[4:0]
`else
`define AU_TB 2047
`define AU_TA 10
`define AU_INPUT qch[3:0]
`endif
`ifdef FEW_BLOCK_RAMS
    reg [23:0] tb [0:`AU_TB];
`define AU_TW 23
`define AU_STORED
`else
    reg [31:0] tb [0:`AU_TB];
`define AU_TW 31
`define AU_STORED s2f
`endif
`ifdef SIM
    initial for (q = 0; q <= `AU_TB; q = q + 1) tb[q] = 0;
`endif
    reg twe = 0; reg [`AU_TA:0] twa = 0; reg [`AU_TW:0] twd = 0;
    always @(posedge c16) if (twe) tb[twa] <= twd;
    reg [4:0] tone_i = 0;
    reg [23:0] tone;
    always @* case (tone_i[4:0])         // sine of 32 points (1.5 kHz at 48 kHz), -12 dB
        0: tone = 24'h000000; 1: tone = 24'h063E2E; 2: tone = 24'h0C3EF1; 3: tone = 24'h11C73B;
        4: tone = 24'h16A09E; 5: tone = 24'h1A9B66; 6: tone = 24'h1D906C; 7: tone = 24'h1F6298;
        8: tone = 24'h200000; 9: tone = 24'h1F6298; 10: tone = 24'h1D906C; 11: tone = 24'h1A9B66;
        12: tone = 24'h16A09E; 13: tone = 24'h11C73B; 14: tone = 24'h0C3EF1; 15: tone = 24'h063E2E;
        16: tone = 24'h000000; 17: tone = 24'hF9C1D2; 18: tone = 24'hF3C10F; 19: tone = 24'hEE38C5;
        20: tone = 24'hE95F62; 21: tone = 24'hE5649A; 22: tone = 24'hE26F94; 23: tone = 24'hE09D68;
        24: tone = 24'hE00000; 25: tone = 24'hE09D68; 26: tone = 24'hE26F94; 27: tone = 24'hE5649A;
        28: tone = 24'hE95F62; 29: tone = 24'hEE38C5; 30: tone = 24'hF3C10F; default: tone = 24'hF9C1D2;
    endcase
`ifdef WIDE_AUDIO
    wire [4:0] c = ph[4:0];
`else
    wire [3:0] c = ph[3:0];
`endif
    // test signal: -24 dB, on the inputs selected, 1 to 16
    wire [15:0] tsel = ctl[23:8] >> c;
    // Sample of channel c, as an explicit list: XST 14.7 evaluated the sum in adc >> (24 c) on 7 bits only.
`ifdef WIDE_AUDIO
    wire [23:0] adc_c = adc[24*c +: 24];
`else
    reg [23:0] adc_c;
    always @* case (c)
        4'd0: adc_c = adc[23:0];
        4'd1: adc_c = adc[47:24];
        4'd2: adc_c = adc[71:48];
        4'd3: adc_c = adc[95:72];
        4'd4: adc_c = adc[119:96];
        4'd5: adc_c = adc[143:120];
        4'd6: adc_c = adc[167:144];
        4'd7: adc_c = adc[191:168];
        4'd8: adc_c = adc[215:192];
        4'd9: adc_c = adc[239:216];
        4'd10: adc_c = adc[263:240];
        4'd11: adc_c = adc[287:264];
        4'd12: adc_c = adc[311:288];
        4'd13: adc_c = adc[335:312];
        4'd14: adc_c = adc[359:336];
        default: adc_c = adc[383:360];
    endcase
`endif
    wire [23:0] in_s = tsel[0] ? {{2{tone[23]}}, tone[23:2]} : adc_c;
    // Digital level, inputs then outputs. Its result comes 3 cycles later with its channel (16 to 23: outputs).
    wire qv; wire [`AU_IN:0] qch; wire [23:0] qs, qm;
`ifdef WIDE_AUDIO
`define AU_FC 2
`define AU_FC1 3
`define AU_FA 10
`define AU_LA 21
`define AU_FCH 8
`define AU_OUT 3'b100
`define AU_FARS 3'b101
`define AU_FAR1 1'b1
`else
`define AU_FC 1
`define AU_FC1 2
`define AU_FA 9
`define AU_LA 20
`define AU_FCH 4
`define AU_OUT 2'b10
`define AU_FARS 3'b110
`define AU_FAR1 2'b10
`endif
    // The jitter slot of output c comes out two cycles after step c (address, then read). Outputs 9 to 12 have a bank of their
    // own; its results come in cycles where the first one has none.
    wire v2, b_live, b_empty, b_gap; wire [2:0] c2; wire `AU_JS js;
    wire x_v, x_live, x_empty, x_gap; wire [`AU_FC:0] x_c; wire `AU_JS x_s;
    play_bank #(.CH(8), .CW(3)) bank (.clk(clk), .we(`AU_JE), .first(`AU_JF && !`AU_JB), .wa(`AU_JA), .wd(`AU_JD),
        .c16(c16), .tick(tick), .step(!idle), .rd(p_out), .clr(p_clr), .ch(c[2:0]), .date(played[8:0]),
        .v(v2), .vch(c2), .sample(js), .live(b_live), .empty(b_empty), .gap(b_gap),
        .nv(qv && qch[`AU_IN] && !qch[3]), .nch(qch[2:0]), .nq(qs), .out(dac));
    play_bank #(.CH(`AU_FCH), .CW(`AU_FC1)) far_bank (.clk(clk), .we(`AU_JX), .first(`AU_JF && `AU_JB), .wa(`AU_JA[`AU_FA:0]), .wd(`AU_JD),
        .c16(c16), .tick(tick), .step(!idle), .rd(`AU_FAR_RD), .clr(`AU_FAR_CLR), .ch(ph[`AU_FC:0]), .date(played[8:0]),
        .v(x_v), .vch(x_c), .sample(x_s), .live(x_live), .empty(x_empty), .gap(x_gap),
        .nv(qv && qch[`AU_IN] && qch[3]), .nch(qch[`AU_FC:0]), .nq(qs), .out(aes));
    wire o_v = v2 | x_v, o_live = x_v ? x_live : b_live, empty = x_v ? x_empty : b_empty;
    wire [23:0] heard = `AU_HEARD(x_v ? x_s : js);
    level lv (.c16(c16), .we(reg_we && reg_a == 5'd27), .wa(reg_wd[`AU_LA:16]), .wg(reg_wd[15:0]), .trims(trims), .quiet(quiet),
              .v(o_v || (p_in && !tick)), .ch(x_v ? {`AU_FARS, x_c} : v2 ? {`AU_OUT, c2} : {1'b0, c}), .x(o_v ? heard : in_s),
              .live(o_live), .hole(empty), .qv(qv), .qch(qch), .q(qs), .qm(qm));
    wire [31:0] cuts;
    cut_watch cw (.c16(c16), .v(o_v), .ch(x_v ? {`AU_FAR1, x_c} : {1'b0, c2}), .x(heard), .good(o_live && !empty), .rd(reg_re && reg_a == 5'd3), .q(cuts));
    wire [23:0] qabs = qm[23] ? -qm : qm;                 // for the peaks
    wire [31:0] rxs;
    rx_stat rxst (.c16(c16), .pkt(n_rx[0]), .set(pset), .slot(slot), .date(rts), .words(nw), .lg(slg), .play(played),
                  .restart(rx_set), .rd(reg_re && reg_a[4:2] == 3'd1), .a(reg_a[1:0]), .q(rxs),
                  .spare_rd(spare_rd), .spare(spare));
    // Registers 8 to 15: inputs 9 to 16; 16 to 23: inputs 1 to 8; 24 to 31: outputs 1 to 8, or 9 to 12 from 24 on.
    reg lines = 0;
    wire [23:0] pkr;
    meter pk (.c16(c16), .v(qv), .ch(qch), .x(qabs), .rd(reg_re && (reg_a[4] || reg_a[3])),
`ifdef WIDE_AUDIO
              .a({1'b0, reg_a[4:0]} + (lines ? 6'd16 : 6'd56)), .q(pkr));      // 56: 8 less
`else
              .a({reg_a[4] & reg_a[3], !reg_a[4] | (reg_a[3] & lines), reg_a[2:0]}), .q(pkr));
`endif
    always @(posedge c16) if (reg_we) begin
        if (reg_a == 5'd28) aes_rate <= reg_wd[1:0];
        if (reg_a == 5'd29) lines <= reg_wd[0];
    end
    reg go = 0; reg [31:0] gts = 0;                      // a transmit round (toggle), its last date
    reg [15:0] n_gap = 0;                // gaps heard, all outputs together (play_bank)
    reg [15:0] n_err_s1 = 0, n_err_s2 = 0;
    reg [15:0] n_rx_s1 = 0, n_rx_s2 = 0, n_tx_s1 = 0, n_tx_s2 = 0;
    wire [15:0] n_tx;
    integer qa;
    always @(posedge c16) begin
        n_rx_s1 <= n_rx; n_rx_s2 <= n_rx_s1; n_err_s1 <= n_err; n_err_s2 <= n_err_s1; n_tx_s1 <= n_tx; n_tx_s2 <= n_tx_s1;
        twe <= 0;
        if (tick) begin
            ph <= 0; mtl <= mt; played <= mt - lat; ptt <= ~ptt; tone_i <= tone_i + 1'b1;
        end else if (!idle) begin
            ph <= ph + 1'b1;
            if (ph == `AU_LAST_IN && mtl[2:0] == 3'b111) begin  // every 8 dates: a transmit round
                go <= ~go; gts <= mtl;                           // the last input is stored 4 cycles later, long
            end                                                  // before the header of the first packet has left
        end
        if (qv) begin
            twe <= !qch[`AU_IN]; twa <= {`AU_INPUT, mtl[6:0]}; twd <= `AU_STORED(qs);
        end
        if (b_gap | x_gap) n_gap <= n_gap + 1'b1;
        reg_rd <= reg_a[4] || reg_a[3] ? {8'h0, pkr} : reg_a[2] ? rxs : reg_a[1:0] == 2'd3 ? cuts : reg_a[1] ? {16'h0, n_gap} : reg_a[0] ? {16'h0, n_err_s2} : {n_rx_s2, n_tx_s2};
    end

    // ---------------------------------------------------------------- transmission (clk)
    // act: a packet is being sent; k: its dibits so far, preamble included; gap: pause before the next one; ts0: date of its first
    // sample; nch: its channels; L: its bytes without the check sequence; ni, nsi: the byte prepared next, its rank in the samples.
    reg [2:0] gos = 0;
    reg pend = 0; reg [`AU_SLOT:0] tslot = 0;   // round in progress, current stream
    reg [2:0] qn = 0;                    // rounds waiting
    reg [31:0] qend = 0, qold = 0;       // last date of the newest and of the oldest of them
    reg qok = 0;                         // qold is up to date (its subtraction has a cycle of its own)
    reg [31:0] gend = 0;                 // last date of the round in progress
    reg act = 0;
    reg [13:0] k = 0;
    reg [5:0] gap = 0;
    reg [31:0] crc = 0;
    reg [31:0] ts0 = 0;
    reg [15:0] n_txr = 0;
    assign n_tx = n_txr;
    // configuration of the stream frozen when each packet starts (reprogramming during the transmission does not
    // cut the frame short)
`ifdef WIDE_AUDIO
    // The channels of a packet are not copied: they lie in `tmap`, which only changes with the stream off or between two packets.
    reg [5:0] tctq = 0; reg [1:0] tlq = 0;
    wire [5:0] tctl_s = tnum[6*tslot +: 6];
    wire [1:0] tlg_s = tlg[2*tslot +: 2];
`else
    reg [63:0] cfg = 0; reg [15:0] sil = 0; reg [4:0] tctq = 0; reg [1:0] tlq = 0;
    reg [4:0] tctl_s; reg [63:0] tcfg_s; reg [15:0] tsil_s; reg [1:0] tlg_s;  // settings of stream `tslot`
`endif
    // Whether each stream has a complete packet in a round: the one that comes (`gts`) or the oldest that waits (`qold`). Kept with the
    // round: a choice among four bits is all that is left between `tslot` and the start of a packet.
    function [4:0] fmask(input [1:0] g); fmask = g == 2'd0 ? 5'd7 : g == 2'd1 ? 5'd15 : 5'd31; endfunction
    function whole(input [4:0] d, input [1:0] g); whole = (d & fmask(g)) == fmask(g); endfunction
`ifdef WIDE_AUDIO
    reg [7:0] due_new, due_old;
    integer qt8;
    always @* for (qt8 = 0; qt8 < 8; qt8 = qt8 + 1) begin due_new[qt8] = whole(gts[4:0], tlg[2*qt8 +: 2]); due_old[qt8] = whole(qold[4:0], tlg[2*qt8 +: 2]); end
    reg [7:0] due = 0;
`else
    wire [3:0] due_new = {whole(gts[4:0], tlg[7:6]), whole(gts[4:0], tlg[5:4]), whole(gts[4:0], tlg[3:2]), whole(gts[4:0], tlg[1:0])};
    wire [3:0] due_old = {whole(qold[4:0], tlg[7:6]), whole(qold[4:0], tlg[5:4]), whole(qold[4:0], tlg[3:2]), whole(qold[4:0], tlg[1:0])};
    reg [3:0] due = 0;
    always @* case (tslot)
        2'd0: begin tctl_s = tctl0[4:0]; tcfg_s = {tch0, tcfg0}; tsil_s = tsl0; tlg_s = tlg[1:0]; end
        2'd1: begin tctl_s = tctl1[4:0]; tcfg_s = {tch1, tcfg1}; tsil_s = tsl1; tlg_s = tlg[3:2]; end
        2'd2: begin tctl_s = tctl2[4:0]; tcfg_s = {tch2, tcfg2}; tsil_s = tsl2; tlg_s = tlg[5:4]; end
        default: begin tctl_s = tctl3[4:0]; tcfg_s = {tch3, tcfg3}; tsil_s = tsl3; tlg_s = tlg[7:6]; end
    endcase
`endif
    // The frozen copies also before the first byte is due, 64 cycles after the start: so `tslot` has no part in the paths behind them.
    wire [1:0] lg = tlq;
    wire [`AU_TCH:0] nch = tctq;
    wire [4:0] fm_s = fmask(tlg_s);
    // The streams on, in this clock domain. Nothing times a register written at 16 MHz against what takes it here, and the start of a packet
    // sets many registers at once: some would see the stream on and others off. The other settings of a stream are written before it
    // is switched on, or between two packets (fw/audio.c), so they stand still when they are taken.
`ifdef WIDE_AUDIO
    reg [7:0] ton1 = 0, ton = 0;
    always @(posedge clk) begin ton1 <= tonr; ton <= ton1; end
    wire [7:0] on = ton & due;
    wire ten = on[tslot];                                // asked for between two packets only
`else
    reg [3:0] ton1 = 0, ton = 0;
    always @(posedge clk) begin ton1 <= {tctl3[5], tctl2[5], tctl1[5], tctl0[5]}; ton <= ton1; end
    wire [3:0] on = ton & due;
    wire ten = tslot[1] ? (tslot[0] ? on[3] : on[2]) : (tslot[0] ? on[1] : on[0]);       // asked for between two packets only
`endif
    // The byte sent is prepared in advance: during the 8 cycles of a byte, the byte of index `ni` (the next one) is
    // read from the header or the transmit buffer then stored in `bnext`.
    // Without the FCS. A stream with no channel (clock stream of the master to the server): header only, padded with
    // zeros to the minimum Ethernet length, 60 bytes.
`ifdef WIDE_AUDIO
    wire [11:0] L = nch == 6'd0 ? 12'd60 : 12'd48 + (lg == 2'd0 ? {1'b0, nch, 5'b0} : lg == 2'd1 ? {nch, 6'b0} : {nch[4:0], 7'b0});
`else
    wire [11:0] L = nch == 5'd0 ? 12'd60 :
                    12'd48 + (lg == 2'd0 ? {2'b0, nch, 5'b0} : lg == 2'd1 ? {1'b0, nch, 6'b0} : {nch, 7'b0});
`endif
    reg [13:0] kf = 0, kf16 = 0;                         // end of the data, end of the FCS (in dibits)
    reg [11:0] ni = 0, nsi = 0;                          // next byte, and its rank in the samples
`ifdef WIDE_AUDIO
    wire [4:0] tch = lg == 2'd0 ? nsi[9:5] : lg == 2'd1 ? nsi[10:6] : nsi[11:7];
`else
    wire [3:0] tch = lg == 2'd0 ? nsi[8:5] : lg == 2'd1 ? nsi[9:6] : nsi[10:7];       // channel of the packet
`endif
    wire [4:0] tpos = lg == 2'd0 ? {2'b0, nsi[4:2]} : lg == 2'd1 ? {1'b0, nsi[5:2]} : nsi[6:2];
    // Choice of the channel in two steps: the 16-input multiplexer then the address of the buffer do not fit
    // together in 10 ns. A byte lasts 8 cycles, the next byte is ready well before it is used.
`ifdef WIDE_AUDIO
    // In three steps here: the four channels, the one, then the address.
    reg [31:0] four = 0; reg [1:0] one = 0; wire [7:0] chs = four >> {one, 3'b000};
    reg [4:0] chn = 0; reg chz = 0; reg [6:0] tda = 0;
    always @(posedge clk) begin four <= tmap[{tslot, tch[4:2]}]; one <= tch[1:0]; chn <= chs[4:0]; chz <= chs[7]; tda <= ts0[6:0] + {2'b0, tpos}; end
`else
    wire [63:0] cfgs = cfg >> {tch, 2'b00};
    wire [15:0] sils = sil >> tch;
    reg [3:0] chn = 0; reg chz = 0; reg [6:0] tda = 0;
    always @(posedge clk) begin chn <= cfgs[3:0]; chz <= sils[0]; tda <= ts0[6:0] + {2'b0, tpos}; end
`endif
    reg [`AU_TW:0] tbq = 0; reg zq = 0; reg [7:0] hbq = 0, tsbq = 0; reg [11:0] ni1 = 0, nsi1 = 0;
    // Header byte in three stages (address with its own register for the fan-out, the four memories, the
    // stream): ready 4 cycles after `ni` changes, and used 8 cycles after.
`ifdef FEW_BLOCK_RAMS
    // In four here: the address, the eight streams, two of them, the one.
    reg [5:0] hra = 0; reg [7:0] hodd = 0, heven = 0; wire [63:0] hall;
    genvar gh;
    generate for (gh = 0; gh < 8; gh = gh + 1) begin : head
        (* ram_style = "distributed" *) reg [7:0] m [0:63]; reg [7:0] hq = 0;
        always @(posedge c16) if (reg_we && reg_a == 5'd13 && reg_wd[16:14] == gh) m[reg_wd[13:8]] <= reg_wd[7:0];
        always @(posedge clk) hq <= m[hra];
        assign hall[8*gh +: 8] = hq;
`ifdef SIM
        integer i; initial for (i = 0; i < 64; i = i + 1) m[i] = 0;
`endif
    end endgenerate
    always @(posedge clk) begin hra <= ni[5:0]; heven <= hall >> {tslot[2:1], 4'd0}; hodd <= hall >> {tslot[2:1], 4'd8}; hbq <= tslot[0] ? hodd : heven; end
`else
`ifdef WIDE_AUDIO
    reg [8:0] hra = 0; reg [7:0] hdq = 0;
    always @(posedge clk) begin hra <= {tslot, ni[5:0]}; hdq <= hdr[hra]; hbq <= hdq; end
`else
    reg [5:0] hra = 0; reg [7:0] hq0 = 0, hq1 = 0, hq2 = 0, hq3 = 0;
    always @(posedge clk) begin
        hra <= ni[5:0];
        hq0 <= hdr0[hra]; hq1 <= hdr1[hra]; hq2 <= hdr2[hra]; hq3 <= hdr3[hra];
        case (tslot)
            2'd0: hbq <= hq0;
            2'd1: hbq <= hq1;
            2'd2: hbq <= hq2;
            default: hbq <= hq3;
        endcase
    end
`endif
`endif
    always @(posedge clk) begin
        tbq <= tb[{chn, tda}];
        zq <= chz | (nch == `AU_NONE);
        tsbq <= ts0 >> {ni[1:0], 3'b000};
        ni1 <= ni; nsi1 <= nsi;
        kf <= 14'd32 + {L, 2'b00};
        kf16 <= 14'd48 + {L, 2'b00};
    end
`ifdef FEW_BLOCK_RAMS
    // s2f() in three steps: size and sign, the shift by 16 and 8, the shift by 4, 2 and 1. A byte lasts 8 cycles: address 3, memory 1, these 3, and `bnext`.
    reg [23:0] a1 = 0, a2 = 0; reg s1 = 0, s2 = 0, s3 = 0, z1 = 0, z2 = 0; reg [4:0] l2 = 0; reg [30:0] m3 = 0;
    wire a16 = a1[23:8] == 0; wire [23:0] a16v = a16 ? a1 << 16 : a1; wire a8 = a16v[23:16] == 0;
    wire a4 = a2[23:20] == 0; wire [23:0] a4v = a4 ? a2 << 4 : a2; wire a2z = a4v[23:22] == 0; wire [23:0] a2v = a2z ? a4v << 2 : a4v; wire a1z = !a2v[23]; wire [22:0] a1v = a1z ? a2v[22:0] << 1 : a2v[22:0];
    always @(posedge clk) begin
        s1 <= tbq[23]; a1 <= tbq[23] ? -tbq : tbq; z1 <= tbq == 0;
        s2 <= s1; a2 <= a8 ? a16v << 8 : a16v; l2 <= {a16, a8, 3'b000}; z2 <= z1;
        s3 <= s2 && !z2; m3 <= z2 ? 31'd0 : {8'd127 - {3'b0, l2[4:3], a4, a2z, a1z}, a1v};
    end
    wire [31:0] word = zq ? 32'h0 : {s3, m3};
`else
    wire [31:0] word = zq ? 32'h0 : tbq;
`endif
    reg [7:0] bnext = 0, bcur = 0;
    always @(posedge clk)
        bnext <= (ni1 < 40) ? hbq : (ni1 < 44) ? tsbq : (ni1 < 48) ? hbq : word >> {nsi1[1:0], 3'b000};
    // tx_en (tgl) strictly alternates: k changes only one cycle out of two. The comparisons on k are therefore
    // registered during the idle cycle (valid on the next active cycle), the current byte and the FCS come out of
    // shift registers: nothing precedes the CRC.
    reg p_pre = 0, p_sfd = 0, p_dat = 0, p_fcs = 0;
    always @(posedge clk) begin
        p_pre <= k < 31;
        p_sfd <= k == 31;
        p_dat <= k < kf;
        p_fcs <= k < kf16;
    end
    wire [1:0] dd = bcur[1:0];
    always @(posedge clk) begin
        gos <= {gos[1:0], go};
        if (gos[2] != gos[1]) begin               // new round: at once, or after the round in progress
            if (!pend && qn == 0) begin pend <= 1; tslot <= 0; gend <= gts; due <= due_new; end
            else if (qn != 3'd7) qn <= qn + 1'b1;     // 7 already: the oldest is given up
            qend <= gts;
        end
        qok <= gos[2] == gos[1];
        qold <= qend - {26'd0, qn - 3'd1, 3'd0};
        if (!pend && qn != 0 && qok && gos[2] == gos[1]) begin pend <= 1; tslot <= 0; gend <= qold; due <= due_old; qn <= qn - 1'b1; end
        // Between two packets these follow the next one in every cycle; its start freezes them.
        if (!act) begin
`ifndef WIDE_AUDIO
            cfg <= tcfg_s; sil <= tsil_s;
`endif
            tctq <= tctl_s; tlq <= tlg_s; ts0 <= gend - {27'b0, fm_s};
            k <= 0; crc <= 32'hFFFFFFFF; ni <= 0; nsi <= 12'hFD0;
        end
        if (tx_en) begin
            if (!act) begin
                txen <= 0; txd <= 0;
                if (gap != 0) gap <= gap - 1'b1;
                else if (pend && !ten) begin         // stream off: next one
                    if (tslot == `AU_LAST) begin pend <= 0; tx_hold <= 0; end else tslot <= tslot + 1'b1;
                end else if (pend && !tx_hold) tx_hold <= 1;          // first hold back the transmitter of the processor
                else if (pend && txq_idle) act <= 1;
                else if (!pend) tx_hold <= 0;
            end else begin
                k <= k + 1'b1;
                txen <= 1;
                if (p_pre) txd <= 2'b01;
                else if (p_sfd) begin txd <= 2'b11; bcur <= bnext; ni <= 12'd1; nsi <= 12'hFD1; end
                else if (p_dat) begin
                    txd <= dd; crc <= crc2b(crc, dd);
                    if (k[1:0] == 2'b11) begin bcur <= bnext; ni <= ni + 1'b1; nsi <= nsi + 1'b1; end
                    else bcur <= bcur >> 2;
                end
                else if (p_fcs) begin txd <= ~crc[1:0]; crc <= crc >> 2; end
                else begin
                    txen <= 0; txd <= 0; act <= 0; gap <= 6'd48;
                    n_txr <= n_txr + 1'b1;
                    if (tslot == `AU_LAST) pend <= 0; else tslot <= tslot + 1'b1;
                end
            end
        end
    end
endmodule
