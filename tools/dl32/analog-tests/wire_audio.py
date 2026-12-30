"""Independently inspect the simulated DL32's multicast samples across failover."""
from pathlib import Path
from collections import defaultdict
import sys, struct, json
p=Path(sys.argv[1])
web=defaultdict(bytes)
data=[]
endpoints={}
for line in (p/'wire.txt').read_text().splitlines():
    ts,direction,h=line.split()
    if direction!='<':continue
    f=bytes.fromhex(h)
    if f[12:14]!=b'\x08\0':continue
    dst=int.from_bytes(f[36:38],'big')
    stop=14+int.from_bytes(f[16:18],'big')
    if f[23]==6 and 1201<=dst<=1204:
        payload=f[34+(f[46]>>4)*4:stop]
        if payload:
            web[dst]+=payload
            endpoints[dst]=int(ts)
    if f[23]==17 and dst==4321:
        data.append((int(ts),f[30:34],f[42:stop]))
states=[json.loads(web[k].split(b'\r\n\r\n',1)[1]) for k in (1202,1203,1204)]
a,b,c=states
assert a['ptp']==4
ref=a['refsrc']
assert ref in (1,2)
assert [(s['refsrc'],s['clock'],s['hold']) for s in states]==[(ref,1,0),(0,3,1),(ref,1,0)]
assert b['v1tx']==b['v2tx']==1
assert a['v%dtx'%(3-ref)] and c['v%dtx'%(3-ref)]
start,end=endpoints[1202]-10000000,endpoints[1204]
seen={}
prev={}
counts=defaultdict(int)
channels=set()
for at,group,payload in data:
    if not start<=at<=end:continue
    assert len(payload)==393 and payload[0]==2
    sec,pos=struct.unpack_from('>II',payload,1)
    assert 0<=pos<48000
    ts=sec*48000+pos
    assert -20000 < at+1700000000*10**9-ts*10**9//48000 < 1500000
    if group in seen:
        assert ts==seen[group]+16, (group,ts,seen[group])
    seen[group]=ts
    for j in range(9,393,24):
        samples=[int.from_bytes(payload[k:k+3],'big') for k in range(j,j+24,3)]
        first=samples[0]>>19
        count=samples[0]&0x7ffff
        assert first in (0,8,16,24)
        channels.add(first)
        assert samples==[((first+q)<<19)|count for q in range(8)]
        if group in prev:
            assert (first,count)==(prev[group][0],prev[group][1]+1)
        prev[group]=(first,count)
    counts[group]+=1
assert len(counts)==len(channels)==4 and min(counts.values())>700
print('PASS independent v%d input check, 32 channels, %.2f ms, %d packets, %d contiguous 24-bit sample values, no skips, repeats or changes of channel'%
      (ref,(end-start)/1e6,sum(counts.values()),128*sum(counts.values())))
