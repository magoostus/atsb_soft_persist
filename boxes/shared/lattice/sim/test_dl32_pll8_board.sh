#!/bin/sh
# Copyright (c) 2026 ATSB contributors. Run in boxes/shared/lattice after make image.
set -eu
B=build/dl32-b-aoip
D=build/test/pll8-board
mkdir -p "$D"
cp "$B"/fw*.hex "$D"/
defs=$(make -s say-DEFINES BOX=dl32 KIND=aoip)
rtl=$(make -s say-RTL BOX=dl32 KIND=aoip)
iverilog -g2005 -DSIM $defs -I../../behringer-sd16/aoip/sim -I../../behringer-sd16/aoip/rtl/eth -I../xilinx/sim \
    -s dl32_pll8_board -o "$D/tb" sim/dl32_pll8_board.v sim/ecp5_model.v $rtl
cd "$D"
vvp -N tb > board.log || { cat board.log; exit 1; }
cat board.log
grep -q '^OK DL32 B PLL8' board.log
