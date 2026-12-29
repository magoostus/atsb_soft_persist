# Copyright (c) 2026 Rieger Gergő and the OpenStagebox contributors
# SD16 as a unit of a PTPv1 audio network: tests, simulations and the processor program. `make help` lists the commands.
# Each part brings its own tests/<part>.mk.txt or sim/<part>.mk.txt, which adds its targets to TESTS. Lines that begin with ## are the help.
# Several people build at the same time: B=build/<name> gives each one an own folder.
# BOX=sd8 or another one of docs/lineup.md: everything for that box instead (boxes/shared/lineup, tests/box.py), in a folder of its own. BOX=s32: the tests on the computer with the numbers
# of an S32; its program and gateware are built in boxes/behringer-s32/s32flex-plus/aoip, which calls the tests here.
BOX ?= sd16
include ../../shared/lineup/box.mk.txt
export BOX
B ?= build$(if $(filter-out sd16,$(BOX)),/$(BOX))
PYTHON ?= python3
SD16 := base/sd16
S32 := ../../behringer-s32/s32flex-plus/aoip
# BOARD_FWDEFS: what the board of a box may not do yet (boxes/shared/lattice/boards), for its program and for the tests on the computer.
BOARD_FWDEFS ?=
export BOARD_FWDEFS
# The numbers of the box, said a second time for the tests in C.
TEST_NUMBERS := $(shell BOX=$(BOX) $(PYTHON) -B tests/box.py)
# Host programs: always with the sanitizers. FWINC finds our headers first, then those of the sd16 target; for an S32 its own before both.
BOX_FLAGS := $(BOX_C)$(if $(filter s32,$(BOX)), -I$(S32)/fw -Wno-type-limits) $(BOARD_FWDEFS)
SHADOW := $(if $(filter s32,$(BOX)),$(S32)/fw,fw)/shadow.h
FWINC := -Ifw -I$(SD16)/fw -Itests
HOSTCC = cc -std=c11 -D_DEFAULT_SOURCE -g -O1 -Wall -Wextra -Werror -fsanitize=address,undefined -fno-sanitize-recover=all $(BOX_FLAGS) $(TEST_NUMBERS) $(FWINC) -include $(SHADOW)
# What the gateware is told of the box, as ise/stage.py does for the unit. The C programs: BOX_FLAGS.
BOX_RTL := $(if $(filter-out sd16,$(BOX)),$(if $(filter-out 0,$(BOX_CHAIN)),-DCHAIN=$(BOX_CHAIN)) $(BOX_V) -DINPUTS=$(BOX_INPUTS))
TESTS :=

## BOX=sd8              behind any of these: for an SD8 instead of an SD16
## BOX=s32              behind a test on the computer: with the numbers of an S32
## make test            every test below
## make fw              the processor program, with its size
## make size FILES=...  bytes of single files of fw/ for the processor
all: test

include $(sort $(wildcard sim/*.mk.txt))
SIMULATIONS := $(TESTS)
include $(sort $(wildcard tests/*.mk.txt))

test: $(TESTS)

## make test-program    those that need no simulation of the gateware: the program, on this computer
test-program: $(filter-out $(SIMULATIONS),$(TESTS))

help:
	@sed -n 's/^## //p' $(MAKEFILE_LIST)

fw:
	$(MAKE) -C fw B=../$(B)/fw

size:
	$(MAKE) -s -C fw B=../$(B)/fw size $(if $(FILES),FILES="$(FILES)")

clean:
	rm -rf $(B)

.PHONY: all test test-program help fw size clean $(TESTS)
