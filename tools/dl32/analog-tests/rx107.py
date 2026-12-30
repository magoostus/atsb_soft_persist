import sys,os,subprocess
from pathlib import Path
sys.path.insert(0,'sim')
from audio_rx_scenes import Scene, LATENCY, packet, udp
from test_audio_rx import collisions
lat, size, blocked=map(int,sys.argv[1:])
rate=48000
parent=Path(os.environ['BENCH'])
d=parent/('rx107_%d_%d_%d'%(lat,size,blocked))
d.mkdir(exist_ok=True)
s=Scene(lat,390,rate)
s.c.at(3)
for flow in range(4):
    s.c.write(LATENCY,0x800 | flow<<8 | lat)
    s.c.rx_flow(flow,4)
    for o in range(4): s.output(4*flow+o,flow,o)
offset=rate*3-224
s.open(12,offset)
testdate=224
hist={0:[],1:[]}
for date in range(48,320,size):
    # 10.7 us after the last sample interval, and one busy-switch event.
    stalled=date==testdate
    start=s.tick(date+size)+10700+blocked*1000*stalled
    for flow in range(4):
        words=[((flow*4+slot+1)<<17) | ((date+offset+k)&0x1ffff) for k in range(size) for slot in range(4)]
        f=udp(14336+flow,packet(words,*divmod(date+offset,rate)),sport=9923+flow)
        end=start+80*(len(f)+12)
        s.frame(end,f,0,flow,date+offset,4,words)
        start=end+960
        hist[stalled].append(round((s.events[-1][0]-s.tick(date))/1000,2))
s.save(str(d))
if not os.getenv('RECHECK'):
 with (d/'vvp.log').open('w') as w:subprocess.run(['vvp','-n',str(parent/'gateware/tb_fpp4.vvp'),'+rate=48000'],cwd=d,stdout=w,check=True)
p,lines=s.expected()
read=[int(l) for l in (d/'read.txt').read_text().splitlines()]
ctl,bad,gaps,late=read[:4]
assert not collisions(str(d))
assert ctl>>16==p.kept==len(s.frames) and not bad and (late&0xffff)==p.late and late>>16==p.least
assert gaps==sum(o.gaps for o in p.out)
assert read[-8:]==p.taken[0],(read[-8:],p.taken)
got=[list(map(int,l.split())) for l in (d/'dac.txt').read_text().splitlines()]
assert len(got)>=s.end-5
wrong=[j for j,*v in got if j>=2 and v!=lines[j-2]]
assert not wrong,wrong[:10]
print('PASS samples checked, programmed latency',lat,'fpp',size,'packets',p.kept,'late',p.late,'per flow',[v&65535 for v in read[-8:]],'output gaps',gaps,'baseline(us)',min(hist[0]),max(hist[0]),'delayed(us)',hist[1],flush=True)
