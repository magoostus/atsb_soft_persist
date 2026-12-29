# Copyright (c) 2026 Rieger Gergő and the OpenStagebox contributors
# Program of the test image: main.c, name.c and page.c, and the network of the SD16, compiled where it lies. fw.hex to fw5.hex are the memories of its gateware (rtl/cpu/prog_rom.v);
# the program fits the first one or two, the others are zeros, so that the image stays small.
CROSS ?= $(firstword $(foreach p,riscv64-elf- riscv32-unknown-elf- riscv64-unknown-elf-,$(if $(shell command -v $(p)gcc 2>/dev/null),$(p))))
# BOX=sd8-b|sd16-b|dl8-b|s32-a|dl32-a: box.h.
BOX ?= sd8-b
B ?= ../build/$(BOX)/fw
AOIP := ../../../behringer-sd16/aoip
SD16 := $(AOIP)/base/sd16/fw
SRC := main.c name.c page.c $(addprefix $(AOIP)/fw/,dns.c msg.c stencil.c) $(addprefix $(SD16)/,util.c crc32.c mode.c rxphase.c net.c net_arp.c net_dhcp.c net_linklocal.c net_tcp.c)
STACK_BYTES := 1280
CHECK := python3 $(AOIP)/fw/check_instructions.py
MARCH := $(shell $(CHECK) march $(AOIP)/rtl/soc.v)
CFLAGS := -I. -I$(AOIP)/fw -I$(SD16) -I$(B) -include shadow.h -DBOX_$(shell echo $(BOX) | tr a-z- A-Z_) -march=$(MARCH) -mabi=ilp32 -mstrict-align -Os -flto -ffreestanding -fno-builtin -ffunction-sections \
          -fdata-sections -fno-jump-tables -msmall-data-limit=256 -Wall -Wextra -Werror -std=c11 -g $(FWDEFS)
LDFLAGS := -nostdlib -static -Wl,-u,memcpy,-u,memset -L$(B) -Wl,-T,$(AOIP)/fw/link.ld -Wl,--defsym=STACK_BYTES=$(STACK_BYTES) -Wl,--defsym=ROM_BYTES=38912 -Wl,--defsym=RAM_BYTES=7168 -Wl,--gc-sections -Wl,--no-warn-rwx-segments -Wl,-Map,$(B)/fw.map
LIBGCC := $(shell $(CROSS)gcc -march=rv32iac -mabi=ilp32 -print-libgcc-file-name)

$(B)/fw.hex: $(B)/fw.elf
	$(CROSS)objcopy -O binary $< $(B)/fw.bin
	python3 ../../../../tools/firmware/bin2hex.py $(B)/fw.bin $(foreach f,fw.hex fw1.hex fw2.hex fw3.hex,$(B)/$(f) 2048) $(B)/fw4.hex 1024 $(B)/fw5.hex 512

$(B)/fw.elf: $(SRC) $(wildcard *.h $(AOIP)/fw/*.h $(SD16)/*.h) $(AOIP)/fw/link.ld $(AOIP)/rtl/soc.v Makefile FORCE
	@mkdir -p $(B)
	@sh $(AOIP)/fw/stamp.sh $(B)/build.h boxes/shared/first-test
	@: > $(B)/order.ld
	@echo $(BOX) first-test > $(B)/built_with.txt
	$(CROSS)gcc $(CFLAGS) $(LDFLAGS) -o $@ $(SD16)/start.S $(SRC) $(LIBGCC)
	@$(CHECK) check $(AOIP)/rtl/soc.v $(CROSS) $@ _code_end
	@python3 $(AOIP)/fw/check_stack.py $(CROSS) $@ _code_end $(STACK_BYTES)
	@$(CROSS)size $@

FORCE:
.PHONY: FORCE
.DELETE_ON_ERROR:
