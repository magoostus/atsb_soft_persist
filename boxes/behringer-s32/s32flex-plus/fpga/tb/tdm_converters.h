// Copyright (c) 2026 xiaoyu and the S32Flex+ contributors
// The converters with 8 channels on a line, for a test bench that has the wires ad_*, da_* and the register ad_data. In: adc_val. Out: dac_cap.
 // TDM8 ADC behavioral model (CS5368: updates on falling AD_BCLK, 20 ns propagation delay)
 // Note: AD_REVERSED means hardware slot s carries logical channel (line*8 + (7 - s)).
 reg [23:0] adc_val[0:31];
 reg [7:0]  tdm_bit = 0;
 reg        prev_fs = 0;
 reg [23:0] dac_cap[0:15];
 reg [23:0] dac_sr0 = 0, dac_sr1 = 0;
 reg [7:0]  dac_bit = 0;
 reg        prev_dfs = 0;

 always @(posedge ad_bclk) begin
  if (ad_fsync && !prev_fs) tdm_bit <= 0;
  else tdm_bit <= tdm_bit + 8'd1;
  prev_fs <= ad_fsync;
 end
 always @(negedge ad_bclk) begin
  // 18 ns CS5368 t_d + board delay; verifies rising-edge capture at phase[1:0] == 2.
  #18;
  if (tdm_bit[4:0] < 5'd24) begin
   ad_data[0] <= adc_val[0  + (7 - tdm_bit[7:5])][23 - tdm_bit[4:0]];
   ad_data[1] <= adc_val[8  + (7 - tdm_bit[7:5])][23 - tdm_bit[4:0]];
   ad_data[2] <= adc_val[16 + (7 - tdm_bit[7:5])][23 - tdm_bit[4:0]];
   ad_data[3] <= adc_val[24 + (7 - tdm_bit[7:5])][23 - tdm_bit[4:0]];
  end else begin
   ad_data <= 4'b0;
  end
 end

 always @(posedge da_bclk) begin
  if (da_fsync && !prev_dfs) begin
   dac_bit <= 0;
  end else begin
   dac_sr0 <= {dac_sr0[22:0], da_data0};
   dac_sr1 <= {dac_sr1[22:0], da_data1};
   if (dac_bit[4:0] == 5'd23) begin
    dac_cap[dac_bit[7:5]]     <= {dac_sr0[22:0], da_data0};
    dac_cap[8 + dac_bit[7:5]] <= {dac_sr1[22:0], da_data1};
   end
   dac_bit <= dac_bit + 8'd1;
  end
  prev_dfs <= da_fsync;
 end
