"""Inspect device multicast reports captured in the leader_board test."""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[2]))
import dl32_link_check as check
from collections import Counter
states=[]
seen=Counter()
for line in (Path(sys.argv[1])/'wire.txt').read_text().splitlines():
    ts,direction,h=line.split()
    if direction!='<':continue
    f=bytes.fromhex(h)
    if f[12:14]!=b'\x08\0' or f[23]!=17 or int.from_bytes(f[36:38],'big')!=8702:continue
    d=f[42:14+int.from_bytes(f[16:18],'big')]
    ident=f[6:9]+b'\xff\xfe'+f[9:12]
    report=check.decode(d,ident)
    if not report:continue
    seen[report]+=1
    kind,values=report
    if kind=='clock':
        assert values[0]==2 and values[1] and values[3:5]==(0,1) and values[6]==1
        assert d[39]==254 and d[143]==2 and d[159]==3
        if not states or states[-1]!=values[5]:states.append(values[5])
    else:
        assert values[:3]==(2,0,1) and d[39]==100
assert {k for k,_ in seen}=={'clock','interfaces'} and states==[0,1,0,1,0]
print('PASS A-only board reports, B down, word clock none, PTPv1 stratum 254, preference status sequence',states)
