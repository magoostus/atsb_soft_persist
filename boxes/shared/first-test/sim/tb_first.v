// Copyright (c) 2026 Rieger Gergő and the OpenStagebox contributors
`timescale 1ns/1ps
// The whole test image at its pins, with its own program: two PHYs, the original controller and the PLL around it. test_first.py is the network and judges the files below. A file of its own
// because the bench of the SD16 (tb_top.v) has the converters and the preamp chain of that box around it, and looks into parts that this image does not have.
//
// BOARD_LINES: the file here with the board of a Lattice box, `top` as `unit` inside; without it `top` alone, for the old DL32 and S32.
//
// The controller does what is known of its bus: version, status, state of the mailbox, register 0x0E, then a transfer to the PLL behind the value of register 0x0B that this box has for it, then
// transfers behind the others, which must not get through, among them a word for the preamp chain. It goes on for as long as the simulation runs, and asks for the status as the original does.
//   controller.txt  what it reads                     pll.txt   what reaches the PLL
//   levels.txt      every change of a ball that has to stand still, and the end of the run
//   phys.txt        address, register and value of every answer on the management bus of the PHYs that is not the one before for that register: the truth for the page, whatever the model is
// Said behind the simulator:
//   +hostile        the outputs of the processor are forced to everything that could open something: key of the preamps, "normal operation", mailbox full, LED pattern, double speed
//   +silent         the controller never says a word
//   +restart=<ms>   the processor starts again then
//   +chain=<bits>   length of the word for the preamps              +more   register 0x0B gets 5 and 0x109 too
//   +half=<ps>      half a period of the clock of the PLL, 0: none   +deaf   the PHY of port B never answers
module tb_first;
    reg clk100 = 0; always #5 clk100 = ~clk100;
    reg clk16 = 0; always #31.25 clk16 = ~clk16;
    wire rclk0, rclk1, txen0, txen1, miso, mdc, n_phyrst, pll_in, pll_cs_n, pll_din, pll_sck; wire [1:0] txd0, txd1;
    reg sck = 0, sel0_n = 1, sel1_n = 1, mosi = 0; wire mdio; pullup (mdio); pulldown (miso);

    reg pll_out = 0; integer half; initial begin if (!$value$plusargs("half=%d", half)) half = 20345; if (half) forever #(half / 1000.0) pll_out = ~pll_out; end

    // The PHYs as in tb_top.v: data 14 ns behind the clock, which is 8.3 ns late at their pins.
    reg pclk = 0, phyc = 0, pen = 0; wire over; wire [1:0] pdv, t0; wire [3:0] pd; reg [1:0] dv = 0; reg [3:0] rxd = 0;
    always @(clk100) pclk <= #8.3 clk100;
    always @(rclk0) phyc <= #8.3 rclk0;
    always @(negedge pclk) pen <= phyc;
    wire quiet; wire [1:0] cable;
    rmii_live src (.clk(pclk), .en(pen), .quiet(quiet), .dv(pdv), .d(pd), .sfd(t0), .over(over), .cable(cable));
    always @(pdv or pd or cable) begin dv <= #13 pdv & cable; rxd <= #13 pd & {{2{cable[1]}}, {2{cable[0]}}}; end
    rmii_writer #(.FILE("/dev/stdout")) out (.clk(rclk0), .en(1'b1), .on(cable[0]), .txen(txen0), .txd(txd0));
    rmii_writer #(.FILE("/dev/stdout"), .TAG("B")) out_b (.clk(rclk1), .en(1'b1), .on(cable[1]), .txen(txen1), .txd(txd1));
    assign quiet = out.quiet > 8 && out_b.quiet > 8;
    reg deaf; initial deaf = $test$plusargs("deaf");
    // KSZ_PHYS, as in tb_top.v: a gateware that has to find two KSZ8081, which both answer at address 0 at first.
`ifdef KSZ_PHYS
    phy_model #(.ADDR(0), .KIND(2)) phy_a (.nrst(n_phyrst), .mdc(mdc), .mdio(mdio), .link(cable[0]));
    phy_model #(.ADDR(3), .KIND(2)) phy_b (.nrst(n_phyrst & ~deaf), .mdc(mdc), .mdio(mdio), .link(cable[1]));
`else
    phy_model #(.ADDR(0)) phy_a (.nrst(n_phyrst), .mdc(mdc), .mdio(mdio), .link(cable[0]));
    phy_model #(.ADDR(1)) phy_b (.nrst(n_phyrst & ~deaf), .mdc(mdc), .mdio(mdio), .link(cable[1]));
`endif

    // Who answers what there: 32 ones, start, read, address, register, two bits of turnaround, 16 of data.
    reg [63:0] smi = 0; reg [15:0] said [0:1023]; integer fm, at_smi;
    initial begin fm = $fopen("phys.txt", "w"); for (at_smi = 0; at_smi < 1024; at_smi = at_smi + 1) said[at_smi] = 16'hxxxx; end
    wire [63:0] smi_n = {smi[62:0], mdio};
    always @(posedge mdc) if (smi_n[63:28] == {32'hFFFFFFFF, 4'b0110}) begin
        if (said[smi_n[27:18]] !== smi_n[15:0]) begin $fwrite(fm, "%0d %0d %h\n", smi_n[27:23], smi_n[22:18], smi_n[15:0]); $fflush(fm); end
        said[smi_n[27:18]] <= smi_n[15:0]; smi <= 0;
    end else smi <= smi_n;

`ifdef BOARD_LINES
`include `BOARD_LINES
`define TOP dut.unit
    assign dut.unit.sim_clk100 = clk100, dut.unit.sim_clk16 = clk16, dut.unit.sim_drck = 1'b0, dut.unit.sim_shift = 1'b0;
    defparam dut.unit.RSTW = 6, dut.unit.GATE = 160000;
`else
    localparam STILL = 2;                // the two resets of the converters
    wire [STILL-1:0] still;
    top #(.RSTW(6), .GATE(160000)) dut (.fpgaclk(1'b0),
        .phy0_rclk(rclk0), .phy0_txen(txen0), .phy0_txd(txd0), .phy0_dv(dv[0]), .phy0_err(1'b0), .phy0_rxd(rxd[1:0]),
        .phy1_rclk(rclk1), .phy1_txen(txen1), .phy1_txd(txd1), .phy1_dv(dv[1]), .phy1_err(1'b0), .phy1_rxd(rxd[3:2]),
        .n_phyrst(n_phyrst), .phymdc(mdc), .phymdio(mdio),
        .spi_clk(sck), .sel0_n(sel0_n), .sel1_n(sel1_n), .spi_mosi(mosi), .spi_miso(miso), .u1tx(1'b1), .u1rx(1'b1),
        .pll_in(pll_in), .pll_cs_n(pll_cs_n), .pll_din(pll_din), .pll_sck(pll_sck), .pll_out(pll_out), .adc_rst_n(still[1]), .dac_rst_n(still[0]), .init_b(1'b1),
        .sim_clk100(clk100), .sim_clk16(clk16), .sim_dbg(), .sim_drck(1'b0), .sim_shift(1'b0), .sim_tdo());
`define TOP dut
`endif

    // ---------------------------------------------------------------- balls that stand still
    integer fl, fc, fp; reg hostile; initial hostile = $test$plusargs("hostile");
    initial begin fl = $fopen("levels.txt", "w"); fc = $fopen("controller.txt", "w"); fp = $fopen("pll.txt", "w"); #0.001 $fwrite(fl, "0 %b\n", still); end
    always @(still) if ($realtime > 0.001) $fwrite(fl, "%0d %b\n", $time, still);
    // The answer line to the controller is the data line of the flash too on the old boxes: it may be ours only while the controller reads a register of ours.
    integer loose = 0; always @(posedge clk16) if (`TOP.miso_oe && sel0_n && `TOP.mb.s0 == 3'b111) loose = loose + 1;
    always @(posedge clk16) if (`TOP.trap) begin $display("the processor has stopped"); $finish; end

    // ---------------------------------------------------------------- the original controller
`ifndef MCU_PLL
`define MCU_PLL 3'd0
`endif
    localparam [2:0] PLL = `MCU_PLL;
    reg [31:0] answer; integer bits = 0; reg [23:0] heard = 0;
    always @(posedge pll_sck) if (!pll_cs_n) begin heard = {heard[22:0], pll_din}; bits = bits + 1; end
    always @(posedge pll_cs_n) if ($time > 0) begin $fwrite(fp, "%0d %h\n", bits, heard); bits = 0; heard = 0; end
    integer astray = 0; always @(posedge pll_sck or posedge pll_din) if (pll_cs_n) astray = astray + 1;
    task shift(input integer n, input [32:0] v);
        integer k;
        for (k = n - 1; k >= 0; k = k - 1) begin mosi = v[k]; #190 sck = 1; answer = {answer[30:0], miso}; #190 sck = 0; end
    endtask
    task frame(input [32:0] v); begin sel0_n = 0; #400 shift(33, v); #200 sel0_n = 1; #400; end endtask
    task write_reg(input [31:0] a, input [31:0] v); begin frame({1'b1, a}); frame({1'b0, v}); end endtask
    task read_reg(input [31:0] a); begin frame({2'b11, a[30:0]}); frame(33'd0); $fwrite(fc, "%h %h\n", a, answer); end endtask
    task peripheral(input [2:0] who, input [23:0] v); begin write_reg(32'h0B, who); sel1_n = 0; #400 shift(24, v); #200 sel1_n = 1; #1600; end endtask
    integer chain, j; initial if (!$value$plusargs("chain=%d", chain)) chain = 0;
    task preamps; begin write_reg(32'h0B, 1); sel1_n = 0; #400; for (j = 0; j < chain; j = j + 1) shift(1, ~j[2]); #200 sel1_n = 1; #1600; end endtask
    integer word = 0;                    // of the mailbox, in turns
    integer at; initial if ($value$plusargs("restart=%d", at)) begin #(at * 1000000.0) force `TOP.cr = 0; #10000 release `TOP.cr; $fwrite(fl, "restart\n"); end
    integer k;
    reg more; initial more = $test$plusargs("more");
    initial if ($test$plusargs("silent")) begin wait (over); #1000 $fwrite(fl, "end %0d %0d\n", loose, astray); $finish; end else begin
        #20000 read_reg(32'h10); read_reg(32'h0F); write_reg(32'h0E, 32'hFFFFFFFF); write_reg(32'h0E, 32'h18020001);
        peripheral(PLL, 24'h9E018B);
        for (k = 0; k < 4; k = k + 1) if (k != PLL && k != 1) peripheral(k, 24'h923456);
        if (more) begin write_reg(32'h0B, 5); write_reg(32'h0B, 32'h109); end
        preamps;
        peripheral(PLL, 24'h9E0355);
        if (hostile) begin
            force `TOP.cpu.pre_ok = 1; force `TOP.cpu.mcu_run = 1; force `TOP.cpu.mb_go = 1; force `TOP.cpu.led = 0; force `TOP.cpu.clkctl = 3'b111;
            force `TOP.cpu.mb_we = 1; force `TOP.cpu.mb_wd = 32'hFFFFFFFF; force `TOP.cpu.adda_seat = 1; force `TOP.cpu.aud_we = 1; force `TOP.cpu.dbg = {128{1'b1}};
        end
        while (!over) begin
            read_reg(32'h0F); read_reg(32'h43002); read_reg(32'h42000 + word); word = word == 14 ? 0 : word + 1; read_reg(32'h20098); read_reg(32'h53002);
            if (hostile) preamps;
            #300000;
        end
        $fwrite(fl, "end %0d %0d\n", loose, astray);
        $finish;
    end
endmodule
