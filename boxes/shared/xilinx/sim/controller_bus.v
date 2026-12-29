// Copyright (c) 2026 Rieger Gergő and the OpenStagebox contributors
// What the benches of the boards (<box>_tb.v) share, included at the top of their module: the clocks, which stand still at first; the lines that every board has; a check that ends the run; the
// bus of the original controller, 33 bits a frame; and what every board must do, step by step, in tasks. The numbers that the controller expects are written here a second time on purpose.
// A bench has the instance `dut` with `top` as `unit` inside, and says in `quiet` that nothing is on its lines to the output converters.
    reg go = 0, clk100 = 0, clk16 = 0;               // the clocks stand still at first, as while the FPGA has just been loaded
    always #5 if (go) clk100 = ~clk100;
    always #31.25 if (go) clk16 = ~clk16;
    reg pll_out = 0; always #20.345 if (go) pll_out = ~pll_out;          // 512 x 48 kHz

    reg sck = 0, sel0_n = 1, sel1_n = 1, mosi = 0;
    wire txen0, txen1, phyrst, mdc, mdio, miso, pll_in, pll_cs_n, pll_din, pll_sck, mclk, bclk, fsync, adc_rst_n, dac_mclk, dac_bclk, dac_fsync, dac_rst_n, quiet;
    pullup (mdio);

    task must(input ok, input [8*60-1:0] what);
        if (ok !== 1'b1) begin $display("WRONG at %0d ns: %0s", $time, what); $finish; #1; end
    endtask

    reg [31:0] got;
    task shift_out(input integer n, input [32:0] v);
        integer k;
        for (k = n - 1; k >= 0; k = k - 1) begin mosi = v[k]; #190 sck = 1; if (k < 32) got[k] = miso; #190 sck = 0; end
    endtask
    task frame(input flag, input [31:0] v); begin sel0_n = 0; #400 shift_out(33, {flag, v}); #200 sel0_n = 1; #400; end endtask
    task write_reg(input [31:0] a, input [31:0] v); begin frame(1'b1, a); frame(1'b0, v); end endtask
    task read_reg(input [31:0] a); begin frame(1'b1, a | 32'h80000000); frame(1'b0, 0); end endtask

    // ---------------------------------------------------------------- all the time
    reg asked_adc = 0, asked_dac = 0;
    always @(posedge clk16) begin
        must(quiet, "sound at the outputs without a locked network");
        must({dac_mclk, dac_bclk, dac_fsync} === {mclk, bclk, fsync}, "the clocks of the two boards differ");
        must(!(adc_rst_n && !asked_adc) && !(dac_rst_n && !asked_dac), "a converter released that the controller holds");
    end
    // MISO is shared with the flash: ours only while the controller has selected us, and for at most 4 cycles of 16 MHz after that.
    always @(posedge sel0_n) if (go) begin #260 must(sel0_n !== 1'b1 || miso === 1'bz, "MISO driven while the FPGA is not selected"); end
    always @(posedge clk16) if (sel0_n && !dut.unit.miso_oe) must(miso === 1'bz, "MISO driven while the FPGA is not selected");

    // ---------------------------------------------------------------- one after the other
    integer i, n; reg [31:0] head;
    task before_the_clock;               // the FPGA has just started, and no clock has come yet
        begin
            #100000 must(adc_rst_n === 1'b0 && dac_rst_n === 1'b0, "the converters are not in reset at the start");
            must(quiet && phyrst === 1'b0 && txen0 === 1'b0 && txen1 === 1'b0 && pll_cs_n === 1'b1, "levels at the start");
            must(miso === 1'bz, "MISO at the start");
        end
    endtask
    task first_reads(input [31:0] version);          // the clocks run. Register 0x0F stays in `got`
        begin
            go = 1; #50000;
            read_reg(32'h10); must(got === version, "the version that this controller expects");
            read_reg(32'h0F); must(got[31] === 1'b0, "normal operation is reported too early");
        end
    endtask
    task resets_and_pll;
        begin
            // Resets: bit 28 the ADCs, 27 the DACs.
            asked_adc = 1; write_reg(32'h0E, 32'h10000000); #1000 must(adc_rst_n && !dac_rst_n, "bit 28 is the reset of the ADCs");
            asked_dac = 1; write_reg(32'h0E, 32'h08000000); #1000 must(!adc_rst_n && dac_rst_n, "bit 27 is the reset of the DACs");
            write_reg(32'h0E, 32'h18000000); #1000 must(adc_rst_n && dac_rst_n, "both released");
            // The PLL hears the controller with 2 in register 0x0B, and with nothing else.
            for (i = 0; i < 8; i = i + 1) begin
                write_reg(32'h0B, i); sel1_n = 0; #400 must(pll_cs_n === (i != 2), "selection of the PLL");
                for (n = 0; n < 8; n = n + 1) begin mosi = $random; #190 sck = 1; #20 must({pll_sck, pll_din} === (i == 2 ? {1'b1, mosi} : 2'b00), "lines of the PLL"); #170 sck = 0; end
                sel1_n = 1; #20 must(pll_cs_n === 1'b1, "the PLL stays selected"); #1000;
            end
        end
    endtask
    task first_message;                  // the program gets the mailbox ready; what is in the message is a matter of the board
        begin
            wait (dut.unit.mb_full); #10000;
            read_reg(32'h43002); must(got[0], "no message");
            read_reg(32'h42000); head = got; must(head[7:0] == 8'd1 && head[15:8] == 8'd15, "head of the message");
        end
    endtask
    task goes_on;                        // the program goes on: no network, so no sound. Then the controller resets the converters
        begin
            #20000000 must(!dut.unit.trap, "the processor has stopped");
            write_reg(32'h0E, 0); #1000 must(!adc_rst_n && !dac_rst_n, "the controller takes the converters back");
        end
    endtask
