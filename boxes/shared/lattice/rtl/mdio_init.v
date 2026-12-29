// Copyright (c) 2026 Rieger Gergő and the OpenStagebox contributors
// The reset of the network chips and the quiet time behind it, for top.v with KSZ_PHYS. A KSZ8081 wants 100 us after its reset before anybody asks it (data sheet DS00002199A, table 7-5).
// The search for the chips, with the only write that there is, needs their answers and so is in mdio_poll.v beside this file. The S32 has a file of its own, s32_mdio_init.v, which writes at once.
// Nobody drives MDIO here. MDC runs from the first moment, as on the boxes with a Xilinx FPGA: to a chip that is ones without a frame, and to who looks at the pads the line that has to move.
module mdio_init #(parameter integer WAIT_CYCLES = 2000000)(         // 20 ms at 100 MHz
    input clk, input run, output reg done = 0, output reg mdc = 0, output mdo, output mdoe);
    assign mdo = 1'b1, mdoe = 1'b0;
    reg [20:0] t = 0;
    reg [5:0] div = 0;
    always @(posedge clk) begin
        div <= div + 1'b1; mdc <= div[5];
        if (!run) begin t <= 0; done <= 0; end
        else if (t != WAIT_CYCLES - 1) t <= t + 1'b1;
        else if (div == 0) done <= 1;                                // mdio_poll.v takes over while MDC is low
    end
endmodule
