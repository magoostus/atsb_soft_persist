#!/bin/sh
# Test of build_remote.sh with a false ISE computer: `ssh` and `scp` are replaced, nothing leaves this computer. The
# sources sent are those of the firmware, the ISE project finds them all, the pinout is its own; a build that fails, or
# that does not meet its timing, gives an error. The build script and its gates have their own test
# (boxes/behringer-sd16/soundgrid/ise/test_check_reports.sh).
set -e
cd "$(dirname "$0")/../.."
W=$(mktemp -d); trap 'rm -rf "$W"' EXIT
mkdir "$W/bin" "$W/remote"
cat > "$W/bin/ssh" <<'S'
#!/bin/sh
for a; do last=$a; done
printf '%s\n' "$last" >> "$FALSE_REMOTE"/../commands
case "$last" in *build.sh*) echo "$FALSE_RESULT" ;; esac
S
cat > "$W/bin/scp" <<'S'
#!/bin/sh
# to the computer: every argument that is a file; from it: a false image, 64 bytes that begin with the sync word and the
# IDCODE of the XC3S1400A (0x02230093). By it image_size.py finds the type of the box, and so the size proven on it.
for a; do last=$a; done
case "$last" in
    *@*) for a; do [ -f "$a" ] && cp "$a" "$FALSE_REMOTE"/ || :; done ;;
    *) printf '\252\231\061\302\002\043\000\223%056d' 0 > "$last"/top.bit ;;
esac
S
chmod +x "$W"/bin/*
T=boxes/behringer-sd16/soundgrid
NAME=behringer-sd16-soundgrid
# build <result of the computer> [VARIANT] [ISE_DIR] [NET] [AES_PINS]
build() {
    rm -f "$W"/remote/*
    rm -f "$W"/commands
    env NET="${4:-}" AES_PINS="${5:-}" VARIANT="${2:-}" PATH="$W/bin:$PATH" FALSE_REMOTE="$W/remote" FALSE_RESULT="$1" ISE_HOST=nobody@invalid \
        ISE_DIR="${3:-/none}" BOX="${BOX-behringer-sd16}" FIRMWARE="${FIRMWARE-soundgrid}" OUT="$W/out" \
        sh toolchains/xilinx-ise/build_remote.sh > "$W/log" 2>&1
}
fail() { echo "FAILED: $*"; cat "$W/log"; exit 1; }
build "BUILD_OK x" || fail "a good build is refused"
grep -q "pages of 2 KiB (proven on hardware: 290)" "$W/log" || fail "size of the image not looked at"
cmp -s "$W/remote/top.ucf" $T/constraints/sd16.ucf || fail "pinout"
for f in top.v soc.v; do cmp -s "$W/remote/$f" $T/rtl/$f || fail "$f"; done
cmp -s "$W/remote/audio.v" $T/rtl/audio/audio.v || fail "audio.v"
for f in $(sed 's/.*"\(.*\)".*/\1/' $T/ise/top.prj) fw.hex fw1.hex fw2.hex fw3.hex build.sh check_reports.sh pads.txt top.xst; do
    [ -s "$W/remote/$f" ] || fail "$f not sent"
done
[ -s "$W/out/$NAME.bit" ] && [ ! -e "$W/out/top.bit" ] || fail "name of the image"
grep -qx "rm -rf '/none/$NAME' && mkdir -p '/none/$NAME'" "$W/commands" || fail "work folder"
grep -qx "sh '/none/$NAME/build.sh' '/none/$NAME'" "$W/commands" || fail "command of the build"
build "BUILD_OK x" no-preamps || fail "variant refused"
[ -s "$W/out/$NAME-no-preamps.bit" ] && grep -q "parameter NO_PREAMPS = 1" "$W/remote/top.v" || fail "variant"
build "BUILD_FAILED x" && fail "a failed build is accepted"
echo "own sources, pinout, work folder and image name, failures reported"
# The web page: in program and gateware by default, in neither with NET=0.
build "BUILD_OK x" || fail "refused"
grep -q '"net.c"' "$W/out/fw/unity.c" && grep -q "parameter NET = 1" "$W/remote/top.v" || fail "no web page by default"
build "BUILD_OK x" "" /none 0 || fail "refused"
[ -s "$W/out/$NAME-no-net.bit" ] && ! grep -q '"net.c"' "$W/out/fw/unity.c" && grep -q "parameter NET = 0" "$W/remote/top.v" || fail "NET=0"
build "BUILD_OK x" "" /none 2 && fail "NET=2"
# The cost table of place and route goes along, a number only.
export PAR_SEED=3; build "BUILD_OK x" || fail "refused"
grep -qx "PAR_SEED=3 sh '/none/$NAME/build.sh' '/none/$NAME'" "$W/commands" || fail "PAR_SEED=3"
PAR_SEED='3;x'; build "BUILD_OK x" && fail "PAR_SEED is no number"
unset PAR_SEED
# The pads of the digital outputs: there by default. Without them only the first line of top.v and four lines of the pinout differ.
build "BUILD_OK x" || fail "refused"
rm -rf "$W/with"; cp -R "$W/remote" "$W/with"
[ "$(grep -c '^NET "aes_[ab]_[pn]" ' "$W/with/top.ucf")" = 4 ] || fail "pinout of the digital outputs"
build "BUILD_OK x" "" /none "" 0 || fail "refused"
[ -s "$W/out/$NAME-aes-pins-off.bit" ] || fail "AES_PINS=0: name of the image"
for f in "$W"/remote/*; do
    n=$(basename "$f")
    case $n in
        top.v) [ "$(head -1 "$f")" = '`define AES_PINS_OFF' ] && tail -n +2 "$f" | cmp -s - "$W/with/$n" || fail "AES_PINS=0: top.v" ;;
        top.ucf) ! grep -q 'aes_[ab]\|T13\|R13\|P12\|P13' "$f" && grep -v '^NET "aes_[ab]_[pn]" ' "$W/with/$n" | cmp -s - "$f" || fail "AES_PINS=0: pinout" ;;
        *) cmp -s "$f" "$W/with/$n" || fail "AES_PINS=0: $n differs" ;;
    esac
done
[ "$(ls "$W/remote")" = "$(ls "$W/with")" ] || fail "AES_PINS=0: other files"
build "BUILD_OK x" "" /none "" 2 && fail "AES_PINS=2"
build "BUILD_OK x" "" 'C:\none' && fail "a Windows folder for the Linux computer"
[ ! -e "$W/commands" ] || fail "commands sent with a Windows folder"
(BOX=; build "BUILD_OK x") && fail "no box named"
(FIRMWARE=; build "BUILD_OK x") && fail "no firmware named"
(BOX=midas-dl8; build "BUILD_OK x") && fail "a box without a firmware here"
# The SD8: the sources of the SD16 but for the length of the preamp chain, and a program of its own. The two must never be mixed.
build "BUILD_OK x" || fail "refused"
grep -q "parameter CHAIN = 144," "$W/remote/top.v" && strings "$W/out/fw/fw.elf" | grep -q "sd16-soundgrid" || fail "chain or program of the SD16"
rm -rf "$W/with"; cp -R "$W/remote" "$W/with"
(BOX=behringer-sd8; build "BUILD_OK x") || fail "SD8 refused"
[ -s "$W/out/behringer-sd8-soundgrid.bit" ] && [ ! -e "$W/out/$NAME.bit" ] || fail "SD8: name of the image"
grep -q "parameter CHAIN = 72," "$W/remote/top.v" && strings "$W/out/fw/fw.elf" | grep -q "sd8-soundgrid" || fail "chain or program of the SD8"
for f in "$W"/remote/*; do
    n=$(basename "$f")
    case $n in
        top.v) [ "$(diff "$f" "$W/with/$n" | grep -c '^[<>]')" = 2 ] || fail "SD8: more than one line of top.v differs" ;;
        fw*.hex) ;;
        *) cmp -s "$f" "$W/with/$n" || fail "SD8: $n differs" ;;
    esac
done
# AoIP: the folder that its own script makes, for every box that has a board with this FPGA, and for no other.
for b in behringer-sd16 behringer-sd8; do
    (BOX=$b; FIRMWARE=aoip; build "BUILD_OK x") || fail "AoIP of $b refused"
    [ -s "$W/out/$(cat "$W/remote/image_name.txt")" ] && [ "$(cut -d- -f1-3 "$W/remote/image_name.txt")" = "$b-aoip" ] || fail "AoIP of $b: name of the image"
    cmp -s "$W/remote/soc.v" boxes/behringer-sd16/aoip/rtl/soc.v && [ -s "$W/remote/fw5.hex" ] || fail "AoIP of $b: sources"
done
# A box with a board of its own, either firmware: the board around the gateware, its settings before every source, the program with its locks.
for f in aoip soundgrid; do
    (BOX=midas-dl16; FIRMWARE=$f; build "BUILD_OK x") || fail "$f of the DL16 refused"
    grep -q "^midas-dl16-a-$f" "$W/remote/image_name.txt" && grep -q "^module board(" "$W/remote/board.v" && grep -qx "\`define MAIL_LOCKED" "$W/remote/top.v" \
        && grep -q '^NET "serial_card_a" *LOC = C6 ' "$W/remote/top.ucf" || fail "$f of the DL16: its board"
done
# Two boxes with the board of another one: the program and the name of the image are their own.
for b in s16:s16 s32:s32a; do
    (BOX=behringer-${b%:*}; FIRMWARE=soundgrid; build "BUILD_OK x") || fail "SoundGrid of the old ${b%:*} refused"
    [ "$(cat "$W/remote/image_name.txt")" = "behringer-${b%:*}-a-soundgrid.bit" ] && grep -aq "(${b#*:}-soundgrid " "$W/out/fw/fw.bin" || fail "SoundGrid of the old ${b%:*}: its name"
done
(FIRMWARE=aoip; build "BUILD_FAILED x") && fail "a failed AoIP build is accepted"
(FIRMWARE=aoip; build "BUILD_OK x" no-preamps) && fail "an option that AoIP does not have"
(BOX=midas-dl8; FIRMWARE=aoip; build "BUILD_OK x") && fail "a box without a board"
(BOX=midas-dl9; FIRMWARE=aoip; build "BUILD_OK x") && fail "a box that does not exist"
sh $T/ise/test_check_reports.sh || fail "gates of the SD16"
echo OK
