"""Run with the DL32 Verilator system model. No network access."""
from pathlib import Path
import sys,struct
sys.path[:0]=['sim','tests']
from controller import ask,put,wait,MS,PATCH,subscription,play
from cosim import Browser,Sim,nb
import peers
from peers import STAGE,HOST_PORT
model=Path('sim/peers.py').read_text().replace('fpp=16,16','fpp=4,4').replace('latency_ns=1000000','latency_ns=250000')
env={}
exec(compile(model,'sim/peers.py','exec'),env)
env['WAITS']=(17_000,26_000)
sim=Sim(Path(sys.argv[1]))
net,web=env['Peers'](sim),Browser(sim)
try:
    wait(sim,'lead',lambda:len(net.clock)>=2,60*MS)
    for i,(us,n,delay) in enumerate(((250,4,12),(500,8,24),(1000,16,48))):
        code,s=put(web,('PUT /latency/%d'%us).encode(),1070+2*i)
        assert code==200 and s['latency_us']==us,(code,s)
        if not i:
            order=subscription([(out,'%02d'%channel,STAGE) for out,channel in PATCH.items()])
            sim.send(nb.udp(HOST_PORT,4440,struct.pack('>5H',0x2809,10+len(order),0x77,0x3010,0)+order))
        wait(sim,'request %d FPP'%n,lambda:net.flow and net.flow['samples']==n,240*MS)
        play(sim,net)
        sim.until(sim.now+4*MS)
        code,s=put(web,b'GET /s',1071+2*i)
        assert code==200 and s['behind']==delay and s['latency_us']==us,(code,s)
        assert net.bundle and net.flow['samples']==n
        assert s["rx_samples"]==[delay if out in PATCH else 0 for out in range(1,17)],s
        print('RX',us,'us, negotiated',n,'FPP, playback offset',delay,'samples, gaps so far',s['gaps'])
finally:
    sim.end()
