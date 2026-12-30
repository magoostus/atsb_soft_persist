"""DL32 board sim: change preference from both control paths and inspect Sync frames."""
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
from controller import record
def syncs():
    return [f[42+77] for t,f in sim.sent if f[12:14]==b'\x08\0' and f[23]==17 and f[36:38]==b'\x01?' and len(f)>119 and f[42+32]==0]
def verify(v):
    before=len(syncs())
    wait(sim,'send v1 Sync with preference %d'%v,lambda:len(syncs())>before and syncs()[-1]==v,55*MS)
    print('Sync preference',v,'at',sim.now/MS,'ms')
try:
    wait(sim,'automatic bridge startup',lambda:len(net.clock)>=2,80*MS)
    assert set(syncs())=={0}
    c,s=put(web,b'GET /s',1198)
    assert c==200 and (s['ptp'],s['priority1'],s['preferred'],s['v1tx'],s['v2tx'])==(4,248,0,1,1)
    def anns():
        return [f[42+47] for t,f in sim.sent if f[12:14]==b'\x08\0' and f[23]==17 and f[36:38]==b'\x01@' and f[42:44]==bytes([11,2])]
    assert set(anns())=={248}
    for i,priority in enumerate((128,64,16,248)):
        before=len(anns())
        c,s=put(web,('PUT /priority1/%d'%priority).encode(),1250+i)
        assert c==200 and s['priority1']==priority and s['preferred']==0
        wait(sim,'new Announce priority',lambda:len(anns())>before and anns()[-1]==priority,90*MS)
    print('PASS independent PTPv2 Announce priorities',anns())
    c,s=put(web,b'PUT /preferred/1',1201)
    assert c==200 and s['preferred']==1 and s['ptp']==4 and s['priority1']==248
    verify(1)
    for i,v in enumerate([0,1]):
        d=record(sim,net,0x21,struct.pack('>HHB3x',2,0,v))
        assert d[6]==v,d.hex()
        c,s=put(web,b'GET /s',1202+i)
        assert c==200 and s['preferred']==v
        verify(v)
    c,s=put(web,b'PUT /preferred/0',1204)
    assert c==200 and s['preferred']==0
    verify(0)
    print('PASS default off, web on, Controller off/on, web off, status readback and PTPv1 Sync on wire')
finally:
    sim.end()
