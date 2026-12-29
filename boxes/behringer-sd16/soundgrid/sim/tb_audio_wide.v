// Copyright (c) 2026 Rieger Gergő and the OpenStagebox contributors
`timescale 1ns/1ps
// Bench of the audio path with 32 inputs and 16 outputs (WIDE_AUDIO in rtl/audio/audio.v): all 8 transmit streams at once, two of them looped back into the reception. The bench only
// writes registers and numbers the samples: input i gives {i, date}. tests/sim/test_audio_wide.py says what is asked for (setup.hex) and checks what comes out.
//   setup.hex      registers to write, {number[7:0], value[31:0]} a line, up to FFFFFFFFFF
//   wide_tx.txt    each frame sent: master counter when it begins, then its bytes, check sequence included
//   wide_dac.txt   at each sample: master counter, the 16 outputs
//   wide_pk.txt    peaks of the 48 channels
// -DCYCLES: 16 MHz cycles between two samples, 333 (48 kHz) or 166 (96 kHz, a little fast).
`ifndef CYCLES
`define CYCLES 333
`endif
module tb_audio_wide;
    reg c16 = 0; always #31.25 c16 = ~c16;
    reg clk = 0; always #5 clk = ~clk;
    reg en = 0; always @(posedge clk) en <= ~en;
    reg [8:0] div = 0; reg tick = 0; reg [31:0] st = 1000;
    localparam [31:0] OFF = 32'd5000;
    reg [767:0] adc = 0; integer a;
    always @(posedge c16) begin
        tick <= 0;
        if (div == `CYCLES - 1) begin
            div <= 0; tick <= 1; st <= st + 1;
            for (a = 0; a < 32; a = a + 1) adc[24*a +: 24] <= {a[4:0], 19'd0} | ((st + 1 + OFF) & 32'h7FFFF);
        end else div <= div + 1;
    end

    reg we = 0, re = 0; reg [6:0] ra = 0; reg [31:0] wd = 0; wire [31:0] rd;
    wire txen, hold; wire [1:0] txd; wire [191:0] near, far; wire f_end, f_ok;
    localparam [47:0] MAC = 48'h010038445302;            // 02:53:44:38:00:01, first byte in the least significant one
    eth_rxq #(.LW(8)) rxq (.clk(clk), .en(en), .dv(txen), .d(txd), .mac(MAC), .n_good(), .n_bad(), .n_lost(),
        .f_end(f_end), .f_ok(f_ok), .cclk(c16), .st(st), .avail(), .len(), .ts(), .raddr(9'd0), .rdata(), .pop(1'b0));
    reg restart = 0;
    audio dut (.aes(far), .aes_rate(), .c16(c16), .tick(tick), .st(st), .reg_we(we), .reg_re(re), .reg_a(ra), .reg_wd(wd), .reg_rd(rd),
               .adc(adc), .dac(near), .busy(), .spare_rd(1'b0), .spare(), .trims(1'b1), .quiet(1'b0), .restart(restart),
               .clk(clk), .rx_en(en), .rx_dv(txen), .rx_d(txd), .mac(MAC), .rx_end(f_end), .rx_ok(f_ok),
               .tx_en(en), .txq_idle(1'b1), .tx_hold(hold), .txen(txen), .txd(txd), .mtx(), .mtt());
    task wr(input [6:0] n, input [31:0] d); begin @(posedge c16); #1 we = 1; ra = n; wd = d; @(posedge c16); #1 we = 0; end endtask

    integer ft, fd, fp, k; reg [1:0] cnt = 0; reg [7:0] sh = 0; reg in_f = 0, sfd = 0;
    always @(posedge clk) if (en) begin
        if (txen) begin
            in_f <= 1;
            if (!sfd) begin if (txd == 2'b11) begin sfd <= 1; cnt <= 0; $fwrite(ft, "%0d ", dut.mt); end end
            else begin sh = {txd, sh[7:2]}; cnt <= cnt + 1; if (cnt == 3) $fwrite(ft, "%02x", sh); end
        end else if (in_f) begin in_f <= 0; sfd <= 0; $fwrite(ft, "\n"); end
    end
    always @(posedge c16) if (tick) begin
        $fwrite(fd, "%0d", dut.mt);
        for (k = 0; k < 16; k = k + 1) $fwrite(fd, " %0d", {far, near} >> 24 * k & 24'hFFFFFF);
        $fwrite(fd, "\n");
    end
    reg [39:0] setup [0:4095]; integer i; reg [31:0] v;
    initial begin
        $readmemh("setup.hex", setup);
        ft = $fopen("wide_tx.txt", "w"); fd = $fopen("wide_dac.txt", "w");
        #2000 wr(1, OFF);
        #6000000;                                        // every slot has been emptied once, as on the board
        for (i = 0; setup[i] != 40'hFFFFFFFFFF; i = i + 1) wr(setup[i][38:32], setup[i][31:0]);
        #14000000;
        fp = $fopen("wide_pk.txt", "w");
        for (i = 0; i < 48; i = i + 1) begin
            if (i % 24 == 0) wr(29, i / 24);
            @(posedge c16); #1 re = 1; ra = 8 + i % 24; @(posedge c16); #1 re = 0; $fwrite(fp, "%0d\n", rd[23:0]);
        end
        @(posedge c16); #1 re = 1; ra = 1; @(posedge c16); #1 ra = 2; v = rd; @(posedge c16); #1 re = 0; $fwrite(fp, "%0d %0d\n", v, rd);
        $fclose(fp);
        // The processor starts again: no packet begins any more.
        restart = 1; #1000000 $fwrite(ft, "restart\n"); #3000000;
        $fclose(ft); $fclose(fd); $finish;
    end
endmodule
