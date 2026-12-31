#!/bin/sh
# For Raspberry Pi OS Lite or another Debian host with systemd.
set -eu
cd "$(dirname "$0")"
[ "$(id -u)" -eq 0 ] || { echo 'Run sudo sh install.sh' >&2; exit 1; }
[ -d /run/systemd/system ] || { echo 'This installer requires a running systemd host.' >&2; exit 1; }
/usr/bin/python3 -I -B -c 'import sys; sys.exit(0 if sys.version_info >= (3, 9) else "Python 3.9+ required")'
/usr/bin/python3 -I -B ./dl32.py --version >/dev/null
if ! getent passwd dl32cfg >/dev/null; then
    useradd --system --user-group --home-dir /var/lib/dl32 --no-create-home --shell /usr/sbin/nologin dl32cfg
fi
[ "$(id -u dl32cfg)" != 0 ] && [ "$(id -gn dl32cfg)" = dl32cfg ] || { echo 'Check existing dl32cfg user/group.' >&2; exit 1; }
install -d -o dl32cfg -g dl32cfg -m 0700 /var/lib/dl32
install -d /usr/local/bin
install -o root -g root -m 0755 dl32.py /usr/local/bin/dl32ctl
install -o root -g root -m 0644 dl32.service.txt /etc/systemd/system/dl32.service
systemctl daemon-reload
systemctl enable dl32.service
echo 'Profiles include 48 V for all 32 inputs. Armed boxes resume automatic recall.'
systemctl restart dl32.service
systemctl is-active --quiet dl32.service
echo 'DL32 companion running. Existing profiles preserved.'
echo 'Enroll a new stagebox only with sudo dl32ctl add stage PRIMARY_IP'
