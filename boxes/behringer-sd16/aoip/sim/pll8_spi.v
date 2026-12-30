// Copyright (c) 2026 Rieger Gergő and the ATSB contributors
// DL32 PLL8 extensions by the ATSB soft persistence fork.
// Copyright (c) 2026 ATSB contributors
// Independent pin-side check. Accept exactly the S32Flex+ twelve 24-bit
// writes. No oscillator until programming completes, even if REF toggles.
    integer pll8_n = 0, pll8_bits = 0;
    reg [23:0] pll8_shift = 0;
    reg pll8_configured = 0;
    realtime pll8_edge = 0;
    function [23:0] pll8_expect;
        input integer n;
        begin
            case (n)
                0: pll8_expect=24'h9e0307; 1: pll8_expect=24'h9e0509;
                2: pll8_expect=24'h9e1718; 3: pll8_expect=24'h9e1608;
                4: pll8_expect=24'h9e1e00; 5: pll8_expect=24'h9e0401;
                6: pll8_expect=24'h9e0600; 7: pll8_expect=24'h9e0780;
                8: pll8_expect=24'h9e0800; 9: pll8_expect=24'h9e0900;
                10: pll8_expect=24'h9e0200; 11: pll8_expect=24'h9e0501;
                default: pll8_expect=0;
            endcase
        end
    endfunction
    always @(negedge pll_cs_n) begin
        if (pll8_configured || pll_sck !== 0) begin $display("extra PLL selection or high clock"); $stop; end
        pll8_bits=0;
    end
    always @(posedge pll_sck) begin
        if (pll_cs_n !== 0 || (pll8_bits > 0 && $realtime-pll8_edge != 1280.0)) begin $display("bad SPI timing"); $stop; end
        pll8_edge=$realtime;
        pll8_bits=pll8_bits+1;
        pll8_shift={pll8_shift[22:0],pll_din};
    end
    always @(posedge pll_cs_n) if ($time>0) begin
        if (pll8_bits != 24 || pll8_shift !== pll8_expect(pll8_n)) begin $display("bad PLL write %0d: %h (%0d bits)",pll8_n,pll8_shift,pll8_bits); $stop; end
        pll8_n=pll8_n+1;
        if (pll8_n==12) pll8_configured=1;
    end
