// Copyright (c) 2026 Rieger Gergő and the OpenStagebox contributors
// What every <board>_lines.v says when a line of its board is wrong: the run ends at once and the command that started it fails, so no check can pass on files of an earlier run.
    task board_wrong(input [8*70-1:0] what);
        begin
            $display("BOARD at %0d ns: %0s", $time, what);
`ifdef VERILATOR
            $stop;                       // ends the program with an error
`else
            $finish_and_return(1);       // Icarus alone knows it; its $finish says that all is well
`endif
        end
    endtask
