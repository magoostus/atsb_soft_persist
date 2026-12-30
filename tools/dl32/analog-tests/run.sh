#!/bin/sh
# From boxes/behringer-sd16/aoip with BOX=dl32, BOARD_FWDEFS and B exported.
set -eu
here=$(cd "$(dirname "$0")" && pwd)
mkdir -p "$B"
make "$B/web/webbench"
python3 -B "$here/analog_web.py" "$B/web/webbench"
sed -e '/^int main(/,$d' -e 's/put(more + 4, 16, 2)/put(more + 4, fpp, 2)/' -e 's/^static unsigned start(/static unsigned fpp=16; static unsigned start(/' -e 's/samples = v \& 16/samples = v \& 128 ? 4 : v \& 16/' tests/test_txgroup.c > "$B/flow48.c"
cat "$here/flow48.c" >> "$B/flow48.c"
flags="-std=c11 -D_DEFAULT_SOURCE -O1 -g -Wall -Wextra -Werror -fsanitize=address,undefined -fno-sanitize-recover=all -DBOX=dl32 $BOARD_FWDEFS -DTEST_INPUTS=32 -DTEST_OUTPUTS=16 -DTEST_NAME_LEN=4 -Ifw -Ibase/sd16/fw -Itests -include fw/shadow.h"
cc $flags "$here/gain.c" fw/preamp.c base/sd16/fw/sg_gain.c base/sd16/fw/sg_mute.c base/sd16/fw/util.c -o "$B/gain"
"$B/gain"
cc $flags "$B/flow48.c" fw/rx_find.c fw/arc.c fw/arc_set.c fw/info.c fw/info_set.c fw/names.c fw/address.c fw/mdns.c fw/txflow.c fw/stencil.c fw/side.c tests/others.c base/sd16/fw/peaks.c fw/device.c fw/rate.c fw/msg.c fw/dns.c tests/platform.c base/sd16/fw/util.c -o "$B/flow48"
"$B/flow48"
"$B/flow48" portB
cc $flags "$here/port_reports.c" fw/rx_find.c fw/arc.c fw/arc_set.c fw/info.c fw/info_set.c fw/names.c fw/address.c fw/mdns.c fw/txflow.c fw/stencil.c fw/side.c tests/others.c base/sd16/fw/peaks.c fw/device.c fw/rate.c fw/msg.c fw/dns.c tests/platform.c base/sd16/fw/util.c -o "$B/port_reports"
"$B/port_reports" > "$B/ports.txt"
python3 -B "$here/check_ports.py" "$B/ports.txt"
cc $flags "$here/clock_options.c" fw/rx_find.c fw/arc.c fw/arc_set.c fw/info.c fw/info_set.c fw/names.c fw/address.c fw/mdns.c fw/txflow.c fw/stencil.c fw/side.c tests/others.c base/sd16/fw/peaks.c fw/device.c fw/rate.c fw/msg.c fw/dns.c tests/platform.c base/sd16/fw/util.c -o "$B/options"
"$B/options" > "$B/replies.txt"
test "$(wc -l < "$B/replies.txt")" -eq 48
echo 'PASS 48 clock and model replies, preferred leader and read-only external sync'
iverilog -g2012 -DSIM -DDL32_ANALOG_GAIN -s unity_tb -o "$B/unity" "$here/unity.v" base/sd16/rtl/audio/level.v
vvp -N "$B/unity"
# Record writes to the eight hardware delay entries in the host model.
sed -e '/^static uint32_t groups/i\
unsigned offsets[8], changes[8];
' -e 's/assert(v >= 24 .*hw_latency = v;/unsigned nflow=(v >> 8) \& 7; assert((v >> 11)==1 \&\& (v \& 255) >= 12 \&\& (v \& 255) <= 240); offsets[nflow]=v \& 255; changes[nflow]++;/' tests/rx_world.c > "$B/rx_world.c"
sed '/^static uint32_t status(/,$d' tests/test_rx.c > "$B/receive.c"
cat "$here/receive.c" >> "$B/receive.c"
cc $flags -o "$B/receive" "$B/receive.c" fw/rx.c fw/rx_arc.c fw/rx_find.c fw/rx_flow.c fw/arc.c fw/arc_set.c fw/names.c fw/mdns.c fw/stencil.c fw/txflow.c fw/side.c "$B/rx_world.c" tests/rx_sender.c fw/device.c fw/rate.c fw/msg.c fw/dns.c tests/platform.c base/sd16/fw/util.c
"$B/receive"
