// Copyright (c) 2026 Rieger Gergő and the OpenStagebox contributors
// The network input for the ECP5 against the one of the SD16: in each phase both must give the same dibits, and the new one at most 20 ns later.
`timescale 1ns/100ps
module tb;
    reg clk = 0, tgl = 0; always #5 clk = ~clk; always @(posedge clk) tgl <= ~tgl;
    reg [3:0] pad = 0; reg [1:0] phase = 0;
    // A new value every 2.5 ns, so that only the right instant gives the right value.
    always #2.5 pad <= $random;
    wire ea, eb; wire [2:0] sa, sb;
    rmii_in_old a (.clk(clk), .tgl(tgl), .pad(pad), .phase(phase), .en(ea), .s(sa), .raw());
    rmii_in b (.clk(clk), .tgl(tgl), .pad(pad), .phase(phase), .en(eb), .s(sb), .raw());
    reg [2:0] q [0:4095]; integer w = 0, r = 0, bad = 0, late = 0, p; time t [0:4095];
    reg on = 0;
    always @(negedge clk) if (on) begin  // both stand still here
        if (ea) begin q[w] = sa; t[w] = $time; w = w + 1; end
        if (eb && r < w) begin if (sb !== q[r]) bad = bad + 1; if ($time - t[r] > late) late = $time - t[r]; r = r + 1; end
    end
    initial begin
        for (p = 0; p < 4; p = p + 1) begin
            on = 0; phase = p; #205; @(posedge clk); while (!ea) @(posedge clk); w = 0; r = 0; bad = 0; late = 0; on = 1; #20000; on = 0;
            $display("phase %0d: %0d dibits, %0d wrong, at most %0d ns later", p, r, bad, late);
            if (bad || r < 900 || late > 21) begin $display("FAILED"); $finish; end
        end
        $display("OK network input of the ECP5"); $finish;
    end
endmodule
