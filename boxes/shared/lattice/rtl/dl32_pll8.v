// Copyright (c) 2026 ATSB contributors and S32 AoIP port contributors
// Copyright (c) 2026 Rieger Gergő and the OpenStagebox contributors
// Reference adapted from ATSB flasher-0.14.5 clock_chip.v. Use the S32 SPI helper with the
// rate and signed trim of the ATSB sample clock. Only 44.1/48 kHz are enabled.
module dl32_pll8 (
    input clk16, input clk100, input resetn, input [17:0] rate, input [23:0] trim,
    input [2:0] ctl, input pll_clk, output reg ref64 = 0,
    output reg cs_n = 1, output reg sck = 0, output reg din = 0,
    output reg speed_ok = 0
);
    wire at48 = rate == 18'd48000;
    wire valid = resetn && ctl == 3'b001 && (at48 || rate == 18'd44100);
    // Count in the same 1/16384 Hz units as sample_clock. No rounded
    // phase increment. 128 transitions per sample give 64 full periods.
    wire [32:0] step = {1'b0,rate,14'b0} + {{9{trim[23]}},trim};
    reg [32:0] held = 0;
    localparam signed [35:0] TURN = 36'sd25600000000;
    reg signed [35:0] phase = -TURN, up = 0, back = 0;
    // Hold the bus until acknowledged. A trim change never resets phase.
    reg request = 0, ack = 0;
    (* async_reg = "true" *) reg [1:0] ack16 = 0;
    (* async_reg = "true" *) reg [2:0] req100 = 0, on100 = 0;
    reg on16 = 0;
    always @(posedge clk16) begin
        on16 <= valid;
        ack16 <= {ack16[0], ack};
        if (valid && ack16[1] == request && held != step) begin
            held <= step;
            request <= !request;
        end
    end
    always @(posedge clk100) begin
        on100 <= {on100[1:0], on16};
        req100 <= {req100[1:0], request};
        if (req100[2] != ack) begin
            up <= {2'b0,held,1'b0};
            back <= $signed({2'b0,held,1'b0}) - TURN;
            ack <= req100[2];
        end
    end
    wire cs, serial_clk, serial_data, done;
    always @(posedge clk100) begin
        if (!on100[2]) begin phase <= -TURN; ref64 <= 0; end
        else begin
            phase <= phase + (phase[35] ? up : back);
            if (!phase[35]) ref64 <= ~ref64;
        end
    end
    s32_cs2000 #(.HALF_ENABLE(1)) spi (.clk(clk100), .ready(on100[2]),
        .cs_n(cs), .cclk(serial_clk), .cdata(serial_data), .done(done));
    // Align the three pad outputs and suppress decode glitches.
    always @(posedge clk100) begin
        cs_n <= cs;
        sck <= serial_clk;
        din <= serial_data;
    end

    // The S32 programming sequence allows the output during acquisition.
    // Count PLL_OUT/256 for two consecutive 1 ms gates before permitting
    // RUN. The existing 100 us lost-frame watchdog still acts independently.
    reg [7:0] prescale = 0;
    always @(posedge pll_clk) prescale <= prescale + 1'b1;
    (* async_reg = "true" *) reg [2:0] sample = 0;
    (* async_reg = "true" *) reg [1:0] programmed = 0;
    reg [13:0] gate = 0;
    reg [7:0] count = 0;
    reg previous = 0, last48 = 0;
    wire rise = sample[1] && !sample[2];
    wire [8:0] total = {1'b0,count} + rise;
    wire in_range = at48 ? (total >= 95 && total <= 97) : (total >= 87 && total <= 89);
    always @(posedge clk16) begin
        sample <= {sample[1:0], prescale[7]};
        programmed <= {programmed[0], done};
        last48 <= at48;
        if (!valid || !programmed[1] || last48 != at48) begin
            gate <= 0; count <= 0; previous <= 0; speed_ok <= 0;
        end else if (gate == 15999) begin
            gate <= 0; count <= 0; previous <= in_range;
            speed_ok <= previous && in_range;
        end else begin
            gate <= gate + 1'b1;
            if (rise && !(&count)) count <= count + 1'b1;
        end
    end
endmodule
