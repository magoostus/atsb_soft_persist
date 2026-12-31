#!/usr/bin/python3 -IB
"""Lightweight companion for the DL32 B PLL8 Up 12 and SPI 11 images. Python 3.9+."""
import argparse
import contextlib
import datetime
import fcntl
import http.client
import ipaddress
import json
import logging
import os
from pathlib import Path
import pwd
import re
import signal
import socket
import struct
import sys
import tempfile
import time

VERSION = "0.2.0"
BASE = Path("/var/lib/dl32")
POLL, STABLE, WINDOW = 5, 10, 90
LABEL = "PLL8 Up 12"
LEGACY_LABEL = "PLL8 SPI 11"
KEEP = 10
log = logging.getLogger("dl32")


class Error(Exception):
    pass


class WrongUnit(Error):
    pass


def check(ok, message):
    if not ok:
        raise Error(message)


def alias(s):
    check(isinstance(s, str) and re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9_-]{0,39}", s),
          "Use 1–40 letters, digits, underscores or hyphens starting with a letter or digit.")
    return s


def address(value):
    ip = ipaddress.IPv4Address(value)
    check(str(ip) == value and not (ip.is_multicast or ip.is_unspecified or ip.is_reserved),
          "Use a single unicast IPv4 address.")
    return value


def identity(mac):
    check(isinstance(mac, str) and re.fullmatch(r"02:53:3d(:[a-f0-9]{2}){3}", mac),
          "Unexpected ATSB AoIP MAC address.")
    return mac


def integer(n, values):
    return type(n) is int and n in values


def default(mac, channels=()):
    settings = dict(name="DL32-" + mac.replace(":", "")[-6:], rate=48000, ptp=4,
                priority1=248, preferred=0, latency_us=1000, step=[1]*32,
                inputs=[f"{i:02}" for i in range(1, 33)],
                outputs=[f"{i:02}" for i in range(1, 17)],
                routes=[None]*16,
                groups={str(8-i): list(range(1+8*i, 9+8*i)) for i in range(4)})
    if channels:
        settings["p48"] = {str(n): 0 for n in channels}
    return settings


def validate(p):
    if isinstance(p, dict) and "p48" in p:
        values = p["p48"]
        check(isinstance(values, dict) and values and
              all(k in {str(n) for n in range(1, 33)} and integer(v, (0, 1))
                  for k, v in values.items()), "Invalid 48 V settings.")
    check(isinstance(p, dict) and set(p)-{"p48"} == set(default("")),
          "Profile has missing or unknown settings.")
    check(isinstance(p["name"], str) and re.fullmatch(r"[A-Za-z0-9-]{1,31}", p["name"])
          and p["name"].strip("-") == p["name"], "Invalid device name.")
    for key, choices in dict(rate=(44100, 48000), ptp=(1, 2, 3, 4), preferred=(0, 1),
                             priority1=(16, 64, 128, 248),
                             latency_us=(250, 500, 1000, 2000, 4000, 5000)).items():
        check(integer(p[key], choices), f"Invalid {key}.")
    check(not (p["ptp"] == 2 and p["preferred"]), "Disable Preferred Leader in v2 follower mode.")
    check(p["ptp"] >= 3 or p["priority1"] == 248, "Priority 1 applies in bridge modes only.")
    for key, count in dict(step=32, inputs=32, outputs=16, routes=16).items():
        check(isinstance(p[key], list) and len(p[key]) == count, f"Invalid {key} count.")
    check(all(integer(x, range(20)) for x in p["step"]), "Invalid preamp step.")
    for key in ("inputs", "outputs"):
        names = p[key]
        reserved = {f"{i:02}" for i in range(1, len(names)+1)}
        for i, name in enumerate(names, 1):
            check(isinstance(name, str) and re.fullmatch(r"[ -~]{1,31}", name)
                  and not set(name).intersection("=.@")
                  and (name not in reserved or name == f"{i:02}"), f"Invalid {key} label {i}.")
        check(len({x.lower() for x in names}) == len(names), "Duplicate channel label.")
    for item in p["routes"]:
        check(item is None or (isinstance(item, list) and len(item) == 2
              and all(isinstance(x, str) and re.fullmatch(r"[ -~]{1,31}", x) for x in item)),
              "Invalid routing source. Use printable ASCII channel and device names.")
    check(isinstance(p["groups"], dict), "Missing multicast map.")
    slots = 0
    for k, chans in p["groups"].items():
        check(isinstance(k, str) and re.fullmatch("[1-8]", k) and isinstance(chans, list)
              and 1 <= len(chans) <= 8 and all(integer(x, range(33)) for x in chans)
              and any(chans), "Invalid multicast group.")
        slots += len(chans)
    check(slots <= 48 and (75*len(p["groups"]) + 48*slots)*p["rate"] <= 160000000,
          "Multicast table exceeds the transmit budget.")
    return p


def word(data, at):
    check(0 <= at <= len(data)-2, "Short ARC reply.")
    return struct.unpack_from(">H", data, at)[0]


def text_at(data, at, start):
    end = data.find(b"\x00", at)
    check(start <= at < end <= at+31, "Invalid ARC string.")
    return data[at:end].decode("ascii")


def label_packet(names, tx):
    size = 6 if tx else 4
    items, strings = bytearray(), bytearray()
    for num, name in enumerate(names, 1):
        offset = 0
        if name != f"{num:02}":
            offset = 12 + size*len(names) + len(strings)
            strings += name.encode("ascii") + b"\0"
        if tx:
            items += bytes(2)
        items += struct.pack(">HH", num, offset)
    return bytes([len(names)]*2) + items + strings


def route_packet(num, route):
    if route is None:
        return struct.pack(">BBHHH", 1, 1, num, 0, 0)
    ch, unit = [x.encode("ascii") + b"\0" for x in route]
    return struct.pack(">BBHHH", 1, 1, num, 18, 18+len(ch)) + ch + unit


def gain(step):
    return f"{(step-1)*2.5:g}"


class Box:
    """Control a single primary IP. Discovery is a separate, read-only step."""
    allowed = ()
    last_status = None
    def __init__(self, ip, mac=None):
        self.ip = address(ip)
        self.mac = identity(mac) if mac is not None else None
        self.seq = 0

    def http(self, path, method="GET"):
        conn = http.client.HTTPConnection(self.ip, 80, timeout=2)
        try:
            conn.request(method, path, headers={"Connection": "close"})
            res = conn.getresponse()
            check(res.status == 200, f"{method} {path} returned HTTP {res.status}.")
            check(res.length is not None and 0 < res.length <= 8192, "Invalid HTTP content length.")
            data = json.loads(res.read())
            check(isinstance(data, dict), "Bad HTTP response.")
            return data
        finally:
            conn.close()

    def arc(self, code, payload=b"", port=4440):
        ver = 0x1200 if port == 8800 else 0x2809
        self.seq = (self.seq % 65535) + 1
        packet = struct.pack(">5H", ver, 10+len(payload), self.seq, code, 0) + payload
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sock:
            sock.settimeout(1.2)
            sock.connect((self.ip, port))
            sock.send(packet)
            reply = sock.recv(2048)
        check(10 <= len(reply) <= 800, "Bad ARC packet size.")
        reply_ver = 0x2801 if code == 0x2200 else ver
        check(struct.unpack_from(">4H", reply) == (reply_ver, len(reply), self.seq, code),
              "Unexpected control reply.")
        status = word(reply, 8)
        check(status == 1 or (code in (0x2010, 0x3000) and status == 0x8112),
              f"DL32 declined operation 0x{code:04x} with 0x{status:04x}.")
        return reply

    def identify(self):
        cmc = self.arc(0x1001, bytes(10), 8800)
        check(len(cmc) == 32 and cmc[15:17] == b"\xff\xfe", "Unexpected device ID.")
        mac = (cmc[12:15] + cmc[17:20]).hex(":")
        if self.mac is not None and mac != self.mac:
            raise WrongUnit(f"Device mismatch at {self.ip}. Found {mac}.")
        self.mac = identity(mac)

    def uptime(self, state):
        if state.get("label") == LABEL:
            seconds = state.get("uptime_s")
            check(integer(seconds, range(2147483648)), "Invalid or missing uptime_s on PLL8 Up 12.")
            return seconds
        # Only the older 0.3.5.11 image needs an additional request.
        check(state.get("label") == LEGACY_LABEL, "Expected PLL8 Up 12 or PLL8 SPI 11.")
        val = self.http("/i").get("spi")
        check(isinstance(val, str) and re.fullmatch("[0-9a-f]{192}", val), "Missing SPI 11 uptime.")
        return int(val[:8], 16)

    def channels(self, tx):
        names, routes = [], []
        width, total, code = (6, 32, 0x2010) if tx else (20, 16, 0x3000)
        while len(names) < total:
            d = self.arc(code, struct.pack(">HHH", 1, len(names)+1, 0))
            n = d[11]
            end = 12 + n*width
            check(d[10] == n and 0 < n <= total-len(names) and end <= len(d), "Bad channel page.")
            for pos in range(12, end, width):
                check(word(d, pos) == len(names)+1, "Channel index mismatch.")
                names.append(text_at(d, word(d, pos+(4 if tx else 10)), end))
                if not tx:
                    pair = word(d, pos+6), word(d, pos+8)
                    routes.append([text_at(d, v, end) for v in pair] if any(pair) else None)
            check((word(d, 8) == 1) == (len(names) == total), "Incomplete channel table.")
        return names, routes

    def flows(self):
        d = self.arc(0x2200, struct.pack(">HHH", 1, 1, 0))
        groups, unicast = {}, set()
        check(len(d) >= 28 and d[10] == 8 and d[11] <= 8, "Bad transmit table.")
        for i in range(d[11]):
            pos = word(d, 12+2*i)
            check(pos >= 28, "Invalid flow offset.")
            k, kind, n = str(word(d, pos)), word(d, pos+2), word(d, pos+14)
            check(k in list("12345678") and k not in groups and k not in unicast
                  and 1 <= n <= 8 and kind in (2, 17), "Unexpected transmit slot.")
            if kind == 2:
                groups[k] = [word(d, pos+18+2*j) for j in range(n)]
            else:
                unicast.add(k)
        return groups, unicast

    def read(self):
        self.identify()
        start = boot_time()
        s = self.http("/s")
        age = self.uptime(s)
        check(s.get("locked") == 0 and age >= 3 and s.get("nets", [0])[0] in (2, 3),
              "Waiting for preamp unlock and primary network.")
        check(len(s["p48"]) == 32 and all(integer(v, (0, 1)) for v in s["p48"]), "Bad 48 V status.")
        p = {k: s[k] for k in ("rate", "ptp", "priority1", "preferred", "latency_us", "step")}
        # Priority 1 is ignored and cannot be written in the two non-bridge modes.
        if p["ptp"] in (1, 2):
            p["priority1"] = 248
        self.last_status = s
        if self.allowed:
            p["p48"] = {str(n): s["p48"][n-1] for n in self.allowed}
        p["name"] = text_at(self.arc(0x1002), 10, 10)
        p["inputs"], _ = self.channels(True)
        p["outputs"], p["routes"] = self.channels(False)
        p["groups"], uni = self.flows()
        self.identify()
        check(boot_time()-start <= 8, "Slow read. Waiting for a coherent sample.")
        return validate(p), age, any(s["p48"]), uni

    def set_rate(self, hz):
        frame = (struct.pack(">4H", 65535, 40, 1, 0) + bytes(8) + b"Audinate" +
                 struct.pack(">HHIII", 0x073e, 0x81, 100, 1, hz))
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sock:
            sock.sendto(frame, (self.ip, 8700))
        for _ in range(12):
            time.sleep(.25)
            if self.http("/s")["rate"] == hz:
                return
        raise Error("Sample rate did not change.")

    def put(self, field, val):
        state = self.http(f"/{field}/{val}", "PUT")
        check(state.get("label") in (LABEL, LEGACY_LABEL), "Unexpected response to setting change.")

    def power(self, before, target, start):
        """Only the local enrollment grants permission. A preset never can."""
        check(set(before) == set(target) == {str(n) for n in self.allowed},
              "48 V permissions changed.")
        expected = before.copy()
        for key in sorted(target, key=lambda k: (target[k], int(k))):
            if expected[key] == target[key]:
                continue
            self.identify()
            state = self.http("/s")
            check(same(start, marker(self.uptime(state))) and state.get("locked") == 0
                  and state.get("nets", [0])[0] in (2, 3) and len(state["p48"]) == 32
                  and all(integer(v, (0, 1)) for v in state["p48"])
                  and all(state["p48"][int(k)-1] == v for k, v in expected.items()),
                  "48 V state, boot or preamp lock changed. Check inputs.")
            log.info("48 V input %s -> %s", key, "on" if target[key] else "off")
            self.put(f"48v/{key}", "on?confirm=yes" if target[key] else "off")
            time.sleep(.20)
            expected[key] = target[key]
            state = self.http("/s")
            check(same(start, marker(self.uptime(state))) and state.get("locked") == 0
                  and state["p48"][int(key)-1] == target[key], "48 V command did not read back.")

    def apply(self, present, target, unicast):
        validate(target)
        self.identify()
        # Group creation can displace a unicast sender. Avoid changing that table in use.
        if present["rate"] != target["rate"] or present["groups"] != target["groups"]:
            check(not unicast, "Unicast TX in use. Stop it before changing rate or groups.")
        if present["rate"] != target["rate"]:
            self.set_rate(target["rate"])
        if present["preferred"] and (not target["preferred"] or present["ptp"] != target["ptp"]):
            self.put("preferred", 0)
        if present["ptp"] != target["ptp"]:
            self.put("ptp", target["ptp"])
        if target["ptp"] >= 3 and present["priority1"] != target["priority1"]:
            self.put("priority1", target["priority1"])
        if target["preferred"] and (not present["preferred"] or present["ptp"] != target["ptp"]):
            self.put("preferred", 1)
        if present["latency_us"] != target["latency_us"]:
            self.put("latency", target["latency_us"])
        if present["name"] != target["name"]:
            self.arc(0x1001, target["name"].encode("ascii")+b"\0")
        for key, code in (("inputs", 0x2013), ("outputs", 0x3001)):
            if present[key] != target[key]:
                self.arc(code, label_packet(target[key], key == "inputs"))
        if present["groups"] != target["groups"]:
            old, now_uni = self.flows()
            new = target["groups"]
            check(not now_uni and old == present["groups"], "TX table changed. Recheck before applying.")
            for k, chans in old.items():
                if new.get(k) != chans:
                    self.arc(0x2202, struct.pack(">3H", 1, 0, int(k)))
            for k in sorted(new, reverse=True):
                if new[k] != old.get(k):
                    chans = new[k]
                    body = struct.pack(">BBHHHIIHH", 1, 1, 14, int(k), 2, 0, 0, 0, len(chans))
                    self.arc(0x2201, body + struct.pack(f">{len(chans)}H", *chans))
        for i, step in enumerate(target["step"]):
            if present["step"][i] != step:
                self.put(f"gain/{i+1}", gain(step))
                time.sleep(.04)
        for i, route in enumerate(target["routes"]):
            if present["routes"][i] != route:
                self.arc(0x3010, route_packet(i+1, route))


def stamp():
    return datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds")


def read_file(path):
    check(path.stat().st_size <= 512*1024, "Oversized settings file.")
    return json.loads(path.read_text(encoding="utf-8"))


def write_file(path, data):
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    # Never truncate the current copy. Sync the new record and its directory.
    raw = json.dumps(data, indent=2, sort_keys=True, allow_nan=False) + "\n"
    temp = tempfile.NamedTemporaryFile(mode="w", dir=path.parent, delete=False, encoding="utf-8")
    try:
        with temp:
            temp.write(raw)
            temp.flush()
            os.fsync(temp.fileno())
        os.replace(temp.name, path)
        fd = os.open(path.parent, os.O_RDONLY)
        try:
            os.fsync(fd)
        finally:
            os.close(fd)
    finally:
        Path(temp.name).unlink(missing_ok=True)


@contextlib.contextmanager
def lock(path, wait=True):
    with open(path, "a") as f:
        try:
            fcntl.flock(f, fcntl.LOCK_EX | (0 if wait else fcntl.LOCK_NB))
        except BlockingIOError:
            raise Error("Another instance is running.") from None
        yield


def load(path):
    r = read_file(path)
    check(isinstance(r, dict) and r["format"] == 1 and r["mode"] in ("armed", "paused", "hold"),
          "Unknown record format or mode.")
    identity(r["mac"])
    address(r["ip"])
    validate(r["settings"])
    ch = r.get("phantom_channels", [])
    check(isinstance(ch, list) and all(integer(n, range(1, 33)) for n in ch)
          and ch == sorted(set(ch)) and set(r["settings"].get("p48", {})) == set(map(str, ch)),
          "48 V permissions do not match the enrolled profile.")
    check(isinstance(r["history"], list) and len(r["history"]) <= KEEP, "Invalid history.")
    for prev in r["history"]:
        validate(prev["settings"])
    return r


def history(r, p):
    if p != r["settings"]:
        r["history"] = [dict(saved=r["saved"], settings=r["settings"])] + r["history"][:KEEP-1]
        r.update(settings=p, saved=stamp())


def boot_time():
    if hasattr(time, "CLOCK_BOOTTIME"):
        return time.clock_gettime(time.CLOCK_BOOTTIME)
    return time.monotonic()


def host_boot():
    # Linux assigns an opaque ID on each host boot. No real-time clock required.
    try:
        return Path("/proc/sys/kernel/random/boot_id").read_text().strip()
    except FileNotFoundError:
        return "local"


HOST = host_boot()


def marker(age):
    return [HOST, int(boot_time())-age]


def same(a, b):
    return bool(a and b and a[0] == b[0] and abs(a[1]-b[1]) <= 4)


def compare(p, q):
    for key in sorted(p):
        if p[key] == q[key]:
            continue
        if key == "p48":
            for ch in sorted(p[key], key=int):
                old, new = p[key][ch], q[key][ch]
                if old != new:
                    yield f"p48 input {int(ch):02}   {('off','ON')[old]} -> {('off','ON')[new]}"
        elif isinstance(p[key], list):
            for i, (a, b) in enumerate(zip(p[key], q[key]), 1):
                if a != b:
                    if key == "step":
                        yield f"gain {i:02}   {gain(a)} -> {gain(b)} dB"
                    else:
                        yield f"{key} {i:02}   {a!r} -> {b!r}"
        else:
            yield f"{key}   {p[key]} -> {q[key]}"


def authorized(target, live, r):
    """Project a preset onto the current permissions. Leave unspecified channels alone."""
    validate(target)
    selected = {str(i) for i in r.get("phantom_channels", [])}
    check(selected == set(live.get("p48", {})), "Unexpected live 48 V channel set.")
    profile = dict(target)
    saved = profile.pop("p48", {})
    if selected:
        profile["p48"] = {k: saved.get(k, v) for k, v in live["p48"].items()}
    return profile


def observed(box, first=None):
    if first is None:
        first = box.read()
    start = marker(first[1])
    time.sleep(.35)
    other = box.read()
    check(same(start, marker(other[1])) and first[0] == other[0] and first[2:] == other[2:],
          "Settings changed during capture. Wait for a steady state.")
    return other


def restore(path, r, box, state, target, auto=False):
    validate(target)
    old, age, phantom, uni = observed(box, state)
    target = authorized(target, old, r)
    if target != old:
        if auto:
            check(not phantom and age <= WINDOW and old == default(box.mac, r.get("phantom_channels", [])), "Startup window closed.")
        check(not uni or (old["groups"] == target["groups"] and old["rate"] == target["rate"]),
              "Unicast TX in use. Stop it before changing rate or groups.")
        # Persist a hold before the first command. A crash, timeout or incomplete
        # verification must never teach the daemon a partially restored profile.
        previous = r["mode"]
        r["mode"] = "hold"
        write_file(path, r)
        start = marker(age)
        box.apply(old, target, uni)
        if old.get("p48") != target.get("p48"):
            # Verify the ordinary settings and the same boot before switching power.
            time.sleep(.25)
            check_live, check_age, _, _ = box.read()
            check(same(start, marker(check_age)) and check_live == dict(target, p48=old["p48"]),
                  "Pre-phantom verification failed. No 48 V commands sent.")
            box.power(old["p48"], target["p48"], start)
        time.sleep(.25)
        new, age, _, _ = box.read()
        check(same(start, marker(age)) and new == target,
              "Readback mismatch. Inspect with status. Automatic writes are on hold.")
        r["mode"] = previous
        r["recalled"] = stamp()
    if r["mode"] == "hold":
        r["mode"] = "paused"
    history(r, target)
    r["boot"] = marker(age)
    write_file(path, r)


class Watch:
    """One state machine per enrolled box. Never save a partial or unconfirmed boot."""
    def __init__(self):
        self.reset()
        self.last_message = ""
        self.next_search = 0

    def reset(self):
        self.boot = self.candidate = self.last = None
        self.ready = False
        self.waiting = None
        self.revision = None

    def note(self, name, message):
        if message != self.last_message:
            log.info("%s · %s", name, message)
            self.last_message = message

    def tick(self, path, r, box):
        name = path.stem
        rev = path.stat().st_mtime_ns
        if self.revision != rev:
            self.reset()
            self.revision = rev
        if r["mode"] != "armed":
            self.note(name, r["mode"])
            return
        live, age, phantom, uni = state = box.read()
        now = boot_time()
        mark = marker(age)
        if not same(self.boot, mark):
            self.ready = False
            self.candidate = self.waiting = None
        # A long absence breaks continuity even when the cable is reconnected.
        if self.last is not None and now-self.last > 4*POLL:
            self.ready = False
            self.candidate = self.waiting = None
        self.boot, self.last = mark, now
        want = r["settings"]
        if live == want:
            if not self.ready and not same(r["boot"], mark):
                r["boot"] = mark
                write_file(path, r)
                self.revision = path.stat().st_mtime_ns
            self.ready = True
            self.candidate = self.waiting = None
            self.note(name, "monitoring")
            return
        fresh = live == default(r["mac"], r.get("phantom_channels", []))
        if fresh and age <= WINDOW and not phantom and not same(r["boot"], mark) and not self.ready:
            if self.waiting is None:
                self.waiting = now
                self.note(name, "startup defaults detected, confirming")
                return
            if now-self.waiting < POLL-0.5:
                return
            restore(path, r, box, state, want, auto=True)
            self.reset()
            self.note(name, "startup restore verified")
            return
        self.waiting = None
        if not self.ready and age <= WINDOW and not same(r["boot"], mark):
            # Once we see a manual edit or live phantom on a new boot, close
            # the automatic recall window for this boot, even across restarts.
            r["boot"] = mark
            write_file(path, r)
            self.revision = path.stat().st_mtime_ns
        # Switching off the only powered input must clear its saved ON state,
        # even if every other control already has its factory value.
        power_only_off = fresh and "p48" in want and dict(want, p48=live["p48"]) == live
        if not self.ready or (fresh and not power_only_off):
            self.candidate = None
            self.note(name, "different settings, no automatic action. Use status, save or restore.")
            return
        if live != self.candidate:
            self.candidate = live
            self.since = now
            self.note(name, "change detected")
        elif now-self.since >= STABLE:
            history(r, live)
            r["boot"] = mark
            write_file(path, r)
            self.revision = path.stat().st_mtime_ns
            self.candidate = None
            self.note(name, "saved stable settings")

    def poll(self, path):
        try:
            # Same lock order as add/move, so a rediscovered IP cannot
            # become a second enrollment while we are checking it.
            with lock(path.parent / "enroll.lock"), lock(path.with_suffix(".lock")):
                r = load(path)
                box = enrolled(r)
                try:
                    self.tick(path, r, box)
                except (OSError, http.client.HTTPException, WrongUnit):
                    # Only before any write, never retry a failed restore.
                    if r["mode"] != "armed" or boot_time() < self.next_search:
                        raise
                    self.next_search = boot_time() + 15
                    old_ip = r["ip"]
                    new_ip = rediscover(path, r)
                    r["ip"] = new_ip
                    write_file(path, r)
                    self.reset()
                    self.note(path.stem, f"verified primary address {old_ip} -> {new_ip}")
        except Exception as exc:
            self.candidate = self.waiting = None
            self.note(path.stem, f"check failed · {exc}")


def enrolled(r):
    box = Box(r["ip"], r["mac"])
    box.allowed = tuple(r.get("phantom_channels", []))
    return box


def advertised_id(mac):
    raw = identity(mac).replace(":", "")
    return b"\x13id=" + (raw[:6]+"fffe"+raw[6:]).encode("ascii")


def discover(ip, mac):
    """Short mDNS CMC browse on the route to the previous primary. No address sweep."""
    group = "224.0.0.251"
    service = b"\x0d_netaudio-cmc\x04_udp\x05local\0"
    query = struct.pack(">6H", 0, 0, 1, 0, 0, 0) + service + struct.pack(">HH", 12, 1)
    token = advertised_id(mac)
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as route:
        route.connect((ip, 5353))
        local = socket.inet_aton(route.getsockname()[0])
    candidates = set()
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sock:
        sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        sock.bind(("", 5353))
        sock.setsockopt(socket.IPPROTO_IP, socket.IP_ADD_MEMBERSHIP, socket.inet_aton(group)+local)
        sock.setsockopt(socket.IPPROTO_IP, socket.IP_MULTICAST_IF, local)
        sock.setsockopt(socket.IPPROTO_IP, socket.IP_MULTICAST_TTL, 255)
        for _ in range(2):
            sock.sendto(query, (group, 5353))
            end = time.monotonic()+.70
            while time.monotonic() < end:
                sock.settimeout(max(.001, end-time.monotonic()))
                try:
                    data, (sender, port) = sock.recvfrom(2048)
                except socket.timeout:
                    break
                if (port == 5353 and len(data) >= 12 and data[2] & 128 and
                        token in data.lower() and service in data.lower() and
                        not ipaddress.IPv4Address(sender).is_loopback):
                    candidates.add(address(sender))
    return candidates


def rediscover(path, r):
    candidates = discover(r["ip"], r["mac"])
    check(len(candidates) == 1, "No unique matching mDNS identity. Check primary LAN and unit ID.")
    ip = candidates.pop()
    check(ip != r["ip"], "Primary IP unchanged. Retrying normal polling.")
    for other in path.parent.glob("*.json"):
        if other != path:
            saved = load(other)
            check(saved["ip"] != ip and saved["mac"] != r["mac"], "Duplicate enrollment.")
    box = enrolled(dict(r, ip=ip))
    # The CMC service also exists on B. Only primary addresses qualify.
    box.identify()
    check(box.http("/d").get("ip") == list(socket.inet_aton(ip)), "Not the primary address.")
    observed(box)
    return ip


def route_status(box, live):
    s = getattr(box, "last_status", None) or {}
    if not all(isinstance(s.get(k), list) and len(s[k]) == 16 for k in ("state", "ways")):
        return
    active = sum(1 for i, route in enumerate(live["routes"]) if route and s["state"][i] == 3)
    total = sum(bool(route) for route in live["routes"])
    print(f"RX {active}/{total} configured outputs playing")
    for i, route in enumerate(live["routes"]):
        if not route:
            continue
        state, mask = s["state"][i], s["ways"][i]
        desc = {0:"idle", 1:"not found", 2:"requesting", 3:"playing", 4:"refused"}.get(state, "unknown")
        path = {1:"A", 2:"B", 3:"A+B"}.get(mask, "-")
        delay = ""
        if state == 3 and s.get("rx_samples") and s.get("rate"):
            delay = f"  {1000*s['rx_samples'][i]/s['rate']:.3f} ms"
            if s.get("rx_fpp"):
                delay += f" / {s['rx_fpp'][i]} FPP"
        print(f"  {i+1:02}  {'@'.join(route)}  {desc}  {path}{delay}")


def daemon(root):
    workers = {}
    stop = False

    def end(*args):
        nonlocal stop
        stop = True

    signal.signal(signal.SIGTERM, end)
    signal.signal(signal.SIGINT, end)
    with lock(root / "daemon.lock", False):
        log.info("DL32 companion %s running, data in %s", VERSION, root)
        while not stop:
            start = boot_time()
            paths = sorted(root.glob("*.json"))
            for path in paths:
                if stop:
                    break
                if path not in workers:
                    workers[path] = Watch()
                workers[path].poll(path)
            while not stop and boot_time()-start < POLL:
                time.sleep(.25)
        log.info("Stopped")


def parser():
    p = argparse.ArgumentParser(prog="dl32ctl", description=__doc__)
    p.add_argument("--version", action="version", version=VERSION)
    p.add_argument("--dir", type=Path, default=BASE, help="settings directory (default /var/lib/dl32)")
    sub = p.add_subparsers(dest="command", required=True)
    for cmd, desc in [
        ("add", "enroll an address and capture a baseline, initially paused"),
        ("list", "list saved boxes and modes"),
        ("status", "compare live settings to the saved profile"),
        ("show", "print the saved settings as JSON"),
        ("save", "use the current live settings as the startup profile"),
        ("snapshot", "save the live settings under a separate preset name"),
        ("history", "list earlier versions and named presets"),
        ("restore", "preview a recall, or write and verify with --apply"),
        ("phantom", "opt in to 48 V recall for specific inputs, or disable it"),
        ("arm", "enable autosave and guarded startup recall"),
        ("pause", "pause automatic actions"),
        ("move", "change a box address after checking its MAC"),
        ("run", "run in the foreground until stopped")]:
        sp = sub.add_parser(cmd, help=desc, description=desc)
        if cmd not in ("run", "list"):
            sp.add_argument("name", help="local name of the box")
        if cmd in ("add", "move"):
            sp.add_argument("ip", help="primary IPv4 address")
        if cmd == "phantom":
            sp.add_argument("channels", help="comma-separated input numbers (1–32), or off")
            sp.add_argument("--confirm", action="store_true", help="authorize future 48 V changes on these inputs")
        if cmd == "snapshot":
            sp.add_argument("preset")
        if cmd == "restore":
            src = sp.add_mutually_exclusive_group()
            src.add_argument("--preset")
            src.add_argument("--previous", type=int, help="history number, 1 is most recent")
            sp.add_argument("--apply", action="store_true", help="write to the box and verify")
    return p


def summary(name, r):
    chans = ",".join(map(str, r.get("phantom_channels", []))) or "disabled"
    print(f"{name}  Dante {r['settings']['name']}  {r['ip']}  {r['mac']}  {r['mode']}  "
          f"saved {r['saved']}  recalled {r.get('recalled', 'never')}  48 V recall {chans}")


def command(a):
    root = a.dir
    cmd = a.command
    if root == BASE and os.geteuid() == 0:
        user = pwd.getpwnam("dl32cfg")
        os.setgroups([])
        os.setgid(user.pw_gid)
        os.setuid(user.pw_uid)
    root.mkdir(parents=True, mode=0o700, exist_ok=True)
    if cmd == "run":
        daemon(root)
        return
    if cmd == "list":
        for f in sorted(root.glob("*.json")):
            summary(f.stem, load(f))
        return
    name = alias(a.name)
    path = root / (name + ".json")
    presets = root / "presets" / name
    with contextlib.ExitStack() as locks:
        if cmd in ("add", "move"):
            locks.enter_context(lock(root / "enroll.lock"))
        locks.enter_context(lock(path.with_suffix(".lock")))
        if cmd == "add":
            check(not path.exists(), "Name already enrolled.")
            box = Box(a.ip)
            p, age, _, _ = observed(box)
            for f in root.glob("*.json"):
                existing = load(f)
                check(existing["mac"] != box.mac and existing["ip"] != box.ip,
                      "Box already enrolled. Use move for an address change.")
            r = dict(format=1, ip=box.ip, mac=box.mac, saved=stamp(), settings=p,
                     history=[], mode="paused", boot=marker(age))
            write_file(path, r)
            summary(name, r)
            return
        check(path.exists(), "Unknown box. Use add first.")
        r = load(path)
        box = enrolled(r)
        if cmd == "phantom":
            target = dict(r["settings"])
            target.pop("p48", None)
            ch = []
            if a.channels != "off":
                check(r["mode"] != "hold" and a.confirm,
                      "Check each connected device supports phantom power, mute downstream, then add --confirm.")
                check(re.fullmatch(r"[1-9][0-9]?(,[1-9][0-9]?)*", a.channels), "Use input numbers or off.")
                ch = sorted(set(map(int, a.channels.split(","))))
                check(ch[-1] <= 32, "Use inputs 1 through 32.")
                box.allowed = tuple(ch)
                live, _, _, _ = observed(box)
                target["p48"] = live["p48"]
            r["phantom_channels"] = ch
            history(r, validate(target))
            write_file(path, r)
            print("Saved recall permissions. No live inputs changed.")
            if ch:
                active = [str(n) for n in ch if target["p48"][str(n)]]
                print("Saved 48 V on inputs " + (", ".join(active) or "none"))
        elif cmd in ("arm", "pause"):
            check(cmd != "arm" or r["mode"] != "hold", "Incomplete recall. Verify with restore --apply or save.")
            if cmd == "pause" and r["mode"] == "hold":
                summary(name, r)
                return
            r["mode"] = "armed" if cmd == "arm" else "paused"
            write_file(path, r)
        elif cmd == "move":
            for f in root.glob("*.json"):
                check(f == path or load(f)["ip"] != a.ip, "Address already enrolled.")
            Box(a.ip, r["mac"]).read()
            r["ip"] = a.ip
            write_file(path, r)
        elif cmd == "show":
            print(json.dumps(r["settings"], indent=2))
            return
        elif cmd == "history":
            for n, item in enumerate(r["history"], 1):
                print(f"{n:2}  {item['saved']}")
            for f in sorted(presets.glob("*.json")):
                print(f"preset  {f.stem}  {read_file(f)['saved']}")
            return
        elif cmd in ("save", "snapshot"):
            p, age, _, _ = observed(box)
            if cmd == "snapshot":
                f = presets / (alias(a.preset)+".json")
                check(not f.exists(), "Preset already exists. Choose another name.")
                write_file(f, dict(mac=r["mac"], saved=stamp(), settings=p))
                print(f"Created preset {a.preset}")
                return
            history(r, p)
            r["saved"] = stamp()
            r["boot"] = marker(age)
            if r["mode"] == "hold":
                r["mode"] = "paused"
            write_file(path, r)
        else:
            summary(name, r)
            target = r["settings"]
            if cmd == "restore" and a.preset is not None:
                item = read_file(presets / (alias(a.preset)+".json"))
                check(item["mac"] == r["mac"], "Preset belongs to another box.")
                target = validate(item["settings"])
            if cmd == "restore" and a.previous is not None:
                check(1 <= a.previous <= len(r["history"]), "Unknown history number.")
                target = r["history"][a.previous-1]["settings"]
            live, age, phantom, uni = state = box.read()
            print(f"{live['name']}  {age}s up  {live['rate']} Hz  RX minimum {live['latency_us']} µs  "
                  f"{len(live['groups'])} multicast  {len(uni)} unicast  48 V {'in use' if phantom else 'off'}")
            route_status(box, live)
            target = authorized(target, live, r)
            diff = list(compare(live, target))
            print("Live -> requested" if diff else "Settings match.")
            for change in diff:
                print("  " + change)
            if cmd == "restore":
                if a.apply:
                    restore(path, r, box, state, target)
                    print("Verified. Mode " + r["mode"] + ".")
                else:
                    print("Preview only. Add --apply for a recall.")
            return
        summary(name, r)


def main():
    os.umask(0o077)
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    try:
        command(parser().parse_args())
    except (Error, OSError, ValueError, TypeError, KeyError, IndexError, http.client.HTTPException) as exc:
        print(f"dl32ctl: {exc}", file=sys.stderr)
        return 1
    except KeyboardInterrupt:
        return 130
    return 0


if __name__ == "__main__":
    sys.exit(main())
