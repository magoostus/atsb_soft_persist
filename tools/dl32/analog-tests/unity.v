// Exercise the input level write limit and the existing safety ramp.
`timescale 1ns/1ps
module unity_tb;
 reg c=0, we=0, v=0;
 reg [5:0] ch=0;
 reg [15:0] g=8192;
 reg [23:0] x=0;
 wire [23:0] q,m;
 wire [5:0] qc;
 wire valid;
 level #(.CW(6)) dut (.c16(c),.we(we),.wa(ch),.wg(g),.trims(1'b1),.v(v),.ch(ch),.x(x),.live(1'b1),.hole(1'b0),.qv(valid),.qch(qc),.q(q),.qm(m));
 always #5 c=~c;
 task setlevel(input [15:0] level_in); begin
   @(negedge c); we=1; g=level_in; @(negedge c); we=0;
 end endtask
 task sample(input [23:0] value,input [23:0] expect_q,input check); begin
   @(negedge c); x=value; v=1; @(negedge c); v=0;
   repeat (2) @(negedge c);
   if (!valid || qc!==ch || (check && (q!==expect_q || m!==value && !ch[5] && m!==expect_q))) $fatal(1,"level ch=%d in=%x out=%x wanted=%x",ch,x,q,expect_q);
   if (check && m!==(ch[5]?value:expect_q)) $fatal(1,"meter");
 end endtask
 integer j;
 reg [23:0] r;
 initial begin
  for(ch=0;ch<32;ch=ch+1) begin
   setlevel(46067); sample(24'h800000,24'h800000,1); sample(24'h7fffff,24'h7fffff,1);
   setlevel(7734); sample(24'hffffff,24'hffffff,1); sample(0,0,1);
   for(j=0;j<1024;j=j+1)begin setlevel(($random & 16'hffff)|1);r=$random;sample(r,r,1);end
   setlevel(0); repeat(512) sample(1000000,0,0); sample(1000000,0,1);
   setlevel(8192); repeat(512) sample(1000000,0,0); sample(1000000,1000000,1);
  end
  for (ch=32;ch<48;ch=ch+1) begin
   setlevel(4096); repeat(129) sample(1000000,1000000,1);
   sample(24'h800000,24'h800000,1);sample(24'h7fffff,24'h7fffff,1);
   for(j=0;j<1024;j=j+1)begin setlevel(($random & 16'hffff)|1);r=$random;sample(r,r,1);end
   setlevel(0); repeat(128) sample(1000000,0,0); sample(1000000,0,1);
   setlevel(8192); repeat(128) sample(1000000,0,0); sample(1000000,1000000,1);
  end
  $display("OK 32 inputs and 16 outputs, 32896 + 18480 bit-exact comparisons, safety mute and recovery");
  $finish;
 end
endmodule
