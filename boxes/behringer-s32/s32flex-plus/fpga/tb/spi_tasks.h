// Copyright (c) 2026 xiaoyu and the S32Flex+ contributors
// The processor of the box at its bus, for a test bench that has spi_ncs, spi_clk, spi_mosi and spi_miso.
 // Realistic 4.5 MHz SPI Mode 0 master (~111 ns half-period)
 task automatic spi_byte(input [7:0] tx_b, output [7:0] rx_b);
  integer k;
  begin
   rx_b = 0;
   for (k = 7; k >= 0; k = k - 1) begin
    spi_mosi = tx_b[k];
    #111;
    spi_clk = 1'b1;
    rx_b[k] = spi_miso;
    #111;
    spi_clk = 1'b0;
   end
  end
 endtask

 task automatic spi_w32(input [14:0] a, input [31:0] v);
  reg [7:0] d;
  begin
   spi_ncs = 1'b0; #150;
   spi_byte({1'b1, a[14:8]}, d);
   spi_byte(a[7:0], d);
   spi_byte(8'h00, d);
   spi_byte(v[31:24], d); spi_byte(v[23:16], d); spi_byte(v[15:8], d); spi_byte(v[7:0], d);
   #150; spi_ncs = 1'b1; #250;
  end
 endtask

 task automatic spi_r32(input [14:0] a, output [31:0] v);
  reg [7:0] d, b3, b2, b1, b0;
  begin
   spi_ncs = 1'b0; #150;
   spi_byte({1'b0, a[14:8]}, d);
   spi_byte(a[7:0], d);
   spi_byte(8'h00, d);
   spi_byte(8'h00, b3); spi_byte(8'h00, b2); spi_byte(8'h00, b1); spi_byte(8'h00, b0);
   v = {b3, b2, b1, b0};
   #150; spi_ncs = 1'b1; #250;
  end
 endtask

 task automatic spi_r64_tick(output [63:0] t);
  reg [7:0] d, b3, b2, b1, b0;
  reg [31:0] lo, hi;
  begin
   // Burst read 2 words starting at REG_TICK_LO (0x0005, 0x0006) in ONE CS!
   spi_ncs = 1'b0; #150;
   spi_byte({1'b0, REG_TICK_LO[14:8]}, d);
   spi_byte(REG_TICK_LO[7:0], d);
   spi_byte(8'h00, d);
   spi_byte(8'h00, b3); spi_byte(8'h00, b2); spi_byte(8'h00, b1); spi_byte(8'h00, b0);
   lo = {b3, b2, b1, b0};
   spi_byte(8'h00, b3); spi_byte(8'h00, b2); spi_byte(8'h00, b1); spi_byte(8'h00, b0);
   hi = {b3, b2, b1, b0};
   #150; spi_ncs = 1'b1; #250;
   t = {hi, lo};
  end
 endtask
