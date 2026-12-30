"""Measure the simulated DAC stream against PTP timestamps after latency.py."""
from pathlib import Path
from bisect import bisect
import sys
p=Path(sys.argv[1])
clock=[]; sync={}; starts=[]
for line in (p/'wire.txt').read_text().splitlines():
    at,way,hex_=line.split()
    if way!='<': continue
    at=int(at)
    b=bytes.fromhex(hex_)
    if b[12:14]!=b'\x08\x00' or b[23]!=17:continue
    port=int.from_bytes(b[36:38],'big')
    data=b[42:]
    if port==319 and data[32]==0:sync[data[30:32]]=at
    if port==320 and data[32]==2 and data[42:44] in sync:
        clock.append((sync[data[42:44]],int.from_bytes(data[44:48],'big')*10**9+int.from_bytes(data[48:52],'big')))
    if port==4455 and data[6:8]==b'\x01\x00':
        ch=int.from_bytes(data[22:24],'big')
        k=26+2*ch
        more=int.from_bytes(data[k:k+2],'big')
        n=int.from_bytes(data[more+4:more+6],'big')
        if not starts or starts[-1][1]!=n: starts.append((at,n))
rows=[list(map(int,line.split())) for line in (p/'dac.txt').read_text().splitlines()]
print('Observed unicast requests',starts)
assert [n for _,n in starts]==[4,8,16]
for (start,n),end,lat in zip(starts,[at for at,_ in starts[1:]]+[rows[-1][-1]+1],[12,24,48]):
    run=[];best=[];last=None
    for r in rows:
        t=r[-1]
        if not start<=t<end:continue
        base,ts=clock[bisect(clock,(t,10**20))-1]
        date=r[1]&0xfffff
        delay=(ts+t-base)*48000/10**9-date
        # Four selected channels at full level, all remaining channels silent.
        correct=all(r[o]==(date+(1<<20) if o in (1,16) else date+(2<<20) if o in (8,9) else 0) for o in range(1,17))
        if last is not None and date!=last+1:run=[]
        if correct and lat-1<=delay<=lat+4:
            run.append(delay)
            if len(run)>len(best):best=run
        else:run=[]
        last=date
    assert len(best)>=48,(n,len(best))
    print('%d FPP: longest continuous full-level run %d frames, offset %.3f-%.3f samples (%.1f-%.1f us) at the model DAC'%(n,len(best),min(best),max(best),min(best)/.048,max(best)/.048))
