// Copyright (c) 2026 Rieger Gergő and the OpenStagebox contributors
// A board of a few hundred cells for test_method.py: the pads of sd_rev_b, the clocks of the real `top`, and one of each part that a finished netlist has, all in use: a program in a block RAM
// behind a counter that stands for the processor, a memory of 9 bits with two clocks, one of 36 bits, a LUT memory, a product, a carry chain, the inputs on both edges of the clock.
// No firmware, and never an image for a box.
// The counters keep their names inside: a net that is a port has only one of its two names in the netlist.
module small_cpu(input clk, input resetn, output [10:0] at, output second, output reg [35:0] q = 0);
    reg [31:0] mem_addr = 0, ms = 0;
    assign at = mem_addr[13:3], second = ^ms;            // all of them, or yosys drops the upper ones
    (* rom_style = "block" *) reg [35:0] rom [0:2047];
    initial $readmemh("fw.hex", rom);
    reg [13:0] div = 0;
    always @(posedge clk) begin
        q <= rom[mem_addr[12:2]];
        if (resetn) begin mem_addr <= mem_addr + 4 + (q[1:0] == 2'd3 ? 32'd4 : 32'd0); div <= div == 15999 ? 14'd0 : div + 1'b1; if (div == 15999) ms <= ms + 1'b1; end
    end
endmodule

module small_top(input clk16, output a_clk, output reg a_txen = 0, output reg [1:0] a_txd = 0, input a_dv, input a_err, input [1:0] a_rxd, output reg n_phyrst = 0, output reg mdc = 0,
                 output reg pll_word = 0, input pll_out, input [1:0] adc_d, output reg dac_d = 0, output reg fs = 0, output reg bc = 0);
    wire clk, locked;
    DCM_SP #(.CLKFX_MULTIPLY(25), .CLKFX_DIVIDE(4)) dcm (.CLKIN(clk16), .CLKFX(clk), .LOCKED(locked));
    reg tgl = 0; always @(posedge clk) tgl <= ~tgl;
    reg rclk0 = 0; always @(posedge clk) rclk0 <= ~tgl;
    assign a_clk = rclk0;
    reg [22:0] rstc = 0; always @(posedge clk) begin if (!locked) rstc <= 0; else if (!rstc[22]) rstc <= rstc + 1'b1; n_phyrst <= rstc[22]; end
    reg [7:0] cr = 0; reg [1:0] lks = 0;
    always @(posedge clk16) begin lks <= {lks[0], locked}; if (!lks[1]) cr <= 0; else if (!cr[7]) cr <= cr + 1'b1; end
    wire [10:0] at; wire second; wire [35:0] q;
    small_cpu cpu (.clk(clk16), .resetn(cr[7]), .at(at), .second(second), .q(q));

    wire [3:0] pad;
    IDDRX1F d0 (.SCLK(clk), .RST(1'b0), .D(a_rxd[0]), .Q0(pad[0]), .Q1(pad[1]));
    IDDRX1F d1 (.SCLK(clk), .RST(1'b0), .D(a_rxd[1]), .Q0(pad[2]), .Q1(pad[3]));
    // From the program through a memory with two clocks, and through one of 36 bits
    (* ram_style = "block" *) reg [8:0] bytes [0:2047]; reg [8:0] byte_q = 0; reg [10:0] ra = 7;
    integer i; initial for (i = 0; i < 2048; i = i + 1) bytes[i] = i ^ 9'h0A5;
    always @(posedge clk16) if (at[0]) bytes[at] <= q[8:0];
    always @(posedge clk) begin ra <= ra + 11'd37; byte_q <= bytes[ra]; end
    (* ram_style = "block" *) reg [35:0] wide [0:511]; reg [35:0] wide_q = 0;
    initial for (i = 0; i < 512; i = i + 1) wide[i] = i * 36'h1234567;
    always @(posedge clk) begin if (tgl) wide[{ra[8:1], 1'b1}] <= {byte_q, pad, ra, byte_q, 3'd5}; wide_q <= wide[{ra[7:0], 1'b0}]; end
    // A LUT memory that nobody has given a start value: it is 0 in the chip
    reg [3:0] few [0:15]; always @(posedge clk) if (byte_q[0]) few[byte_q[4:1]] <= byte_q[8:5];
    reg signed [35:0] product = 0; always @(posedge clk16) product <= $signed(q[17:0]) * $signed(q[35:18]);
    reg [23:0] sum = 24'h800001;                         // begins with two bits at 1
    always @(posedge clk) sum <= sum + {few[ra[3:0]], wide_q[19:0]} + product[31:8] + (a_dv ? 24'd1 : 24'd0) + a_err;
    always @(posedge clk) if (tgl) begin a_txd <= sum[23:22]; mdc <= sum[20] ^ sum[3]; end
    reg [7:0] pc = 0; reg [23:0] sh = 0; reg [1:0] adc_s = 0;
    always @(posedge pll_out) begin pc <= pc + 1'b1; bc <= pc[0]; fs <= pc[7:1] == 0; adc_s <= adc_d; if (pc[0]) sh <= pc[7:1] == 0 ? sum : {sh[22:0], adc_s[0] ^ adc_s[1]}; end
    always @(negedge pll_out) dac_d <= sh[23];
    always @(posedge clk16) pll_word <= second;
endmodule

module board(
    input clk16,
    output a_clk, output a_txen, output [1:0] a_txd, input a_dv, input a_err, input [1:0] a_rxd,
    output b_clk, output b_txen, output [1:0] b_txd, input b_dv, input b_err, input [1:0] b_rxd,
    output phy_rst_n, output mdc, inout mdio,
    input spi_clk, input spi_mosi, inout spi_miso, input sel_registers_n, input sel_peripherals_n,
    output pll_word, output pll_cs_n, output pll_sck, output pll_din, input pll_out,
    input [1:0] adc_d, output dac_d, output [1:0] frame, output [2:0] bit_clock,
    output adc_cs_n, output dac_cs_n, output converter_rst_n, output control_sck, output control_sdo,
    output preamp_latch, output preamp_off);
    wire fs, bc;
    small_top unit (.clk16(clk16), .a_clk(a_clk), .a_txen(a_txen), .a_txd(a_txd), .a_dv(a_dv), .a_err(a_err), .a_rxd(a_rxd), .n_phyrst(phy_rst_n), .mdc(mdc), .pll_word(pll_word), .pll_out(pll_out),
        .adc_d(adc_d), .dac_d(dac_d), .fs(fs), .bc(bc));
    assign frame = {2{fs}}, bit_clock = {3{bc}}, b_clk = a_clk, b_txen = b_dv & b_err, b_txd = b_rxd;
    assign mdio = phy_rst_n ? 1'bz : 1'b0, spi_miso = sel_registers_n ? 1'bz : spi_mosi;
    assign pll_cs_n = sel_peripherals_n, pll_sck = spi_clk, pll_din = spi_mosi, adc_cs_n = 1'b1, dac_cs_n = 1'b1, converter_rst_n = 1'b0, control_sck = mdio, control_sdo = 1'b0;
    assign preamp_latch = 1'b0, preamp_off = 1'b1;
endmodule
