# Copyright (c) 2026 Rieger Gergő and the OpenStagebox contributors
# The whole lineup from one place: an image of any box, and the tests of the programs for every box. docs/lineup.md. The work is done by the Makefiles of the parts; nothing here writes to a box.
ROOT := ../../..
AOIP := ../../behringer-sd16/aoip
SOUNDGRID := ../../behringer-sd16/soundgrid
S32 := ../../behringer-s32/s32flex-plus/aoip
KIND ?= aoip
REVISION ?= b
# The boxes that have a board here, with either FPGA. A port joins by adding it.
LATTICE := $(filter $(basename $(wildcard *.h)),$(patsubst ../lattice/boards/%.mk.txt,%,$(wildcard ../lattice/boards/*.mk.txt)))
XILINX := sd16 sd8 $(patsubst ../xilinx/boards/%.mk.txt,%,$(wildcard ../xilinx/boards/*.mk.txt))
LINEUP_TESTED := $(sort $(LATTICE) $(XILINX))

## make image BOX=sd8 REVISION=b KIND=aoip     the image of one box. REVISION a: Xilinx, on the ISE computer (toolchains/xilinx-ise); b: Lattice, here. KIND: aoip or soundgrid. The new S32: AoIP here
image:
ifeq ($(BOX)-$(REVISION),s32-a)
	$(MAKE) image BOX=s32a REVISION=a KIND=$(KIND)
else ifeq ($(BOX),s32)
	$(if $(filter b-aoip,$(REVISION)-$(KIND)),$(MAKE) -C $(S32) synth fw,$(error the S32: REVISION=b KIND=aoip here, the SoundGrid program has its own folder))
else ifeq ($(REVISION),b)
	$(MAKE) -C ../lattice image BOX=$(BOX) KIND=$(KIND)
else ifeq ($(REVISION),a)
	$(if $(filter $(BOX),$(XILINX)),,$(error no board of $(BOX) with the Xilinx FPGA yet, only of $(XILINX)))
	cd $(ROOT) && BOX=$(shell python3 -B lineup.py $(BOX) FOLDER) FIRMWARE=$(KIND) sh toolchains/xilinx-ise/build_remote.sh
else
	$(error REVISION is a or b)
endif

## make images             every image with the Lattice FPGA, both kinds, each checked
images:
	@set -e; for b in $(LATTICE); do for k in $$($(MAKE) -s -C ../lattice kinds BOX=$$b); do $(MAKE) -C ../lattice image BOX=$$b KIND=$$k; done; done

## make test               the programs, tested for every box that has a board, and for the S32; the parts of the Lattice gateware; the descriptions. Half an hour or more
test: test-lineup $(addprefix test-aoip-,$(LINEUP_TESTED)) test-s32 test-soundgrid
	$(MAKE) -C ../lattice test
test-lineup:
	python3 -B test_lineup.py
## make test-aoip-sd8      the AoIP program for one box
test-aoip-%:
	$(MAKE) -C $(AOIP) test-program BOX=$* B=build/lineup/$*
test-s32:
	$(MAKE) -C $(S32) test-fw
# Its tests on the computer have the numbers of the SD16 and the SD8 in them.
test-soundgrid:
	$(MAKE) -C $(SOUNDGRID) test-program

help:
	@sed -n 's/^## //p' Makefile

.DEFAULT_GOAL := help
.PHONY: image images test test-lineup test-s32 test-soundgrid help
