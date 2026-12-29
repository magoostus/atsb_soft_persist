// Copyright (c) 2026 xiaoyu and the S32Flex+ contributors
// The eight stereo lines, the first byte of the channel status and the channels of the AES/EBU sockets: found by Eq-Libre on a real S32
// (https://github.com/riegergogi2001/atsb/issues/3).
//
// AES3 (IEC 60958-4 professional stereo): Byte 0 = 0x85 (Pro, PCM, No Emphasis, Locked, 48 kHz),
// Byte 1 = 0x02 (2ch stereo), Byte 2 = 0x2C (24-bit max & sample length).
// At 96 kHz the bit cell halves to 4 PLL_OUT cycles; the audio and channel status stay the same.
module aes_tx(
 input clk,
 input [9:0] phase,
 input dbl,
 input [23:0] word_in,
 output reg line
);
 initial begin line = 0; end

 function automatic [7:0] crcc(input [183:0] payload);
  integer i;
  reg [7:0] v;
  begin
   v = 8'hff;
   for (i = 0; i < 184; i = i + 1)
    v = (v >> 1) ^ ((v[0] ^ payload[i]) ? 8'hb8 : 8'h00);
   crcc = v;
  end
 endfunction

 localparam [183:0] STAT = 184'h2c0285;
 localparam [191:0] CS   = {crcc(STAT), STAT};
 reg [7:0] frame = 0, pre = 0;
 reg [27:0] body = 0;
 wire subframe = dbl ? phase[8] : phase[9];
 wire [5:0] h = dbl ? phase[7:2] : phase[8:3];
 wire step = dbl ? (phase[1:0] == 2'd0) : (phase[2:0] == 3'd0);
 wire [7:0] pattern = subframe ? 8'he4 : ((frame == 8'd0) ? 8'he8 : 8'he2);
 wire c = CS[frame];

 always @(posedge clk) if (step) begin
  if (h == 6'd0) begin
   line <= ~line;
   pre  <= (pattern ^ {8{line}}) << 1;
   body <= {^word_in ^ c, c, 2'b00, word_in};
  end else if (h < 6'd8) begin
   line <= pre[7];
   pre  <= pre << 1;
  end else if (!h[0]) begin
   line <= ~line;
  end else begin
   line <= line ^ body[0];
   body <= body >> 1;
   if (h == 6'd63 && subframe) frame <= (frame == 8'd191) ? 8'd0 : (frame + 8'd1);
  end
 end
endmodule

// The outputs of one sample, out of a memory of two samples: the engine writes one while the other one plays. Two kinds of the S32 exist, and one gateware
// serves both as the original one does: outputs 1 to 16 leave on two lines of 8 channels (da) and on eight lines of 2 (stereo) at once.
module outputs(
 input clk,
 input [9:0] phase,
 input dbl,
 input bank,
 input we,
 input [4:0] ch,
 input [23:0] sample,
 input play_stereo,
 output reg [1:0] da,
 output reg [7:0] stereo,
 output adat,
 output aes_a,
 output aes_b
);
 initial begin da = 0; stereo = 0; end
 reg [23:0] ram[0:63];
 integer i;
 initial for (i = 0; i < 64; i = i + 1) ram[i] = 0;

 wire [2:0] slot  = dbl ? phase[8:6] : phase[9:7];
 wire [4:0] bitin = dbl ? phase[5:1] : phase[6:2];
 wire step = dbl ? (phase[0] == 1'b0) : (phase[1:0] == 2'd0);
 wire [7:0] bitno = phase[9:2];
 wire subframe = dbl ? phase[8] : phase[9];

 wire [23:0] left  = ram[{~bank, 2'b00, slot}];
 wire [23:0] right = ram[{~bank, 2'b01, slot}];
 reg [23:0] lo = 0, hi = 0;
 reg [2:0] chan = 0, group_no = 0, sub = 0;
 reg [23:0] bits = 0;
 reg adat_r = 0;
 initial adat_r = 0;

 // The two AES/EBU sockets carry RX 16/17 and 18/19, which are AES/EBU OUT 1 to 4 of the SG4000 in LV1.
 aes_tx a(clk, phase, dbl, ram[{~bank, 4'b1000, subframe}], aes_a);
 aes_tx b(clk, phase, dbl, ram[{~bank, 4'b1001, subframe}], aes_b);
 // ADAT is 48 kHz only in this build; hold the optical output quiet at double rate.
 assign adat = dbl ? 1'b0 : adat_r;

 // Eight I2S lines, line 0 with outputs 1 and 2: 32 bit clocks for each side, the left one with the frame clock low, the first bit one clock behind its
 // edge, changes on the falling edge. While a bit is on the lines, the next one of each line is read from the memory, one line per clock.
 // They open and close between two words only: a word that is cut is another number, up to full scale.
 wire [2:0] line = phase[2:0];
 wire [4:0] cell_no = dbl ? phase[7:3] : phase[8:4];
 wire [23:0] side = ram[{~bank, 1'b0, line, subframe}];
 wire cell_end = dbl ? &phase[2:0] : &phase[3:0];
 reg play = 0;
 wire next_bit = play && cell_no < 5'd24 && side[5'd23 - cell_no];
 reg [6:0] next = 0;
 always @(posedge clk) begin
  if (cell_end) stereo <= {next_bit, next};
  else if (line != 3'd7) next[line] <= next_bit;
  if (cell_end && cell_no == 5'd31) play <= play_stereo;
 end

 always @(posedge clk) begin
  if (we) ram[{bank, ch}] <= sample;
  if (step) begin
   if (bitin == 5'd0) begin
    da <= {right[23], left[23]};
    lo <= left << 1;
    hi <= right << 1;
   end else begin
    da <= {hi[23], lo[23]};
    lo <= lo << 1;
    hi <= hi << 1;
   end
   // ADAT1 carries RX 16..23 (DSPro AES/EBU OUT 1..8) at 48 kHz.
   if (bitno < 8'd16) begin
    chan <= 0; group_no <= 0; sub <= 0;
    if (bitno == 8'd10 || bitno == 8'd15) adat_r <= ~adat_r;
    bits <= ram[{~bank, 5'd16}];
   end else if (sub == 3'd4) begin
    adat_r <= ~adat_r;
    sub  <= 0;
    if (group_no == 3'd5) begin
     group_no <= 0;
     chan     <= chan + 3'd1;
     bits     <= ram[{~bank, 2'b10, chan + 3'd1}];
    end else begin
     group_no <= group_no + 3'd1;
    end
   end else begin
    adat_r <= adat_r ^ bits[23];
    bits <= bits << 1;
    sub  <= sub + 3'd1;
   end
  end
 end
endmodule
