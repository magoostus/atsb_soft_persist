"""Exercise the board model with two senders at once. Simulated packets only."""
from pathlib import Path
import sys, struct
sys.path[:0]=['sim','tests']
from controller import ask,put,wait,MS,PATCH,subscription,play
from cosim import Browser,Sim,nb
from peers import STAGE,HOST_PORT
from outputs_played import analogue,check,silent
import peers
root=Path(sys.argv[1])
sim=Sim(root)
def instance(fast):
    model=Path('sim/peers.py').read_text()
    if fast:
        model=model.replace('fpp=16,16','fpp=4,4').replace('latency_ns=1000000','latency_ns=250000')
    else:
        model=model.replace('latency_ns=1000000','latency_ns=2000000')
    env={}
    exec(compile(model,'sim/peers.py','exec'),env)
    env['WAITS']=(17000,26000) if fast else (770000,800000)
    if not fast:
        env.update(STAGE='STAGE-B',STAGE_IP=bytes([198,18,2,21]),STAGE_MAC=bytes.fromhex('001dc1000043'))
    return env['Peers'](sim)
net,slow=instance(True),instance(False)
slow.clock=net.clock
sim.hear.remove(slow.hear)
def second(at,f):
    if f[12:14]==b'\x08\x00' and f[23]==17 and f[36:38] in (struct.pack('>H',5353),struct.pack('>H',4455)):slow.hear(at,f)
sim.hear.append(second)
web=Browser(sim)
def route(pairs):
    assert ask(sim,net,0x3010,subscription(pairs))[0]==1
def state(port,d):
    code,s=put(web,b'GET /s',port)
    expected=[12 if o in PATCH else d if o==2 else 0 for o in range(1,17)]
    print(sim.now/MS,'ms, /s',s.get('rx_samples'), 'gap count',s.get('gaps'))
    assert code==200 and s['rx_samples']==expected and s['latency_us']==250
    r,a=ask(sim,net,0x3200,bytes.fromhex('000100010000'))
    assert r==1
    h=lambda x:struct.unpack_from('>H',a,x)[0]
    offsets=[]
    for i in range(a[11]):
        rec=h(12+i*2)
        idx=h(rec+20+2*h(rec+14))
        offsets.append(struct.unpack_from('>I',a,idx+8)[0])
    print('ARC 0x3200 offsets (ns)',offsets)
    assert sorted(offsets)==([250000,2000000] if d else [250000])
try:
    wait(sim,'lead',lambda:len(net.clock)>=2,60*MS)
    assert put(web,b'PUT /latency/250',1090)[0]==200
    route([(out,'%02d'%channel,STAGE) for out,channel in PATCH.items()])
    play(sim,net)
    sim.until(sim.now+6*MS)
    assert net.flow['samples']==4
    state(1091,0)
    added=sim.now
    route([(2,'01','STAGE-B')])
    wait(sim,'slow stream',lambda:slow.fed,250*MS)
    assert slow.flow['samples']==16
    sim.until(sim.now+32*MS)
    state(1092,96)
    removed=sim.now
    route([(2,'','')])
    sim.until(sim.now+16*MS)
    state(1093,0)
    assert net.stopped==0 and len(net.given)==1 and net.bundle
finally:
    sim.end()
played=analogue(root)
for out,c in [*PATCH.items(),(2,1)]:
    end=removed if out==2 else sim.now
    opened,at,date=check(played[out-1],0,end,lambda d:peers.sample(d,c))
    delay=net.time_then(at)*48000/1e9-date
    print('Output',out,'continuous, model DAC offset %.3f samples'%delay)
    assert abs(delay-(98.5 if out==2 else 14.5))<1
    if out!=2:assert at<added<removed<end
assert silent(played[1],removed+12*MS,sim.now)
print('PASS fast outputs remained sample-continuous while adding and removing the 2 ms flow.')
