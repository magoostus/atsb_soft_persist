#!/usr/bin/env python3
"""Read a DL32's ATSB AoIP status. Use python3 dl32_status.py or pass the box's IPv4 address.
Use --adc <IPv4 address> for only the 0.3.5.13 through 0.3.5.15 ADC monitor (GET /e).
Reads the same three status pages as the web UI. No settings changes, no discovery,
no files saved. Device names, addresses and subscription labels are omitted.
"""
import http.client
import ipaddress
import json
import sys
import time


def get(ip, page):
    conn = http.client.HTTPConnection(ip, 80, timeout=4)
    try:
        conn.request("GET", "/" + page, headers={"Connection": "close"})
        response = conn.getresponse()
        if response.status != 200:
            raise ValueError("HTTP %d on /%s" % (response.status, page))
        data = json.loads(response.read(32768))
        if not isinstance(data, dict):
            raise ValueError("Unexpected status page")
        return data
    finally:
        conn.close()


def summary(s, d):
    def peak(side):
        vals = s[side]
        if max(vals) <= -94:
            return "all at meter floor"
        return "ch %d at %d dBFS" % (vals.index(max(vals)) + 1, max(vals))

    def active(field):
        return [i + 1 for i, x in enumerate(s[field]) if x]

    clocks = {0: "searching", 1: "follower locked", 2: "follower unlocked", 3: "leader"}
    print("Rate %d Hz | network %s | PLL %d Hz | cells %s | ADC errors %d" %
          (s["rate"], clocks.get(s["clock"], "?"), d["pll"], d["cell"], d["adc"]))
    roles = ["unknown","PTPv1","PTPv2 follower","bridge, v1 first","bridge, v2 first"]
    print("Mode", roles[s["ptp"]], "| PTPv2 Priority 1", s["priority1"])
    print("Preferred Leader", "on" if s["preferred"] else "off")
    if "ptpc" in s:
        counts, rx = s["ptpc"], s["rxmon"]
        if not all(isinstance(x, list) and len(x) == n and
                   all(type(i) is int and 0 <= i <= 65535 for i in x)
                   for x, n in ((counts, 8), (rx, 4))):
            raise ValueError("Invalid diagnostic counters")
        print("Delay requests / matched replies since boot (wrap 65536)")
        for i, proto in enumerate(("PTPv1 A", "PTPv1 B", "PTPv2 A", "PTPv2 B")):
            print("  %s  %d / %d" % (proto, counts[2*i], counts[2*i+1]))
        print("Keepalive A+B", "on" if s["dual"] else "off")
        print("RX no slot %d | sender refused %d | B restart requests %d | flow rebuilds %d" % tuple(rx))
    if s["ptp"] in (3,4):
        port = ["none","A","B","A+B"]
        ref = ["local" if s["clock"] == 3 else "searching", "PTPv1", "PTPv2"][s["refsrc"]]
        print("Reference %s | upstream %s | holdover %s | trim %+.3f ppm" %
              (ref,port[s["uplink"]],"active" if s["hold"] else "off",d.get("drift",0)/1000))
        print("Leading PTPv1 on %s | leading PTPv2 on %s" % (port[s["v1tx"]],port[s["v2tx"]]))
        if s["split"]:
            print("Another domain is occupied. Check common time before sending audio.")
        if any(s["gm"]):
            print("External v2 grandmaster seen",bytes(s["gm"]).hex())
        if "leader" in d and s["clock"]:
            print("Reference MAC",bytes(d["leader"]).hex(":"))
    if s["ptp"] == 2:
        print("Domain 0 / external follower | Grandmaster", bytes(s["gm"]).hex() if any(s["gm"]) else "waiting")
    if "latency_us" in s and s.get("rate"):
        print("RX minimum %g ms | reserve %s | worst %s" %
              (s["latency_us"]/1000, d.get("reserve","?"), d.get("worst","?")))
        offsets = s["rx_samples"]
        if len(offsets) != 16:
            raise ValueError("Expected 16 RX offsets")
        for base in range(0, 16, 4):
            print(" | ".join("Out %02d %s" % (i + 1, "%.3f ms (%d samples)" %
                  (offsets[i]*1000/s["rate"], offsets[i]) if offsets[i] else "inactive")
                  for i in range(base, base+4)))
    print("In %s | out %s" % (peak("in"), peak("out")))
    print("Preamp lock %s | phantom commanded on %s | networks %s" %
          (s["locked"], active("p48"), s["nets"]))
    print("Output states %s | received via %s" % (s["state"], s["ways"]))
    print(" ".join("%s=%s" % (k, values[k]) for values, keys in
                   [(d, ("tx","rx","lost","early","crc","lostb","crcb")),
                    (s, ("damaged","gaps"))] for k in keys if k in values))


def flows(e, rate):
    bps = [0.0, 0.0]
    print("\nTransmit flows by ID")
    groups = set()
    active = []
    for i, (n, m, p) in enumerate(zip(e["slots"], e["size"], e["ways"])):
        if not n:
            continue
        address = tuple(e["to"][4*i:4*i+4])
        kind = "multicast" if len(address) == 4 and 224 <= address[0] <= 239 else "unicast"
        print("  %d | %s | %d ch | %d samples per packet | port %s" %
              (i+1, kind, n, m, {0:"inactive",1:"A",2:"B",3:"A+B"}.get(p, "?")))
        active.append(i+1)
        if m and rate:
            for k in (0,1):
                if p & (1<<k):
                    bps[k] += (75+3*n*m)*8*rate/m
        if address[:2] == (239,255) and n == 8 and m == 16 and p in (1,2,3):
            groups.add(address)
    print("TX slots %d of 48 | flows %d of 8 | estimated audio Mb/s A %.3f, B %.3f" %
          (sum(e["slots"]),len(active),bps[0]/1e6,bps[1]/1e6))
    if all(j in active for j in (5,6,7,8)) and len(groups) == 4 and all(
           e["to"][4*i:4*i+2] == [239,255] and e["slots"][i] == 8 and e["size"][i] == 16 and e["ways"][i]
           for i in range(4,8)):
        print("Four active 8-channel multicast groups match the startup sizes and IDs.")
        print("Check the channel assignments in Dante Controller.")
    else:
        print("Flow sizes, destinations or port states differ from the startup layout.")


def adc_summary(e):
    a = e.get("adc13")
    if not isinstance(a, list) or len(a) != 24 or any(type(x) is not int or not 0 <= x <= 65535 for x in a):
        raise ValueError("ADC diagnostics unavailable. Expected 0.3.5.13 through 0.3.5.15.")
    flags = a[0]
    def when(x):
        return "never" if x == 65535 else "65534+" if x == 65534 else str(x)

    req = e.get("req_ms")
    if req is not None and (type(req) is not int or not 0 <= req <= 65535):
        raise ValueError("Invalid MCU request timestamp")
    print("\nDL32 B PLL8 ADC 0.3.5.%d | ms from FPGA startup" % (15 if e.get("v") == 15 else 14 if req is not None else 13))
    if req is not None:
        if a[2] == 65535:
            delta = "held" if flags & 8192 else "waiting for request"
        elif a[2] == 65534 or req >= 65534 or req > a[2]:
            delta = "unavailable"
        else:
            delta = "%d ms" % (a[2] - req)
        print("MCU request %s | actual release %s | request delay %s | startup guard 20 ms" %
              (when(req), when(a[2]), delta))
    print("First PLL speed %s | ADC released %s%s | RUN %s | first frame %s" %
          (when(a[1]), when(a[2]), " (before PLL speed)" if flags & 4096 else "", when(a[3]), when(a[4])))
    print("Now | PLL %s | ADC %s | RUN %s | releases %d | PLL speed drops %d" %
          ("in range" if flags & 512 else "waiting", "released" if flags & 1024 else "reset",
           "yes" if flags & 2048 else "no", a[6], a[7]))
    print("Previous 128 ms window | %s | first times are for edge / nonzero frame / 8th consecutive nonzero frame" %
          ("%d frames" % a[5] if flags & 256 else "pending"))
    for i in range(4):
        edge = bool(flags & (1 << i))
        count = a[16+i]
        if not flags & 1024:
            status = "reset"
        elif not flags & 256:
            status = "waiting"
        elif not a[5]:
            status = "no frames"
        elif count:
            status = "active" if edge else "static nonzero data"
        else:
            status = "edges but capture zero" if edge else "no edges, all zero"
        print("Inputs %02d-%02d | %-22s | %s | %s ms" %
              (1+i*8, 8+i*8, status, "%d/%d nonzero" % (count, a[5]) if flags & 256 else "pending",
               " / ".join(when(a[j+i]) for j in (8, 12, 20))))


def adc_only(ip):
    print("Read-only ADC check | 3 snapshots | no audio or settings collected")
    for i in range(3):
        adc_summary(get(ip, "e"))
        if i != 2:
            time.sleep(0.55)


def run(ip):
    print("DL32 AoIP status | 4 snapshots | packet and ADC counters wrap at 65536")
    start = time.monotonic()
    for i in range(4):
        s = get(ip, "s")
        d = get(ip, "d")
        print("\n+%.1fs" % (time.monotonic() - start))
        if s.get("label") != "PLL8 Up 12":
            raise ValueError("This utility expects 0.3.5.12 through 0.3.5.15")
        if not i:
            print("AoIP version", str(d.get("version", "?"))[:32].encode('unicode_escape').decode())
            print("Web label", str(s.get("label", "?"))[:40].encode('unicode_escape').decode())
            if "step" in s:
                print("Requested preamp gain, dB", [(value - 1) * 2.5 for value in s["step"]])
            print("Output references, dBu", s.get("ref", []))
        print("Uptime in seconds", s["uptime_s"])
        summary(s, d)
        if i < 3:
            time.sleep(1.35)
    e = get(ip, "e")
    if "adc13" in e:
        adc_summary(e)
    flows(e,s["rate"])
    print("Output state 3 means playing.")


if __name__ == "__main__":
    try:
        adc = sys.argv[1:2] == ["--adc"]
        pos = 2 if adc else 1
        target = sys.argv[pos] if len(sys.argv) > pos else input("DL32 IPv4 address (numbers only) > ")
        (adc_only if adc else run)(str(ipaddress.IPv4Address(target.strip())))
    except (OSError, ValueError, KeyError, IndexError, TypeError, http.client.HTTPException) as error:
        sys.exit("Could not read ATSB AoIP status. Check the DL32 web page and address. " + str(error))
