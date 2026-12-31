// Copyright (c) 2026 Norman Alié and the OpenStagebox contributors
// Copyright (c) 2026 S32 AoIP port contributors
// Adapted from ATSB AoIP base/sd16/rtl/audio/adda.v (PolyForm
// Noncommercial 1.0.0) for the S32 ADDA board:
//  - S32 uses four 8-channel ADC lanes (AD_DATA0..3 -> inputs 1..32) and
//    two 8-channel DAC lanes (DA_DATA0..1 -> outputs 1..16), with TDM8
//    clocks from the CS2000 (BCLK = 256 x Fs, MCLK = 256 x Fs). The S32
//    stock/OpenAudioFPGA TDM mode
//    uses a 50% duty FSYNC that rises one BCLK before channel 1 MSB, so FS is
//    high for cells 0..127 instead of one BCLK. Data format is unchanged:
//    8 slots of 32 bits, MSB first, 24 bits left-justified.
//  - Xilinx IDDR2/ODDR2 are replaced by ECP5 IDDRX1F/ODDRX1F; with
//    SPARTAN_PADS defined those of Xilinx are back (old DL32).
//  - `mute` forces the DAC data low while it is set, from the next frame
//    on (`off`). The top also gates AD_nRESET/DA_nRESET and DAC data while
//    the converters are held.
//
// FS_CELLS: bit clocks for which FSYNC stays high. Its rising edge begins the frame, and is the same with any of them. 128 on the S32, whose converters our own program sets up; 1 as in
// the original image, for a box whose original controller sets them up (DL32).
// ADC_FINDS_SPEED: at 88.2 and 96 kHz `mclk`, that of the ADCs, is 128 x Fs, from which a CS5368 finds double speed by itself, as on the SD16 (adda.v there): for a box whose original
// controller sets it up once and for all. 0 on the S32, whose program sets its divider. `mclk2` stays at 256 x Fs.
// FS_EARLY: 1: at 88.2 and 96 kHz FSYNC changes half a cycle of the PLL sooner, as in adda.v of the SD16. The CS5368 wants it 20 ns before BCLK rises, and at 96 kHz half a bit is 20.3 ns:
// 1 ns between two lines of the board is then too much. 0 on the S32, whose timing at 96 kHz has run on a real one as it is.
// DAC_CARD defined: the three clocks once more for the output board, as in adda.v of the SD16.
// ECP5_CELLS defined in a simulation: the inputs are the cells of the FPGA, with a model of them (boxes/shared/lattice/sim/ecp5_model.v). They answer one cycle of the PLL later than the
// flip-flops that stand for them without it, so the converters have to be modelled as they are, and not one bit late.
// SPARTAN_PADS defined: a Spartan-3A, in a simulation too (boxes/shared/xilinx/sim/spartan_model.v). Every line leaves from a flip-flop of its own pad, and the inputs answer in the same
// cycle as those of the ECP5, so that the instant of the capture is the one that has run on a real S32.
`ifdef SIM
`ifndef ECP5_CELLS
`define PLAIN_INPUTS
`endif
`endif
// DAC_SINGLE defined: at 88.2 and 96 kHz the two lines of 8 channels carry zeros, for converters that only the original controller could set up for these rates. In here, because the last
// flip-flop has to be that of the pad.
`ifdef DAC_SINGLE
`define OUT_OFF (mu[1] | hi)
`else
`define OUT_OFF mu[1]
`endif
module adda #(parameter FS_CELLS = 128, parameter FS_EARLY = 0, parameter ADC_FINDS_SPEED = 0)(
    input aclk,
    input dbl,
    input [7:0] cfg,
    output mclk, output bclk, output fs, output dout, output dout1,
    input din, input din1, input din2, input din3,
`ifdef DL32_PLL8
    output [3:0] observe_pins,
`endif
    input c16,
    input hold,
    output reg [767:0] adc = 0, output reg adc_new = 0,
    input [383:0] dac, input dac_upd,
    input seat_t, input mute,
    output reg [7:0] dac_cell = 0,
    output reg [15:0] spare_n = 0,
    output reg [15:0] frames = 0
`ifdef DAC_CARD
    , output mclk2, output bclk2, output fs2
`endif
    );

    reg [7:0] cf1 = 8'h0B, cf = 8'h0B;
    reg hi1 = 0, hi = 0;
    always @(posedge aclk) begin cf1 <= cfg; cf <= cf1; hi1 <= dbl; hi <= hi1; end

    reg bc = 0;
    (* IOB = "TRUE" *) reg bclk_o = 0;
    (* IOB = "TRUE" *) reg dout_o = 0;
    (* IOB = "TRUE" *) reg dout1_o = 0;
    reg fs_o = 0;
    assign bclk = bclk_o;
    assign dout = dout_o;
    assign dout1 = dout1_o;
    // CS5368 TDM slave mode needs 20 ns FS setup before SCLK rises and
    // 20 ns FS hold after it. FS changes on the BCLK falling edge, which is
    // 20.3 ns from each BCLK rising edge at 96 kHz, so it meets both.
    // A slow choice between two clean flip-flops: `hi` changes only while the converters are muted.
    reg fs_e = 0;
`ifndef SPARTAN_PADS
    assign fs = (FS_EARLY != 0 && hi) ? fs_e : fs_o;
`endif

    reg [7:0] n = 0;
    reg mh = 0;
    reg [255:0] dsh0 = 0, dsh1 = 0;
    reg [255:0] ash0 = 0, ash1 = 0, ash2 = 0, ash3 = 0;
    reg [383:0] dbuf = 0;
    reg [767:0] aframe = 0;
    reg [2:0] ut = 0;
    reg dt = 0;
    reg at = 0;
    reg [2:0] st = 0;
    reg [1:0] mu = 0;
    reg pend = 0, cut = 0;
    // The mute for one whole frame: it can begin and end anywhere, and a word cut behind its sign bit is one sample at full scale for the converter.
    reg off = 1;
    reg [7:0] na = 0;
    wire arrive = ut[2] != ut[1];
    wire seat = arrive & pend & mu[1];
`ifdef PLAIN_INPUTS
    reg di = 0, di1 = 0, di2 = 0, di3 = 0;
    reg dn = 0, dn1 = 0, dn2 = 0, dn3 = 0;
    always @(posedge aclk) begin di <= din; di1 <= din1; di2 <= din2; di3 <= din3; end
    always @(negedge aclk) begin dn <= din; dn1 <= din1; dn2 <= din2; dn3 <= din3; end
`elsif SPARTAN_PADS
    reg di = 0, di1 = 0, di2 = 0, di3 = 0;
    reg dn = 0, dn1 = 0, dn2 = 0, dn3 = 0;
    wire [3:0] rise, fall;
    IDDR2 #(.DDR_ALIGNMENT("NONE")) i0 (.C0(aclk), .C1(~aclk), .CE(1'b1), .D(din), .R(1'b0), .S(1'b0), .Q0(rise[0]), .Q1(fall[0]));
    IDDR2 #(.DDR_ALIGNMENT("NONE")) i1 (.C0(aclk), .C1(~aclk), .CE(1'b1), .D(din1), .R(1'b0), .S(1'b0), .Q0(rise[1]), .Q1(fall[1]));
    IDDR2 #(.DDR_ALIGNMENT("NONE")) i2 (.C0(aclk), .C1(~aclk), .CE(1'b1), .D(din2), .R(1'b0), .S(1'b0), .Q0(rise[2]), .Q1(fall[2]));
    IDDR2 #(.DDR_ALIGNMENT("NONE")) i3 (.C0(aclk), .C1(~aclk), .CE(1'b1), .D(din3), .R(1'b0), .S(1'b0), .Q0(rise[3]), .Q1(fall[3]));
    always @(posedge aclk) begin {di3, di2, di1, di} <= rise; {dn3, dn2, dn1, dn} <= fall; end
`else
    wire di, di1, di2, di3, dn, dn1, dn2, dn3;
    IDDRX1F i0 (.SCLK(aclk), .RST(1'b0), .D(din), .Q0(di), .Q1(dn));
    IDDRX1F i1 (.SCLK(aclk), .RST(1'b0), .D(din1), .Q0(di1), .Q1(dn1));
    IDDRX1F i2 (.SCLK(aclk), .RST(1'b0), .D(din2), .Q0(di2), .Q1(dn2));
    IDDRX1F i3 (.SCLK(aclk), .RST(1'b0), .D(din3), .Q0(di3), .Q1(dn3));
`endif
`ifdef DL32_PLL8
    // Already sampled at the input pads, before slot selection and framing.
    assign observe_pins = {di3, di2, di1, di};
`endif
    wire late = cf[2] ^ hi;
    wire dq0 = late ? dn : di, dq1 = late ? dn1 : di1;
    wire dq2 = late ? dn2 : di2, dq3 = late ? dn3 : di3;

    wire [255:0] dpk0 = {dbuf[23:0], 8'h0, dbuf[47:24], 8'h0, dbuf[71:48], 8'h0, dbuf[95:72], 8'h0,
                         dbuf[119:96], 8'h0, dbuf[143:120], 8'h0, dbuf[167:144], 8'h0, dbuf[191:168], 8'h0};
    wire [255:0] dpk1 = {dbuf[215:192], 8'h0, dbuf[239:216], 8'h0, dbuf[263:240], 8'h0, dbuf[287:264], 8'h0,
                         dbuf[311:288], 8'h0, dbuf[335:312], 8'h0, dbuf[359:336], 8'h0, dbuf[383:360], 8'h0};
    wire mid = cf[1];
    wire adc_lead = cf[0];       // ADC frame has one leading cell before MSB
    wire dac_lead = cf[3];       // DAC keeps the PCM1690 I2S TDM leading cell
    wire store = mid ? bc : !bc;
    wire [7:0] slot = mid ? n : n - 1'b1;
    // The S32 CS5368 sends its first channel slot one BCLK cell later than
    // the original model assumed: move the frame end and spare window on.
    wire last = slot == (adc_lead ? 8'd1 : 8'd255);
    wire [255:0] nash0 = {ash0[254:0], dq0}, nash1 = {ash1[254:0], dq1};
    wire [255:0] nash2 = {ash2[254:0], dq2}, nash3 = {ash3[254:0], dq3};
    // S32 ADC lanes carry the eight channels of each group backwards:
    // the last transmitted slot is the lowest numbered front-panel input.
    wire [191:0] nfr0 = {nash0[255:232], nash0[223:200], nash0[191:168], nash0[159:136],
                         nash0[127:104], nash0[95:72], nash0[63:40], nash0[31:8]};
    wire [191:0] nfr1 = {nash1[255:232], nash1[223:200], nash1[191:168], nash1[159:136],
                         nash1[127:104], nash1[95:72], nash1[63:40], nash1[31:8]};
    wire [191:0] nfr2 = {nash2[255:232], nash2[223:200], nash2[191:168], nash2[159:136],
                         nash2[127:104], nash2[95:72], nash2[63:40], nash2[31:8]};
    wire [191:0] nfr3 = {nash3[255:232], nash3[223:200], nash3[191:168], nash3[159:136],
                         nash3[127:104], nash3[95:72], nash3[63:40], nash3[31:8]};
    always @(posedge aclk) begin
        ut <= {ut[1:0], dt};
        if (arrive) begin dbuf <= dac; na <= n; end
        st <= {st[1:0], seat_t}; mu <= {mu[0], mute};
        if (!mu[1] || seat) pend <= 0; else if (st[2] != st[1]) pend <= 1;
        bc <= ~bc; bclk_o <= ~bc;
        if (store) begin
            ash0 <= nash0; ash1 <= nash1; ash2 <= nash2; ash3 <= nash3;
            if (last) begin cut <= 0; if (!cut) begin aframe <= {nfr3, nfr2, nfr1, nfr0}; at <= ~at; end end
        end
        if (bc) begin
            n <= n + 1'b1;
            // S32 TDM: FSYNC high for the first 128 BCLK cells, low for
            // the second 128. It rises at cell 0, one BCLK before ch1 MSB.
            fs_o <= (n + 1'b1 < FS_CELLS[7:0]);
            if (n + 1'b1 == 8'd0) begin
                off <= `OUT_OFF;
                if (dac_lead) begin dout_o <= 1'b0; dout1_o <= 1'b0; dsh0 <= dpk0; dsh1 <= dpk1; end
                else begin                       // the first bit leaves in the cycle that sets `off`, so it asks for itself
                    dout_o <= `OUT_OFF ? 1'b0 : dpk0[255]; dout1_o <= `OUT_OFF ? 1'b0 : dpk1[255];
                    dsh0 <= {dpk0[254:0], 1'b0}; dsh1 <= {dpk1[254:0], 1'b0};
                end
            end else begin
                dout_o <= off ? 1'b0 : dsh0[255];
                dout1_o <= off ? 1'b0 : dsh1[255];
                dsh0 <= {dsh0[254:0], 1'b0};
                dsh1 <= {dsh1[254:0], 1'b0};
            end
        end
        if (seat) begin n <= {7'd64, mh ^ bc}; cut <= 1; end
    end

    always @(negedge aclk) if (bc) fs_e <= n + 1'b1 < FS_CELLS[7:0];

    wire [4:0] rank = slot[4:0] - {4'd0, adc_lead} - 5'd1;
    reg sp = 0, fin = 0, skip = 0;
    reg wrong = 0, et = 0;
    // The spare window moves with the frame end; check all eight spare
    // cells of every slot.
    wire one = sp & (ash0[0] | ash1[0] | ash2[0] | ash3[0]);
    always @(posedge aclk) begin
        sp <= store & rank[4] & rank[3]; fin <= store & last; skip <= cut;
        if (fin) begin wrong <= 0; if ((wrong | one) & ~skip) et <= ~et; end
        else if (one) wrong <= 1;
    end

    always @(posedge aclk) if (bc) mh <= ~mh;
    // MCLK = 256 x Fs at both rates: 12.288 MHz at 48 kHz, 24.576 MHz at
    // 96 kHz. PCM1690 high-speed TDM at 96 kHz needs SCKI = BCK = 256 x Fs.
    wire ml = ~bc;
`ifdef SPARTAN_PADS
    // The same levels at the same instants as below, each from its own pad: `fs_next` is FS for the time after the next change, ready a cycle ahead, because the falling edge of the pad
    // leaves half a cycle only.
    reg fs_next = 0;
    always @(posedge aclk) fs_next <= n + 1'b1 < FS_CELLS[7:0];
    wire fs_up = bc ? fs_next : fs_o, fs_down = FS_EARLY != 0 && hi ? fs_up : fs_o;
    ODDR2 #(.DDR_ALIGNMENT("NONE"), .SRTYPE("SYNC")) ofs (.Q(fs), .C0(aclk), .C1(~aclk), .CE(1'b1), .D0(fs_up), .D1(fs_down), .R(1'b0), .S(1'b0));
    (* IOB = "TRUE" *) reg mq = 0;
`ifdef DAC_CARD
    ODDR2 #(.DDR_ALIGNMENT("NONE"), .SRTYPE("SYNC")) ofs2 (.Q(fs2), .C0(aclk), .C1(~aclk), .CE(1'b1), .D0(fs_up), .D1(fs_down), .R(1'b0), .S(1'b0));
    (* IOB = "TRUE" *) reg mq2 = 0;
    (* IOB = "TRUE" *) reg bclk2_o = 0;
    always @(posedge aclk) begin mq2 <= ml; bclk2_o <= ~bc; end
    assign mclk2 = mq2, bclk2 = bclk2_o;
`endif
`else
    // MCLK stays a fabric register: the S32 has two MCLK pins (AD_MCLK,
    // DA_MCLK) on the same signal, and one ODDRX1F cannot drive two pads.
    reg mq = 0;
`endif
    always @(posedge aclk) mq <= ADC_FINDS_SPEED && hi ? mh : ml;
    assign mclk = mq;
`ifdef DAC_CARD
`ifndef SPARTAN_PADS
    reg mq2 = 0;
    always @(posedge aclk) mq2 <= ml;
    assign mclk2 = mq2, bclk2 = bclk_o, fs2 = fs;
`endif
`endif

    reg [2:0] as = 0, es = 0;
    reg ready = 0;
    always @(posedge c16) begin
        as <= {as[1:0], at}; es <= {es[1:0], et};
        if (es[2] != es[1]) spare_n <= spare_n + 1'b1;
        adc_new <= 0;
        if (as[2] != as[1]) ready <= 1;
        else if (ready && !hold) begin ready <= 0; adc <= aframe; adc_new <= 1; frames <= frames + 1'b1; end
        if (dac_upd) begin dt <= ~dt; dac_cell <= na; end
    end
endmodule
