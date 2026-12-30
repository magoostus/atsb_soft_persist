"""Validate both port descriptions through disconnection, requalification and isolation."""
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[2]))
from dl32_link_check import decode
seen=set()
for row in Path(sys.argv[1]).read_text().splitlines():
    fields,h=row.split('data=')
    fields=dict(item.split('=') for item in fields.split())
    ms,via=int(fields['time']),int(fields['via'])
    a,b=ms!=13600,ms in (3500,7100,12800,13600)
    p=bytes.fromhex(h)
    assert len(p)==int.from_bytes(p[2:4],'big')
    assert int(fields['used'])==b
    if ms==3500: assert fields['advertised']=='0'
    if ms==15100: assert fields['status']=='4'
    assert (a,b)[via]
    kind,values=decode(p,bytes.fromhex('02533dfffea00bff'))
    if p[27]==17:
        assert kind=='interfaces' and values[:3]==(2,100*b,1)
        assert len(p)==148 and p[33]==2 and p[39]==100*a and p[41]==1
        assert p[97]==3 and p[42:48]!=p[70:76]
        if b: assert p[76:80]==bytes((172,31,2,5))
    else:
        assert p[27]==32 and len(p)==268 and kind=='clock'
        assert values==(2,not b,9 if b else 3,0,1,0,1,7 if a else 3,7 if b else 3,248,0)
        assert p[133]==(0 if a else 2) and p[73]==(9 if a else 3)
        assert p[143]==2 and p[159]==3 and p[-8:]==bytes.fromhex('0001000000010001')
    seen.add((ms,via,p[27]))
assert seen=={(t,port,k) for t in (3500,7100,8200,9400,12800,13600,15100)
              for port in ([0,1] if t in (3500,7100,12800) else [1] if t==13600 else [0]) for k in (17,32)}
print('PASS',len(seen),'interface and clock replies with A only, B only, B before peer, both, B unplugged, reconnect and same-network suppression')
