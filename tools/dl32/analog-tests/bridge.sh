#!/bin/sh
set -eu
here=$(cd "$(dirname "$0")" && pwd)
mkdir -p "$B"
cc -std=c11 -D_DEFAULT_SOURCE -O1 -g -Wall -Wextra -Werror -fsanitize=address,undefined -fno-sanitize-recover=all -DBOX=dl32 $BOARD_FWDEFS -Ifw -Ibase/sd16/fw -Itests -include fw/shadow.h "$here/bridge_test.c" fw/ptp1.c fw/follow.c fw/rate.c fw/msg.c fw/stencil.c fw/side.c -lm -o "$B/bridge_test"
"$B/bridge_test"
