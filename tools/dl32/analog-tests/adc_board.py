# Copyright (c) 2026 ATSB contributors
"""Offline Verilator fault injection. Run from boxes/behringer-sd16/aoip.
Arguments are the locked bench directory, a new run directory and lane 0..3."""
from pathlib import Path
import shutil
import sys
sys.path[:0] = ['sim', 'tests']
from controller import MS, wait, put
from cosim import Browser, Sim
from peers import Peers

bench, folder = map(Path, sys.argv[1:3])
lane = int(sys.argv[3])
assert 0 <= lane < 4
mask = 1 << lane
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
    print('Lane',lane,'/e',a,flush=True)
    assert code == 200 and len(a)==24 and a[0] & 4095 == (4095 ^ (mask * 17)), a
    assert 6100 <= a[5] <= 6180 and a[6] >= 1, a
    for i in range(4):
        assert a[16+i] == (0 if i == lane else a[5])
        for start in [8,12,20]:
            assert (a[start+i]==65535) == (lane==i)
        packets = [p for at,p,h in net.bundle if int.from_bytes(h[34:36],'big') == 14855-i]
        assert len(packets)>400 and all(bool(any(p[9:]))==(i!=lane) for p in packets)
        print('PASS',len(packets),'packets for bank',i,'zero' if lane==i else 'active')
finally:
    sim.end()
