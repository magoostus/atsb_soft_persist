// Copyright (c) 2026 ATSB contributors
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
