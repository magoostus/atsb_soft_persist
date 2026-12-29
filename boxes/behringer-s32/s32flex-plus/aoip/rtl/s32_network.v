// Copyright (c) 2026 Norman Alié, Rieger Gergő and the OpenStagebox contributors
// Copyright (c) 2026 S32 AoIP port contributors
// Both Ethernet ports: RMII pads, a receiver for each (rx_front.v), the queues of the processor (rx_queues.v), its transmitter (eth_txq.v), and the lines out, which it shares with the
// audio. From rtl/top.v of the SD16, which has the reasons. Bit 0, or the lower part of each vector, is port A, the other port B.
//
// PORT_B = 0: the transmitter of port B stays low and nothing of its receiver gets in.
//
// `chain`, with PORT_B = 1: both sockets carry one network, with a switch between them and the unit (s32_switch.v), which stands in for the pads of port A. Port B is then silent for the unit, and what
// it sends there is for the socket that is closed. The program changes it only while the PHYs are in reset.
module s32_network #(parameter RXPHASE = 1, parameter PORT_B = 0, parameter SWITCH_HOLD = 200000000)(
    input clk100, input tgl,             // tgl: every other cycle, with the RMII clock
    input clk16,
    // pads
    input a_dv, input [1:0] a_rxd, output a_txen, output [1:0] a_txd,
    input b_dv, input [1:0] b_rxd, output b_txen, output [1:0] b_txd,
    // settings and state, 16 MHz (s32_regs.v)
    input [3:0] rxphase, input [47:0] mac, input mdns_b, input link_b, input [31:0] st, input [8:0] cyc,
    input chain, input [1:0] sockets, input join_t, input alive, input clear, output [3:0] sw_state, output [1:0] sw_heard, output [15:0] sw_lost,     // s32_switch.v; `sw_state`: storm, ring, shut, joined
    input rx_port,                       // the port that the four groups below speak of
    output [1:0] rx_waits, output [10:0] rx_len, output [31:0] rx_ts, output [8:0] rx_tc, input [8:0] rx_addr, output [31:0] rx_data, input rx_pop,
    output [31:0] counters, output [31:0] rx_check, output reg [7:0] rx_twins = 0,       // of 100 MHz: s32_regs.v takes them when they stand still
    input tx_we, input [8:0] tx_addr, input [31:0] tx_data, input tx_send, input [10:0] tx_len, input tx_port, output tx_busy, output tx_on,
    // the audio, 100 MHz
    output [1:0] f_start, output [1:0] f_stb, output [23:0] f_at, output [15:0] f_b, output [1:0] f_end, output [1:0] f_ok, output [23:0] f_len,
    output [1:0] us, output [1:0] group, output [1:0] udp, output [31:0] uport,
    input aud_hold, output q_idle, input [1:0] aud_txen, input [3:0] aud_txd);

    // ---------------------------------------------------------------- reception
    wire [47:0] mac_b = mac ^ 48'h030000;                // byte 2 changed: MAC_B_XOR in fw/hal.h, OTHER_XOR in rx_filter.v
    reg [1:0] mdns_s = 0;
    always @(posedge clk100) mdns_s <= {mdns_s[0], mdns_b};
    reg [1:0] chain_s = 0;
    always @(posedge clk100) chain_s <= {chain_s[0], chain && PORT_B != 0};
    wire one = chain_s[1];
    wire [5:0] pads = {b_dv, b_rxd, a_dv, a_rxd};
    wire [1:0] pen; wire [5:0] ps;       // from the pads
    wire sw_dv; wire [1:0] sw_d; wire [63:0] sw_check;           // from the switch to us
    wire [1:0] sfd, want, low, for_clock, twin;
    wire [31:0] n_crc, n_good, n_bad, n_lost; wire [15:0] n_start;
    genvar p;
    generate for (p = 0; p < 2; p = p + 1) begin : port
        wire en; wire [2:0] s;           // {dv, d}
        rmii_in #(.PHASE(RXPHASE)) in (.clk(clk100), .tgl(tgl), .pad(pads[3*p +: 3]), .phase(rxphase[2*p +: 2]), .en(pen[p]), .s(ps[3*p +: 3]));
        assign en = one ? tgl : pen[p];
        assign s = !one ? ps[3*p +: 3] : p == 0 ? {sw_dv, sw_d} : 3'd0;
        rx_front #(.SECOND(p)) front (.clk(clk100), .en(en), .dv(s[2] && (p == 0 || PORT_B != 0)), .d(s[1:0]), .mac(p ? mac_b : mac), .mdns_on(p == 0 || mdns_s[1]),
            .sfd(sfd[p]), .start(f_start[p]), .stb(f_stb[p]), .at(f_at[12*p +: 12]), .b(f_b[8*p +: 8]), .f_end(f_end[p]), .f_ok(f_ok[p]), .f_len(f_len[12*p +: 12]),
            .want(want[p]), .low(low[p]), .clock(for_clock[p]), .us(us[p]), .group(group[p]), .udp(udp[p]), .port(uport[16*p +: 16]),
            .twin(twin[p]), .n_crc(n_crc[16*p +: 16]), .n_start(n_start[8*p +: 8]));
    end endgenerate
    rx_queues queues (.clk(clk100), .sfd(sfd), .start(f_start), .stb(f_stb), .at(f_at), .b(f_b), .f_end(f_end), .f_ok(f_ok), .f_len(f_len),
        .want(want), .low(low), .clock(for_clock), .n_good(n_good), .n_bad(n_bad), .n_lost(n_lost),
        .cclk(clk16), .st(st), .cyc(cyc), .link_b(link_b), .port(rx_port), .avail(rx_waits), .len(rx_len), .ts(rx_ts), .tc(rx_tc),
        .raddr(rx_addr), .rdata(rx_data), .pop(rx_pop));
    always @(posedge clk100) rx_twins <= rx_twins + twin[0] + twin[1];           // our own frames, come in at the other port
    assign counters = rx_port ? {n_lost[31:16], n_good[31:16]} : {n_lost[15:0], n_good[15:0]};
    assign rx_check = one ? (rx_port ? sw_check[63:32] : sw_check[31:0]) : rx_port ? {n_start[15:8], n_bad[23:16], n_crc[31:16]} : {n_start[7:0], n_bad[7:0], n_crc[15:0]};

    // ---------------------------------------------------------------- transmission
    // Two senders for the same wires, and no arbiter: the audio holds the queue of the processor, waits until its frame is out, then sends to both ports at once. A frame of the processor
    // takes one port and is a pause on the other.
    wire q_txen; wire [1:0] q_txd;
    eth_txq txq (.cclk(clk16), .we(tx_we), .waddr(tx_addr), .wdata(tx_data), .send(tx_send), .len(tx_len), .busy(tx_busy),
        .clk(clk100), .en(tgl), .hold(aud_hold), .idle(q_idle), .txen(q_txen), .txd(q_txd));
    assign tx_on = q_txen;
    reg [1:0] txen = 0; reg [3:0] txd = 0;
    always @(posedge clk100) if (tgl) begin
        txen <= {(q_txen & tx_port) | aud_txen[1], (q_txen & ~tx_port) | aud_txen[0]} & {PORT_B != 0, 1'b1};
        txd <= {(q_txd & {2{tx_port}}) | aud_txd[3:2], (q_txd & {2{~tx_port}}) | aud_txd[1:0]} & {{2{PORT_B != 0}}, 2'b11};
    end
    generate if (PORT_B != 0) begin : both
        wire [2:0] o; wire [5:0] od; wire joined, shut, ring, storm;
        s32_switch #(.HOLD(SWITCH_HOLD)) switch (.clk(clk100), .tgl(tgl), .on(one), .mac({mac[7:0], mac[15:8], mac[23:16], mac[31:24], mac[39:32], mac[47:40]}),
            .link(sockets), .join_t(join_t), .alive(alive), .clear(clear),
            .en({tgl, pen}), .dv({|txen, ps[5], ps[2]}), .d({txen[1] ? txd[3:2] : txd[1:0], ps[4:3], ps[1:0]}), .direct(txen[1]),
            .txen(o), .txd(od), .joined(joined), .shut(shut), .ring(ring), .storm(storm), .heard(sw_heard), .check(sw_check), .n_lost(sw_lost));
        reg [5:0] line = 0;              // one step later, from a register: the PHYs take it with their clock
        always @(posedge clk100) if (tgl) line <= one ? {o[1:0], od[3:0]} : {txen, txd};
        assign {sw_dv, sw_d} = {o[2], od[5:4]};
        assign {b_txen, a_txen, b_txd, a_txd} = line;
        assign sw_state = {storm, ring, shut, joined};
    end else begin : alone
        assign {sw_dv, sw_d, sw_check, sw_state, sw_heard, sw_lost} = 0;
        assign {b_txen, a_txen} = txen;
        assign {b_txd, a_txd} = txd;
    end endgenerate
endmodule
