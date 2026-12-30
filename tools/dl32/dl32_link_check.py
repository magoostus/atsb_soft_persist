#!/usr/bin/env python3
"""DL32 B PLL8 Up 12. Run python3 dl32_link_check.py PRIMARY_IPV4.
On a computer on the primary LAN, pass its local IPv4 as a second
argument if automatic adapter choice fails. Uses only standard Python 3.
Receives the box's regular multicast reports for 10 s. No discovery,
writes, recording or routing changes. Reading /d starts a new interval
for the device's buffer reserve measurement, as on the web page.
"""
import collections
import http.client
import ipaddress
import json
import socket
import sys
import time


def get(ip, route):
    h = http.client.HTTPConnection(str(ip), 80, timeout=4)
    try:
        h.request("GET", "/" + route, headers={"Connection": "close"})
        r = h.getresponse()
        if r.status != 200:
            raise ValueError("HTTP %d reading /%s" % (r.status, route))
        return json.loads(r.read(32768))
    finally:
        h.close()


def number(d, offset, width=2):
    return int.from_bytes(d[offset:offset + width], "big")


def decode(d, identity):
    # Exact layouts in 0.3.5.12, offsets from the start of the UDP payload.
    if (len(d) < 36 or d[:2] != b'\xff\xff' or d[8:16] != identity or
            d[16:24] != b'Audinate' or number(d, 2) != len(d)):
        return None
    opcode = number(d, 26)
    if opcode == 0x11:
        if len(d) == 96 and number(d, 32) == 1:
            return "interfaces", (1,)
        if len(d) == 148 and number(d, 32) == 2:
            return "interfaces", (2, number(d, 64, 4), number(d, 68), any(d[76:80]))
    if opcode == 0x20:
        if len(d) == 180 and number(d, 68) == 1:
            return "clock", (1,)
        if len(d)==268 and number(d,24)==0x0739 and number(d,124)==4:
            return "clock", (2, bool(number(d,148)&2), number(d,160),
                             number(d,254), number(d,258), d[38], number(d,110),
                             number(d,176), number(d,192), d[248], d[89])
        if len(d) == 204 and number(d, 68) == 2 and number(d, 70) == 56:
            return "clock", (2, bool(number(d, 148) & 2), number(d, 160),
                             number(d, 198), number(d, 202), d[38], number(d,110))
    return None


def listen(ip, adapter, identity):
    if not adapter:
        # An unconnected UDP socket is routed locally by connect(). No payload is sent.
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as route:
            route.connect((ip, 8702))
            adapter = route.getsockname()[0]
    seen = collections.Counter()
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM, socket.IPPROTO_UDP) as rx:
        rx.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        if hasattr(socket, "SO_REUSEPORT") and sys.platform == 'darwin':
            rx.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEPORT, 1)
        rx.bind(("", 8702))
        membership = socket.inet_aton("224.0.0.231") + socket.inet_aton(adapter)
        rx.setsockopt(socket.IPPROTO_IP, socket.IP_ADD_MEMBERSHIP, membership)
        rx.settimeout(0.5)
        end = time.monotonic() + 10
        while time.monotonic() < end:
            try:
                data, source = rx.recvfrom(2048)
            except socket.timeout:
                continue
            if source[0] == ip:
                report = decode(data, identity)
                if report:
                    seen[report] += 1
    return seen


def show(seen):
    for (kind, fields), count in seen.items():
        if fields[0] == 1:
            result = "only A advertised"
        elif kind == 'interfaces':
            _, speed, mode, has_ip = fields
            result = "B speed %d Mb/s | address mode code %d | B address present %s" % (
                speed, mode, has_ip)
        else:
            _, down, state, a, b, pref, wc = fields[:7]
            result = "B link-down flag %s | B clock state %d | A/B interface indexes %d/%d" % (
                down, state, a, b)
            result += " | Preferred Leader %s | word-clock state %d" % ("on" if pref else "off", wc)
            if len(fields)>7:
                roles={3:"disabled",4:"listening",6:"leader",7:"passive",9:"follower"}
                a2,b2,pri,domain=fields[7:]
                result += " | v2 A/B %s/%s | Priority 1 %d | domain %d" % (roles.get(a2,a2),roles.get(b2,b2),pri,domain)
        print("%d x %s report | %s" % (count, kind, result))
    if len({k for k, _ in seen}) < 2:
        print("Reports missing. Check the selected primary LAN, local firewall and UDP 8702 access.")
        print("Missing reports alone cannot establish a cable fault.")
    elif any(f[0] == 1 for _, f in seen):
        print("At least one report advertised a single interface. Repeat after startup has settled.")
    elif any((f[1] != 100 if k == 'interfaces' else f[1]) for k, f in seen):
        print("The device reported B down at least once. Check the web readings and link stability.")
    else:
        print("Both report types consistently show B up. If Controller disagrees, suspect status interpretation.")


def snapshot(ip):
    state, detail, flows = [get(ip, route) for route in ("s", "d", "e")]
    if state["label"] != "PLL8 Up 12":
        raise ValueError("Expected DL32 firmware with the PLL8 Up 12 label")
    addr = bytes(detail["mac"])
    if len(addr) != 6:
        raise ValueError("Invalid device ID")
    print("Web | Preferred Leader %s | clock role %s" % (
          "on" if state["preferred"] else "off", ["searching", "locked follower", "acquiring", "leader"][state["clock"]]))
    print("Web | links A/B %s | network states A/B %s | B address present %s" %
          (detail["link"], state["nets"], any(detail["ipb"])))
    print("Local TX flows enabled on B %d | B audio RX counter %s | B CRC counter %s" %
          (sum(bool(n and w & 2) for n, w in zip(flows["slots"], flows["ways"])),
           detail["rxb"], detail["crcb"]))
    return addr[:3] + b'\xff\xfe' + addr[3:]


def main():
    ip = str(ipaddress.IPv4Address(sys.argv[1] if len(sys.argv) > 1
             else input("DL32 primary IPv4 address > ").strip()))
    adapter = str(ipaddress.IPv4Address(sys.argv[2])) if len(sys.argv) > 2 else None
    ident = snapshot(ip)
    print("Listening for this DL32's regular status reports for 10 seconds...", flush=True)
    seen = listen(ip, adapter, ident)
    if ident != snapshot(ip):
        raise ValueError("Device identity changed during the check")
    show(seen)


if __name__ == "__main__":
    try:
        main()
    except (OSError, KeyError, ValueError, TypeError, http.client.HTTPException) as ex:
        sys.exit("Check incomplete. %s" % ex)
