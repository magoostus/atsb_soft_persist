# Copyright (c) 2026 Rieger Gergő and the OpenStagebox contributors
# First image for a box that nobody has tried: network and one page, no audio. `make help` lists the commands. Nothing here writes to a box.
#   BOX=sd8-b|sd16-b|dl8-b   the boxes with the Lattice FPGA. Their image: make -C ../lattice image BOX=sd8|sd16|dl8 KIND=first-test
#   BOX=s32-a|dl32-a         the old S32 and DL32 with the Xilinx FPGA. Their image: make ise, then a computer with ISE
# fw/box.h says what the image calls itself; all else is the same for the boxes of a chip.
BOX ?= sd8-b
BOXES := sd8-b sd16-b dl8-b s32-a dl32-a
ifeq ($(filter $(BOX),$(BOXES)),)
$(error BOX is one of: $(BOXES))
endif
B ?= build/$(BOX)
AOIP := ../../behringer-sd16/aoip
SD16 := $(AOIP)/base/sd16
OLD := $(filter %-a,$(BOX))
# Sources and definitions of the gateware as the image has them. Lattice: from its Makefile, less the parts that only a synthesis knows, and the board around it. Xilinx: `top` alone.
ifeq ($(OLD),)
OF_IMAGE = $(shell MAKEFLAGS= $(MAKE) -s -C ../lattice BOX=$(BOX:%-b=%) KIND=first-test say-$(1))
RTL = $(filter-out %/xilinx_parts.v,$(call OF_IMAGE,RTL)) $(abspath ../lattice/sim/ecp5_model.v)
DEFINES = $(foreach d,$(call OF_IMAGE,DEFINES),"$(d)") '-DBOARD_LINES="$(call OF_IMAGE,BOARD)_lines.v"' -Iboards -Isim
else
include without_audio.mk.txt
DEFINES := $(shell python3 ise_folder.py --defines)
RTL = $(foreach n,$(filter-out $(NO_AUDIO_WITHOUT),$(shell sed -n 's/.*"\(.*\)"/\1/p' $(AOIP)/ise/top.prj)),$(firstword $(shell find $(AOIP)/rtl $(SD16)/rtl -name $(n))))
endif
# Waits shortened for the simulation, which makes 1 ms in some seconds.
SIM_FWDEFS := -DNET_SECOND_MS=2

all: test

## make fw       the program
fw:
	$(MAKE) -s -C fw BOX=$(BOX) B=../$(B)/fw

## make test     the whole image at its pins, with a network and the original controller around it, in the four scenes of sim/test_first.py: make -j4 test
##               SIMULATOR=verilator: some 15 times faster. It knows no X, so it does not replace the other one
SCENES := start hostile restart alone
SIMULATOR ?= iverilog
COMPILE = $(if $(filter verilator,$(SIMULATOR)),verilator --binary --timing --default-language 1364-2005 -j 2 -O3 --no-assert -Wno-fatal -Wno-lint -Wno-style -Wno-TIMESCALEMOD -Wno-MULTIDRIVEN \
	  --top-module tb_first --Mdir $(abspath $(B)/sim/verilated) -o $(abspath $(B)/sim/tb.vvp),iverilog -g2005 -s tb_first -o $(B)/sim/tb.vvp)
test: $(if $(OLD),test-stage,test-boards) $(SCENES:%=test-%)
bench:
	$(MAKE) -s -C fw BOX=$(BOX) B=../$(B)/sim FWDEFS="$(SIM_FWDEFS)"
	$(COMPILE) -DSIM $(DEFINES) -I$(AOIP)/rtl/eth sim/tb_first.v $(AOIP)/sim/rmii.v ../bench/phy_model.v $(RTL)
$(SCENES:%=test-%): test-%: bench
	@rm -rf $(B)/sim/$* && mkdir -p $(B)/sim/$* && cp $(B)/sim/*.hex $(B)/sim/tb.vvp $(B)/sim/$*
	python3 -B sim/test_first.py $(B)/sim/$* $(BOX) $*

## make test-boards  the levels and balls of the Lattice boards, against the files of the full images and what was read from the originals
test-boards:
	python3 -B boards/test_boards.py

## make ise      the folder for ISE 14.7, $(B)/ise: then bash $(B)/ise/build.sh <that folder> on a computer that has it
ise: fw
	python3 ise_folder.py $(B)/fw $(B)/ise
## make test-stage   every ball of that folder against the list in ise_folder.py
test-stage: ise
	python3 sim/test_folder.py $(B)/ise

## make size IMAGE=top.bit    Xilinx: whether it can be written the way the official image is: no more pages, in their order, with the true length
size:
	python3 ise_folder.py --size $(IMAGE)

help:
	@sed -n 's/^## //p' $(MAKEFILE_LIST)
clean:
	rm -rf $(B)
.PHONY: all fw test bench $(SCENES:%=test-%) test-boards ise test-stage size help clean
