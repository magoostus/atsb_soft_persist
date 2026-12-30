"""Whole board, protocol handoff, holdover and multicast continuity."""
import sys,struct
from pathlib import Path
sys.path[:0]=['sim','tests']
from controller import put,wait,MS
from cosim import Browser,Sim,nb
from peers import Peers,STAGE_MAC,STAGE_IP,PTP_GROUP,group_mac
root=Path(sys.argv[1])
sim=Sim(root)
net=Peers(sim)
web=Browser(sim)
GM=bytes.fromhex('001dc1fffe000057')
origin=1700000000*10**9
def header(k,n,seq):
    d=bytearray(n)
    d[0:4]=struct.pack('>BBH',k,2,n)
    d[20:32]=GM+struct.pack('>HH',1,seq%65536)
    d[32]={0:0,8:2,9:3,11:5}[k]
    return d
def stamp(d,t):
    sec,ns=divmod(origin+t,10**9)
    d[34:44]=struct.pack('>HII',0,sec,ns)
mode=4
v=int(sys.argv[2])
assert v in (1,2)
def ip(d,port):
    return sim.send(nb.udp(port,port,bytes(d),src=STAGE_IP,dst=PTP_GROUP,mac=group_mac(PTP_GROUP),from_mac=STAGE_MAC))
def one(k,n,i):
    d=bytearray(n)
    d[0:10]=b'\0\1\0\1_DFLT\0'
    d[20:33]=bytes([1 if k<2 else 2,1])+STAGE_MAC+struct.pack('>HHB',1,i,k)
    if k==0:
        d[35]=8
        d[54:60]=STAGE_MAC
        d[67]=0x99
    if k==2:d[42:44]=struct.pack('>H',i)
    return d
def vt(d,k,t):
    d[k:k+8]=struct.pack('>II',*divmod(origin+t,10**9))
asked=[]
syncs={}
pairs=[]
ann=[]
response=[]
on=True
def observe(at,f):
    if f[12:14]!=b'\x08\0' or f[23]!=17 or int.from_bytes(f[36:38],'big') not in (319,320):return
    d=f[42:14+int.from_bytes(f[16:18],'big')]
    assert f[30:34]==PTP_GROUP and d[1] in (1,2)
    kind=d[32]
    version=d[1]
    key=(version,d[42:44] if kind==2 and version==1 else d[30:32])
    if kind==1:
        assert version==v
        if not on:return
        asked.append(at)
        if version==2:
            q=header(9,54,int.from_bytes(d[30:32],'big'))
            stamp(q,at+4000)
            q[44:54]=d[20:30]
        else:
            q=one(3,60,len(asked))
            vt(q,40,at+4000)
            q[50:60]=d[22:32]
        ip(q,320)
    elif kind==0:
        assert d[6]&2 if version==2 else d[35]&8
        syncs[key]=at
    elif kind==2:
        assert key in syncs
        t=syncs.pop(key)
        sec,ns=struct.unpack_from('>II',d,36 if version==2 else 44)
        err=sec*10**9+ns-origin-t
        assert abs(err)<26000,(err,t,d.hex())
        pairs.append((version,err))
    elif kind==5 and version==2:
        assert len(d)==64 and d[0]==11 and d[20:28]==d[53:61]
        assert d[48]==248 and d[47]==248 and d[7]==0
        ann.append(at)
    elif kind==3 and version==2:
        assert d[44:54]==GM+b'\x00\x01' and d[30:32]==b'\x12\x34'
        response.append(d)
due=0
pending=None
seq=0
def feed():
    global pending,due,seq
    if pending and pending in sim.arrived:
        if v==2:
            f=header(8,44,seq)
            stamp(f,sim.arrived[pending]-4000)
        else:
            f=one(2,52,seq)
            vt(f,44,sim.arrived[pending]-4000)
        ip(f,320)
        pending=None
    if on and sim.now>=due and not pending:
        seq+=1
        due=sim.now+7*MS
        if v==2:
            if seq%6==1:
                a=header(11,64,seq)
                a[47:53]=bytes([128,6,0x21,0,1,128])
                a[53:61]=GM
                ip(a,320)
            d=header(0,44,seq)
            d[6]=2
        else:d=one(0,124,seq)
        pending=ip(d,319)
def state(n):
    code,s=put(web,b'GET /s',n)
    assert code==200 and s['ptp']==mode and s['priority1']==248 and s['preferred']==0
    print(round(sim.now/MS,2),'ms',[(k,s[k]) for k in ('clock','refsrc','hold','v1tx','v2tx','split')])
    return s
try:
    wait(sim,'acquire address',lambda:net.leased,20*MS)
    sim.until(sim.now+3*MS)
    sim.hear.append(observe)
    sim.each.append(feed)
    wait(sim,'request path delay',lambda:asked,80*MS)
    wait(sim,'regenerate 4 complete pairs',lambda:len(pairs)>=4,780*MS)
    assert all(k==3-v for k,_ in pairs)
    s=state(1202)
    assert s['clock']==1 and s['refsrc']==v and s['hold']==0 and s['v%dtx'%(3-v)]==1
    first=len(net.bundle)
    on=False
    sim.until(sim.now+194*MS)
    s=state(1203)
    assert s['clock']==3 and s['hold']==1 and s['v1tx']==s['v2tx']==1 and ann
    assert {k for k,_ in pairs}=={1,2}
    q=header(0,44,0x1234)
    q[0]=q[32]=1
    ip(q,319)
    wait(sim,'return Delay_Resp',lambda:response,25*MS)
    on=True
    sim.until(sim.now+66*MS)
    s=state(1204)
    assert s['clock']==1 and s['hold']==0 and s['refsrc']==v
    flows={}
    for at,p,h in net.bundle[first:]:
        sec,sample=struct.unpack_from('>II',p,1)
        assert -20000<at+origin-(sec*10**9+sample*10**9//48000)<1500000
        flows.setdefault(h[30:34],[]).append(sec*48000+sample)
    assert len(flows)==4 and min(map(len,flows.values()))>200
    for f in flows.values():
        assert all(b-a==16 for a,b in zip(f,f[1:])),sorted(set(b-a for a,b in zip(f,f[1:])))
    print('PASS v%d to v%d, holdover and return, %d audio packets across 4 groups, %d delay requests, %d pairs, max absolute timestamp error %d ns'%(v,3-v,sum(map(len,flows.values())),len(asked),len(pairs),max(abs(e) for k,e in pairs)))
finally:
    sim.end()
