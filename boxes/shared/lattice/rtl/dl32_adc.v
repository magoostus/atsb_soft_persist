// Copyright (c) 2026 ATSB contributors
// DL32 B only. Observe existing data and clocks, never feed the audio path.
// Milliseconds use the SoC's free-running configuration time, independent of PTP.
// Word 0 at 0x100 snapshots all words. 65535 unseen, 65534 late or saturated.
module dl32_adc(
    input clk, input [31:0] ms, input pll_ok, input requested, input released, input run,
    input aclk, input [3:0] pins, input frame, input [767:0] adc,
    input latch, input [4:0] index, output [15:0] value);

    // Each sampled pin change sets a request. Multiple changes can coalesce
    // until acknowledged. No pulse-width assumptions between aclk and clk.
    reg [3:0] prev = 0, req = 0;
    (* async_reg = "true" *) reg [3:0] ack1 = 0, ack2 = 0;
    (* async_reg = "true" *) reg [3:0] sync1 = 0, sync2 = 0;
    reg [3:0] ack = 0;
    always @(posedge aclk) begin
        prev <= pins;
        ack1 <= ack;
        ack2 <= ack1;
        req <= req ^ ((prev ^ pins) & ~(ack2 ^ req));
    end
    always @(posedge clk) begin
        sync1 <= req;
        sync2 <= sync1;
        ack <= sync2;
    end
    wire [3:0] edges = sync2 ^ ack;

    // The frame strobe and all four unpacked groups are already in clk.
    // Observe the registered words before the level and packet logic.
    reg [31:0] present = 0;
    reg fresh = 0;
    genvar j;
    generate for (j=0; j<32; j=j+1) begin: words
        always @(posedge clk) if (frame) present[j] <= |adc[24*j+:24];
    end endgenerate
    always @(posedge clk) fresh <= frame && released;
    wire take = fresh && released;

    reg sat = 0, old_pll = 0, old_release = 0, before_speed = 0;
    wire [15:0] stamp = sat ? 16'hfffe : ms[15:0];
    reg [15:0] pll_ms = 16'hffff, reset_ms = 16'hffff, run_ms = 16'hffff, frame_ms = 16'hffff;
    reg [15:0] request_ms = 16'hffff;
    reg [15:0] releases = 0, losses = 0;
    // Rolling history is separate from immutable first events. Skip the
    // partial window at startup and after any reset of the converters.
    reg epoch = 0, armed = 0, ready = 0;
    wire boundary = ms[7] != epoch;
    reg [15:0] frames = 0, total = 0;
    reg [3:0] changed = 0, raw = 0;
    wire [3:0] captured;
    wire [15:0] flags = {2'b0, requested, before_speed, run, released, pll_ok, ready, captured, raw};
    wire [383:0] live;
    assign live[127:0] = {losses,releases,total,frame_ms,run_ms,reset_ms,pll_ms,flags};
    always @(posedge clk) begin
        if (ms[15:0]==16'hfffe) sat <= 1;
        old_pll <= pll_ok;
        old_release <= released;
        if (requested && &request_ms) request_ms <= stamp;
        if (pll_ok && &pll_ms) pll_ms <= stamp;
        if (run && &run_ms) run_ms <= stamp;
        if (take && &frame_ms) frame_ms <= stamp;
        if (!pll_ok && old_pll && losses < 16'hfffe) losses <= losses+1'b1;
        if (released && !old_release) begin
            if (releases < 16'hfffe) releases <= releases+1'b1;
            if (&reset_ms) begin reset_ms <= stamp; before_speed <= !pll_ok; end
        end
        epoch <= ms[7];
        if (!released) begin
            armed <= 0; ready <= 0; frames <= 0; total <= 0; raw <= 0; changed <= 0;
        end else if (boundary) begin
            armed <= 1; ready <= armed;
            total <= frames; frames <= {15'd0,take};
            raw <= changed; changed <= edges;
        end else begin
            if (take) frames <= frames + 1'b1;
            changed <= changed | edges;
        end
    end
    generate for (j=0; j<4; j=j+1) begin: lane
        wire nz = |present[j*8+:8];
        reg [15:0] edge_ms = 16'hffff, nz_ms = 16'hffff, eight_ms = 16'hffff;
        reg [15:0] count = 0, last = 0;
        reg [2:0] streak = 0;
        assign captured[j] = |last;
        assign live[(8+j)*16+:16] = edge_ms;
        assign live[(12+j)*16+:16] = nz_ms;
        assign live[(16+j)*16+:16] = last;
        assign live[(20+j)*16+:16] = eight_ms;
        always @(posedge clk) begin
            if (released && edges[j] && &edge_ms) edge_ms <= stamp;
            if (take && nz && &nz_ms) nz_ms <= stamp;
            if (!released) begin count <= 0; last <= 0; streak <= 0; end
            else begin
                if (boundary) begin last <= count; count <= {15'd0,take && nz}; end
                else if (take && nz) count <= count + 1'b1;
                if (take) begin
                    streak <= nz ? streak + 1'b1 : 3'd0;
                    if (nz && &streak && &eight_ms) eight_ms <= stamp;
                end
            end
        end
    end endgenerate
    reg [383:0] snapshot = 0;
    always @(posedge clk) if (latch) snapshot <= {request_ms,live[383:16]};
    wire [511:0] data = {112'b0,snapshot,flags};
    assign value = data[16*index+:16];
endmodule

// Boot only. One count per 16 MHz edge, independent of PTP, RX and Fs.
// A low request always wins. A speed interruption before first release
// restarts the interval, even while waiting for the MCU. After first release
// the reset pin follows the MCU on each clock, including explicit resets.
module dl32_adc_start(
    input clk16, input pll_ok, input request,
    output reg reset_n = 0, output reg started = 0);
    localparam [18:0] LAST = 19'd319999;
    reg [18:0] stable = 0;
    wire eligible = pll_ok && stable == LAST;
    always @(posedge clk16) begin
        if (!started) begin
            if (!pll_ok) stable <= 0;
            else if (stable != LAST) stable <= stable + 1'b1;
            if (eligible && request) started <= 1;
        end
        reset_n <= request && (started || eligible);
    end
endmodule
