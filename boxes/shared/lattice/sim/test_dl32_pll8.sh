#!/bin/sh
# Copyright (c) 2026 ATSB contributors. Run from boxes/shared/lattice.
set -eu
mkdir -p build/test
iverilog -g2005 -I../../behringer-sd16/aoip/sim -s dl32_pll8_tb -o build/test/pll8 \
    sim/dl32_pll8_tb.v rtl/dl32_pll8.v ../../behringer-s32/s32flex-plus/aoip/rtl/s32_clock.v
vvp -N build/test/pll8
iverilog -g2005 -s tb -o build/test/exact sim/dl32_exact_tb.v rtl/dl32_pll8.v sim/dl32_chip_model.v ../../behringer-s32/s32flex-plus/aoip/rtl/s32_clock.v ../../behringer-sd16/aoip/base/sd16/rtl/audio/sample_clock.v
vvp -N build/test/exact | tee build/test/exact.log
grep -q '^OK clock chip' build/test/exact.log
