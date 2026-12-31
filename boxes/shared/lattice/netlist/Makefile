# Copyright (c) 2026 Rieger Gergő and the OpenStagebox contributors
# Does the finished circuit of an image for the Lattice boxes do what its sources do? README.md says what is compared, what not, and what has to be installed.
# Nothing here writes to a box, and nothing into BUILD or SOURCE. The programs for the second run are built from SOURCE, into WORK.
SHELL := /bin/bash
B ?= build
PYTHON ?= python3
# The programs of SOURCE are made with scripts of its own, which would leave their __pycache__ there.
export PYTHONDONTWRITEBYTECODE = 1
IVERILOG := iverilog -g2005
ADDA := ../../../behringer-sd16/soundgrid/rtl/audio/adda.v
PARTS := ../rtl/xilinx_parts.v
# How many processes of the C++ compiler at once.
JOBS ?= 2

## make test             without a finished build: the models of the cells, the converter link with the parts of the ECP5, and whether the comparison finds faults, on a small board
test: test-cells test-converter_link test-side_by_side

test-cells:
	@mkdir -p $(B)
	$(IVERILOG) -s tb -o $(B)/cells cells_tb.v cells.v
	vvp -n $(B)/cells > $(B)/cells.txt; grep -v finish $(B)/cells.txt; grep -q '^OK' $(B)/cells.txt

# The second and third run have one edge of the inputs, or both of the outputs, on the wrong side, and must fail at both speeds.
test-converter_link:
	@mkdir -p $(B)
	$(IVERILOG) -E -DSIM -o $(B)/adda_pads.v $(ADDA)
	sed 's/^module adda(/module adda_sim(/' $(B)/adda_pads.v > $(B)/adda_sim.v
	sed 's/always @(negedge C0) Q1 <= D;/always @(posedge C0) Q1 <= D;/' $(PARTS) > $(B)/parts_in.v
	sed 's/always @(posedge C0) a <= /always @(OTHER C0) a <= /; s/always @(negedge C0) b <= /always @(posedge C0) b <= /; s/OTHER/negedge/' $(PARTS) > $(B)/parts_out.v
	@for v in in out; do if cmp -s $(PARTS) $(B)/parts_$$v.v; then echo "FAILED: IDDR2 or ODDR2 of $(PARTS) has other lines now, no edge was swapped"; exit 1; fi; done
	@set -e; for v in $(PARTS) $(B)/parts_in.v $(B)/parts_out.v; do echo "$$v"; \
	  $(IVERILOG) -s tb -o $(B)/link converter_link_tb.v $(B)/adda_sim.v $(ADDA) $$v cells.v; vvp -n $(B)/link > $(B)/link.txt; grep -v finish $(B)/link.txt; \
	  if [ $$v = $(PARTS) ]; then grep -q '^OK' $(B)/link.txt; else grep -q '^FAILED' $(B)/link.txt; if grep -q ' 0 of ' $(B)/link.txt; then exit 1; fi; fi; done
	@echo "OK converter link, and each swapped edge is found at both speeds"

test-side_by_side:
	$(PYTHON) test_side_by_side.py $(B)/method

## make compare BUILD=<folder of a build> SOURCE=<repository at its commit>   one finished image against its sources, twice: with its own program until a ping is answered, and
##                       with a test program of its firmware and audio both ways. The results and all that is made go to WORK, some 300 MB
## make compare-start BUILD=... SOURCE=...   the first run alone. It is all there is for an image of the first test, which has no audio
WORK ?= $(B)/$(notdir $(patsubst %/,%,$(BUILD)))
NAME := $(notdir $(patsubst %/,%,$(BUILD)))
KIND := $(if $(findstring -b-soundgrid,$(NAME)),soundgrid,$(if $(findstring -b-aoip,$(NAME)),aoip))
BOX := $(firstword $(subst -b-, ,$(NAME)))
SD16 := $(SOURCE)/boxes/behringer-sd16
ASK := MAKEFLAGS= $(MAKE) -s -f Makefile -f $(abspath print.mk.txt)
AUDIO = $(abspath $(WORK))/test-program
LIMIT ?= 3600
compare: compare-start compare-audio
	@echo "OK $(NAME): start, ping and audio, no difference"

compare-start: arguments
	@mkdir -p $(WORK)
	@set -o pipefail; $(PYTHON) -u side_by_side.py $(BUILD) $(SOURCE) --work $(WORK) --jobs $(JOBS) --limit $(LIMIT) --ms 60 --reach 'ping answered' --still still-start.txt | tee $(WORK)/start.txt

compare-audio: arguments kind
	@mkdir -p $(AUDIO)
	@locks="$$($(ASK) -C $(SOURCE)/boxes/shared/lattice print-BOARD_FWDEFS BOX=$(BOX) KIND=$(KIND))"; \
	  $(MAKE) -s program-$(KIND) LOCKS="$$locks" > $(WORK)/program.log 2>&1 || { tail -n 5 $(WORK)/program.log; exit 1; }
	@set -o pipefail; $(PYTHON) -u side_by_side.py $(BUILD) $(SOURCE) --work $(WORK) --jobs $(JOBS) --limit $(LIMIT) --ms 400 --reach 'every frame of the file played' --still still-audio.txt --warp 0 \
	  --program $(AUDIO) --frames $(AUDIO)/frames.hex | tee $(WORK)/audio.txt

# The program and the frames of `make test-top` of the AoIP firmware (sim/board.c): two flows each way, without a network around it. With the start file of the firmware: that of the test
# spreads the program over all of its memory, and an image whose program needs less has no block RAM for the last part.
# DL32 PLL8 holds reset for 20 ms after speed qualifies. Keep both streams
# running past release so the comparison still exercises the audio pins.
program-aoip:
	$(MAKE) -C $(SD16)/aoip/fw BOX=$(BOX) BOARD_FWDEFS="$(LOCKS)" B=$(AUDIO) SRC=../sim/board.c REUSED=
	cd $(SD16)/aoip/sim && BOX=$(BOX) BOARD_FWDEFS="$(LOCKS)" $(PYTHON) -c "import test_top as t; t.play('$(AUDIO)/frames.hex', t.rows(False, $(if $(filter -DDL32_PLL8,$(LOCKS)),1536,150)))"
# The firmware itself with the short waits of its own test of the whole box, and the frames of the scenario `as-built`.
program-soundgrid:
	$(MAKE) -C $(SD16)/soundgrid/fw BOX=$(BOX) BOARD_FWDEFS="$(LOCKS)" B=$(AUDIO) NET=1 FWDEFS="$$($(ASK) -C $(SD16)/soundgrid print-TOP_FWDEFS BOX=$(BOX) BOARD_FWDEFS="$(LOCKS)") -DNET_SECOND_MS=2"
	$(PYTHON) soundgrid_frames.py $(SOURCE) $(BOX) $(BUILD)/yosys.log $(AUDIO)/frames.hex

arguments:
	@test -f "$(BUILD)/top.json" -a -d "$(SOURCE)/boxes/shared/lattice" || { echo "BUILD is a folder like boxes/shared/lattice/build/sd8-b-aoip, SOURCE the repository at the commit of that build"; exit 2; }

kind:
	@test -n "$(KIND)" || { echo "the folder of a build is called <box>-b-aoip or <box>-b-soundgrid, not $(NAME): for another one there is only make compare-start"; exit 2; }

help:
	@sed -n 's/^## //p' $(MAKEFILE_LIST)

.PHONY: test test-cells test-converter_link test-side_by_side compare compare-start compare-audio program-aoip program-soundgrid arguments kind help
