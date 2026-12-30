"""Run a two-step synthetic domain 0 source against the whole DL32 board model."""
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
def send(d):
    port=319 if d[0]==0 else 320
    return sim.send(nb.udp(port,port,bytes(d),src=STAGE_IP,dst=PTP_GROUP,mac=group_mac(PTP_GROUP),from_mac=STAGE_MAC))
asked=[]
def observe(at,f):
    if f[12:14]!=b'\x08\0' or f[23]!=17 or int.from_bytes(f[36:38],'big') not in (319,320):return
    d=f[42:14+int.from_bytes(f[16:18],'big')]
    assert d[:5]==bytes([1,2,0,44,0]) and f[30:34]==PTP_GROUP and d[28:30]==b'\0\1',d.hex()
    asked.append(at)
    q=header(9,54,int.from_bytes(d[30:32],'big'))
    stamp(q,at+4000)
    q[44:54]=d[20:30]
    send(q)
    if len(asked)%10==1:print('Observed Delay_Req',len(asked),at/MS,'ms')
due=0
pending=None
seq=0
def feed():
    global pending,due,seq
    if pending and pending in sim.arrived:
        follow=header(8,44,seq)
        stamp(follow,sim.arrived[pending]-4000)
        send(follow)
        pending=None
    if sim.now>=due and not pending:
        seq+=1
        due=sim.now+6*MS
        if seq%8==1:
            a=header(11,64,seq)
            a[47:53]=bytes([128,6,0x21,0,1,128])
            a[53:61]=GM
            send(a)
        sync=header(0,44,seq)
        sync[6]=2
        pending=send(sync)
try:
    wait(sim,'PTPv1 default',lambda:len(net.clock)>=2,80*MS)
    c,s=put(web,b'PUT /ptp/2',1201)
    assert c==200 and s['ptp']==2
    sim.until(sim.now+4*MS)
    first=len(net.bundle)
    print('Switched to PTPv2 at',sim.now/MS,'ms')
    sim.hear.append(observe)
    sim.each.append(feed)
    wait(sim,'send a PTPv2 Delay_Req',lambda:asked,80*MS)
    wait(sim,'reopen TX audio after sync',lambda:len(net.bundle)>first+36,650*MS)
    c,s=put(web,b'GET /s',1202)
    assert c==200 and s['clock']==1 and s['ptp']==2 and bytes(s['gm'])==GM,(c,s)
    for at,p,_ in net.bundle[-30:]:
        seconds,sample=struct.unpack_from('>II',p,1)
        delta=at+origin-(seconds*10**9+sample*10**9//48000)
        assert -20000<delta<1500000,delta
    print('PASS PTPv2 domain 0 locked, GM',bytes(s['gm']).hex(),'at',sim.now/MS,'ms,',len(asked),'requests, 30 timestamped multicast audio packets checked')
finally:
    sim.end()
