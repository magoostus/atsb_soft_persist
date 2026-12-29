// Copyright (c) 2026 Rieger Gergő and the OpenStagebox contributors
// Model of the stereo converters at the lines of stereo_out.v, for the benches of the whole box: `played` and `strobe` are what the model of the 8 channel DAC gives there. It knows I2S
// from the data sheets of such parts and finds the frame from LRCK and BCLK alone. `errors` counts halves that have not 32 bits, a 1 behind the 24 bits of a sample, and lines that
// change less than 10 ns before or after the edge that reads them. Which output hangs on which half of a line: STEREO_ORDER, as in stereo_out.v.
`timescale 1ns/1ps
`ifndef STEREO_ORDER
`define STEREO_ORDER FEDCBA9876543210
`endif
module stereo_dac_model #(parameter LINES = 4)(input bclk, input lrck, input [LINES-1:0] d, output reg [48*LINES-1:0] played = 0, output reg strobe = 0);
    localparam [63:0] ORDER = 64'h`STEREO_ORDER;
    integer errors = 0, n = 0, i;
    reg [31:0] sh [0:LINES-1]; reg [31:0] left [0:LINES-1]; reg lr = 0; realtime moved = 0, read = 0;
    always @(d or lrck) begin moved = $realtime; if ($realtime > 0 && $realtime - read < 10.0) errors = errors + 1; end
    always @(posedge bclk) begin
        read = $realtime; if (read - moved < 10.0) errors = errors + 1;
        n = n + 1;
        for (i = 0; i < LINES; i = i + 1) sh[i] = {sh[i][30:0], d[i]};
        if (lrck !== lr) begin                           // this edge has read the last bit of the half before
            lr = lrck;
            if (n != 32) errors = errors + 1;
            n = 0;
            for (i = 0; i < LINES; i = i + 1) if (sh[i][7:0] != 0) errors = errors + 1;
            if (lr) for (i = 0; i < LINES; i = i + 1) left[i] = sh[i];
            else begin
                for (i = 0; i < LINES; i = i + 1) begin played[24*ORDER[8*i +: 4] +: 24] = left[i][31:8]; played[24*ORDER[8*i + 4 +: 4] +: 24] = sh[i][31:8]; end
                strobe = ~strobe;
            end
        end
    end
endmodule
