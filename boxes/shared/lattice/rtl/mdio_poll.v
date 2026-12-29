// Copyright (c) 2026 Norman Alié and the OpenStagebox contributors
// SD16 port: Rieger Gergő
// Finds the two network chips of a box with the Lattice FPGA over MDIO, then reads them for ever, as the mdio_poll.v of the SD16 does, whose place it takes together with mdio_init.v (KSZ_PHYS).
//
// Why a search. A photo of an SD8 revision B shows two KSZ8081, and the owner of a real one found that the chip of port B answers at address 0 beside its own, which was not named (public issue 6 of
// ATSB). Revision A has two LAN8720A at the addresses 0 and 1; the types on the other boxes, and every address, are not known. The original
// images say little: they never read, and send one frame, a write of 0x2100 to register 0 of address 0 (simulated): 100 Mbit/s, full duplex, no auto-negotiation, and no 32 ones before it. That it is meant
// for both chips, and leaves out the ones, fits a KSZ8081 and is not in the data sheet of a LAN8720A: a hint, no proof. We never write register 0, so the chips run as their straps say.
// The two types differ in three things:
//  - a KSZ8081 answers at address 0 beside its own until bit 9 of its register 0x16 is written (B-CAST_OFF). So both chips speak at once there, and address 0 may be nobody's own;
//  - its own addresses: 0 or 3 in the RNA and RND, 0 to 7 in others of the family. A LAN8720A has 0 or 1;
//  - where it says its speed: register 0x1E, bits 2:0, or register 31, bits 4:2. The codes are the same.
//
// The search: who is at address 0? Two equal chips that answer together still give a readable number. Only a KSZ8081 gets the write: 0x0202, bit 1 being the RMII mode that the RNA and RND have after a reset.
// Then the addresses 0 to 7 in turns: the first that answers is port A, the second port B. As on the S32, where port A is the lower one, and as that owner's words have it for the SD8.
// The write is there once more before the rounds, and after every round while there is a KSZ8081. A chip that wakes between the first write and its turn in the scan is found at its own address and has
// missed the write: it would answer at address 0 beside port A until power-off. Found means awake, so it hears the second one. One that starts again by itself later is quiet within a round, 1.5 ms.
// Not two answers: again from the beginning, TRIES times. Then it goes on with what there is. A port without a chip counts as plugged in, as with SMI_OFF in top.v: the search for the receive phase and
// the network wait for a link, and nobody can read this one. During the search a link is 0. A search takes 0.9 ms.
// One answer alone: the other port counts as plugged in too. Every box has two chips, so both may sit at the same address, which would also fit the one write of the originals. What they say of
// their links then collides, and a cable in A alone could read as none: SoundGrid would leave A for B, and the box would have no network. So the rounds ask one address alone for the identity only,
// which is the same in both, and never make them drive against each other for an answer that nobody uses.
// The price of fewer than two: SoundGrid stays on port A for good, because port_select.v never sees A without a link. A cable in B alone is no network then.
//
// regs[16*(8*port + i) +: 16] = register {0,1,2,3,4,5}[i] of the chip of that port. i = 6: the address where it was found, 16'hFFFF if nowhere; then the others stay 0.
// If only one was found, it has i = 2, 3 and 6 alone. i = 7: its speed register, brought to bits 2:0. All of it is there one round after the search, 1.5 ms.
// Every second read is for the link, register 1 of the two ports in turns, as in the file of the SD16.
module mdio_poll #(
    parameter integer TRIES = 8, parameter QUICK = 0)(               // QUICK: a search at eight times the pace, for the benches of the whole box, which want a link soon
    input clk, input enable, output reg mdc = 0, output reg mdo = 1, output reg mdoe = 0, input mdi,
    output [255:0] regs, output reg [7:0] rounds = 0,
    output reg [1:0] link = 0);                                      // bit 2 of register 1, which stays at 0 after a loss until it is read. Bit 15 is always 0 in both types

    localparam [1:0] WHO = 0, MARK = 1, SCAN = 2, POLL = 3;          // address 0 before the write; the write; addresses 0 to 7; the rounds
    localparam [4:0] NOBODY = 5'h1F;                                 // neither type can have this address

    reg [1:0] state = WHO, found = 0, ksz = 0;                       // found, ksz: bit 0 port A, bit 1 port B
    reg [2:0] at = 0, at_a = 0, at_b = 0;                            // the address asked in the scan, and those of the ports
    reg second = 0, extra = 0, judge = 0, searched = 0;              // register 3 of an identity, after 2; more than two have answered; the scan is over; and so is the search
    reg [3:0] tries = 0;
    reg [15:0] id = 0;                                               // register 2, while 3 is read

    reg [15:0] r [0:15];
    integer q;
    initial for (q = 0; q < 16; q = q + 1) r[q] = 0;
    genvar g;
    generate for (g = 0; g < 16; g = g + 1) begin : flat
        if (g % 8 == 6) assign regs[16*g +: 16] = found[g/8] ? {13'd0, g/8 ? at_b : at_a} : 16'hFFFF;
        else assign regs[16*g +: 16] = r[g];
    end endgenerate

    // The question of the next frame. In the rounds `idx` is {port, register selection}, and `lnk` a read for the link of port `lphy`.
    reg [3:0] idx = 0;
    reg lnk = 0, lphy = 0;
    wire [3:0] sel = lnk ? {lphy, 3'd1} : idx;
    wire port = sel[3];
    wire asked = found[port] && (&found || sel[2:1] == 1);           // one address alone, which may have two chips: registers 2 and 3 only
    wire [4:0] whose = state == SCAN ? {2'd0, at} : state != POLL ? 5'd0 : !asked ? NOBODY : {2'd0, port ? at_b : at_a};
    reg [4:0] which;
    always @* if (state == MARK) which = 5'h16;
              else if (state != POLL) which = {4'b0001, second};
              else case (sel[2:0]) 7: which = ksz[port] ? 5'd30 : 5'd31; default: which = {2'd0, sel[2:0]}; endcase

    // One frame: 32 ones, 14 bits of header, 2 of turnaround, 16 of data. MDC = clk / 64. What happens at 0, 32 and 60 of `div` is decided one cycle ahead (see the file of the SD16).
    wire quick = QUICK && state != POLL;
    reg [5:0] div = 62;
    reg [6:0] bitc = 0;
    reg [31:0] frame = 0;
    reg [15:0] sh = 0;
    reg fall = 0, rise = 0, step = 0, first = 1, body = 0, ours = 1, data = 0, last = 0, over = 0;
    always @(posedge clk) begin
        fall <= quick ? div[2:0] == 7 : div == 63; rise <= quick ? div[2:0] == 3 : div == 31; step <= quick ? div[2:0] == 5 : div == 59;
        first <= bitc == 0; body <= bitc >= 32; data <= bitc >= 48 && bitc < 64; last <= bitc == 64;
        ours <= bitc < (state == MARK ? 64 : 46);
    end
    // All ones by the pull-up: nobody. Both registers, because a weak pull-up is slow: the last bit that we send, 0 for register 2 and 1 for 3, then stands on in the answer of an empty address.
    wire answered = id != 16'h0000 && id != 16'hFFFF && sh != 16'h0000 && sh != 16'hFFFF;
    wire is_ksz = id == 16'h0022 && sh[15:4] == 12'h156;             // the last four bits are the revision of the chip

    always @(posedge clk) begin
        if (!enable) begin
            div <= 62; bitc <= 0; mdc <= 0; mdo <= 1; mdoe <= 0; over <= 0;
            state <= WHO; second <= 0; found <= 0; ksz <= 0; judge <= 0; tries <= 0; searched <= 0;
            idx <= 0; lnk <= 0; lphy <= 0; link <= 0; rounds <= 0;
            for (q = 0; q < 16; q = q + 1) r[q] <= 0;
        end else begin
            div <= div + 1'b1;
            if (first) frame <= {2'b01, state == MARK ? 2'b01 : 2'b10, whose, which, 2'b10, 16'h0202};
            if (fall) begin                      // falling edge: the output changes
                mdc <= 0; mdoe <= ours; mdo <= !body || !ours || frame[31];
                if (body) frame <= {frame[30:0], 1'b1};
            end
            if (rise) begin                      // rising edge: the chip set this bit after the previous edge
                mdc <= 1;
                if (data) sh <= {sh[14:0], mdi};
            end
            if (step) bitc <= bitc == 71 ? 7'd0 : bitc + 1'b1;
            over <= step && last;                // all bits are in
            if (over) case (state)
                WHO: begin
                    id <= sh; second <= ~second;
                    if (second) begin state <= is_ksz ? MARK : SCAN; at <= 0; found <= 0; ksz <= 0; extra <= 0; end
                end
                MARK: state <= searched ? POLL : SCAN;
                SCAN: begin
                    id <= sh; second <= ~second;
                    if (second) begin
                        at <= at + 1'b1; judge <= at == 7;
                        if (answered) begin
                            if (!found[0]) begin found[0] <= 1; at_a <= at; ksz[0] <= is_ksz; end
                            else if (!found[1]) begin found[1] <= 1; at_b <= at; ksz[1] <= is_ksz; end
                            else extra <= 1;
                        end
                    end
                end
                POLL: begin
                    if (asked) begin
                        r[sel] <= sel[2:0] == 7 && !ksz[port] ? sh >> 2 : sh;
                        if (sel[2:0] == 1) link[port] <= sh[2] & ~sh[15];
                    end
                    lnk <= ~lnk;
                    if (lnk) lphy <= ~lphy;
                    else begin
                        idx <= idx + (idx[2:0] == 5 ? 2'd2 : 2'd1);  // nothing to read for i = 6
                        if (idx == 15) begin rounds <= rounds + 1'b1; if (|ksz) state <= MARK; end
                    end
                end
            endcase
            if (judge) begin
                judge <= 0;
                if ((&found && !extra) || tries == TRIES - 1) begin state <= |ksz ? MARK : POLL; searched <= 1; link <= {2{~&found}}; end
                else begin state <= WHO; tries <= tries + 1'b1; end
            end
        end
    end
endmodule
