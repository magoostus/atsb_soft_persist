# Copyright (c) 2026 ATSB contributors
"""Offline Verilator fault injection. Run from boxes/behringer-sd16/aoip.
Arguments are the locked bench directory, a new run directory and lane 0..3 or pair (both 0 and 1)."""
from pathlib import Path
import shutil
import sys
sys.path[:0] = ['sim', 'tests']
from controller import MS, wait, put
from cosim import Browser, Sim
from peers import Peers

bench, folder = map(Path, sys.argv[1:3])
lane = sys.argv[3]
assert lane in ("0","1","2","3","pair")
mask = 3 if lane == "pair" else 1 << int(lane)
folder.mkdir(parents=True)
for name in ('*.hex', 'fw.bin', 'fw.elf', 'build.h'):
    for f in bench.glob(name):
        shutil.copy(f, folder)
shutil.copy(bench/'tb.vvp',folder/'tb.vvp')
import cosim
from unittest.mock import patch
spawn = cosim.subprocess.Popen
def fault(args, **kwargs):
    return spawn([*args, '+quiet_adc=%x' % mask], **kwargs)
with patch.object(cosim.subprocess, 'Popen', fault):
    sim = Sim(folder)
net, web = Peers(sim), Browser(sim)
try:
    wait(sim, 'lease', lambda: net.leased, 15*MS)
    sim.until(265*MS)
    code, result = put(web, b'GET /e', 1181)
    a = result['adc13']
    print('Lane',lane,'request',result['req_ms'],'/e',a,flush=True)
    assert 0 <= result['req_ms'] <= a[1] and 20 <= a[2]-a[1] <= 21 and a[0] & 12288 == 8192
    assert code == 200 and len(a)==24 and a[0] & 4095 == (4095 ^ (mask * 17)), a
    assert 6100 <= a[5] <= 6180 and a[6] >= 1, a
    for i in range(4):
        assert a[16+i] == (0 if mask & (1 << i) else a[5])
        for start in [8,12,20]:
            assert (a[start+i]==65535) == bool(mask & (1 << i))
        packets = [p for at,p,h in net.bundle if int.from_bytes(h[34:36],'big') == 14855-i]
        assert len(packets)>400 and all(bool(any(p[9:]))==(not mask & (1 << i)) for p in packets)
        print('PASS',len(packets),'packets for bank',i,'zero' if mask & (1 << i) else 'active')
finally:
    sim.end()
