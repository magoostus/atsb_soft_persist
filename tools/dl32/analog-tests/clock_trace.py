"""Decode the four clock entries and verify both bridge transitions in simulated reports."""
import sys
from pathlib import Path
from collections import Counter
folder=Path(sys.argv[1])
upstream=int(sys.argv[2])
gm=bytes.fromhex('001dc1fffe000057')
rows=[]
for line in (folder/'wire.txt').read_text().splitlines():
    ts,io,h=line.split()
    if io!='<': continue
    f=bytes.fromhex(h)
    if f[12:14]!=b'\x08\0' or f[23]!=17 or int.from_bytes(f[36:38],'big')!=8702: continue
    p=f[42:14+int.from_bytes(f[16:18],'big')]
    if p[26:28]!=b'\x00\x20':continue
    assert len(p)==268 and int.from_bytes(p[24:26],'big')==0x0739
    assert p[38]==0 and p[89]==0 and p[90]&8 and p[111]==1
    assert p[247:250]==bytes([248]*3) and p[204:212]==p[8:16]
    assert p[252:]==bytes.fromhex('00010000000100010001000000010001')
    for n in range(4):
        start=132+n*16
        assert p[start+3:start+7]==bytes([n+1,1+n//2,2,1])
        assert p[start+1]==(n%2)*2
        if n%2:assert p[start+13]==3
    pair=(p[145],p[177])
    if pair[1] in (6,9):
        expected=p[8:16] if pair[1]==6 else gm
        assert p[199]==7 and p[212:220]==p[220:228]==expected
    if not rows or pair!=rows[-1]: rows.append(pair)
active=(9,6) if upstream==1 else (6,9)
assert active in rows and (6,6) in rows,rows
assert rows.index(active)<rows.index((6,6)) and rows[-1]==active,rows
print('PASS PTPv%d upstream, v1/v2 clock states'%upstream,rows,'with B down, domain, priorities and GM identity')
