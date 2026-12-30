import sys,os,struct,subprocess,collections
from pathlib import Path
sys.path.insert(0,'sim')
import test_audio_tx as a
from frames import fcs_ok,checksum
from audio_model import tick_ns
assert a.INPUTS==32
parent=Path(os.environ['BENCH'])
rate=int(sys.argv[1])
scene=sys.argv[2]
table={7-i:(list(range(1+i*8,9+i*8)),16) for i in range(4)}
if scene in ('max4','max8','max16','combo','big','normal'):
 n={'max4':3,'max8':4,'max16':4,'combo':4,'big':2,'normal':0}[scene]
 for i in range(n):
  size=8 if scene=='max8' else 16 if scene in ('big','max16') or (scene=='combo' and i==3) else 8 if scene=='combo' and i>0 else 4
  table[i]=(list(range(1+i*4,5+i*4)),size)
elif scene=='ucshort':
 table={i:([1],4) for i in range(8)}
elif scene=='mc4':
 table={7-i:(list(range(1+i*8,9+i*8)),4) for i in range(4)}
elif scene=='uc4':
 table={i:(list(range(1+i*4,5+i*4)),4) for i in range(4)}
elif scene=='uc8':
 table={i:(list(range(1+i*4,5+i*4)),4) for i in range(8)}
elif scene in ('mixed','onemore'):
 for i in range(4 if scene=='mixed' else 1):
  table[i]=(list(range(1+i*4,5+i*4)),4)
else:assert scene=='base'
orig=a.Commands.tx_flow
def setup(self,f,head,inputs,samples):
 orig(self,f,head,inputs,samples)
 if samples==4:
  t,k,r,v=self.lines[-1]
  self.lines[-1]=t,k,r,v|128
a.Commands.tx_flow=setup
d=parent/(scene+str(rate));d.mkdir(exist_ok=True)
a.FAST[scene]=table
a.START=60
a.STOP=468
a.END=530
def header(real,f,inputs,size):
 multi=f>=4 and scene!='uc8'
 dest=bytes([239,255,109,((89+7-f)*8+f)%256]) if multi else bytes([192,168,7,30+f])
 mac=bytes([1,0,94,127])+dest[2:] if multi else bytes([2,0,0,0,1,f])
 n = 9+3*len(inputs)*size
 ip=struct.pack('>BBHHHBBH4s4s',0x45,0xb8,28+n,0,0x4000,32,17,0,bytes([192,168,7,20]),dest)
 ip=ip[:10]+struct.pack('>H',checksum(ip))+ip[12:]
 return mac+bytes.fromhex('02533d1234560800')+ip+struct.pack('>HHHH',14848+f,4321 if multi else 14336+f,8+n,0)+bytes([2])
a.head=header
a.prepare(str(rate)+scene,str(d),b'')
if not os.getenv("RECHECK"):
 with (d/'log').open('w') as w: subprocess.run(['vvp','-n',str(parent/'gateware/tb_fpp4.vvp'),'+rate='+str(rate)],cwd=d,stdout=w,check=True)
off=a.scene(str(rate)+scene)[2]
seen=collections.defaultdict(list);spare=[];delay=[];wait=[];cf=words=0
for s in (d/'sent.txt').read_text().splitlines():
 quiet,at,hexdata=s.split()
 at=int(at)-640
 b=bytes.fromhex(hexdata)
 assert fcs_ok(b) and int(quiet)>=48,(quiet,at)
 if b[:4]==bytes.fromhex('aa55aa55'):cf+=1;continue
 b=b[:-4]
 flow=int.from_bytes(b[34:36],'big')-14848
 inputs,size=table[flow]
 assert b[:43]==header(0,flow,inputs,size) and len(b)==51+size*3*len(inputs)
 sec,pos=struct.unpack('>II',b[43:51])
 j=(sec*rate+pos-off)&0xffffffff
 assert pos<rate and 60<j<800 and (sec*rate+pos)%size==0
 assert not seen[flow] or seen[flow][-1]+size==j, (flow,seen[flow][-1],j)
 seen[flow].append(j)
 if size==4:delay.append((at+80*(len(b)+12)-tick_ns(j,rate))/1e3)
 wait.append((at-tick_ns(j+size-1,rate))/1e3)
 for n in range(size):
  spare.append((tick_ns(j+n+32,rate)-at)/1e3-0.08*(51+3*len(inputs)*(n+1)))
  for k,i in enumerate(inputs):
   p=51+3*(n*len(inputs)+k)
   x=int.from_bytes(b[p:p+3],'big')
   assert x==(i<<a.WHO)|(j+n),(flow,j,n,k,x,i)
   words+=1
assert set(seen)==set(table) and min(wait)>0 and min(spare)>0
for f,v in seen.items():
 assert v[0]<100 and v[-1]>420,(f,v[:2],v[-2:])
print(rate,scene,'Mbps',sum((75+3*len(c)*n)*rate*8/n for c,n in table.values())/1e6,'audio packets',sum(map(len,seen.values())),'CPU frames',cf,'24-bit samples',words,'min spare',round(min(spare),2),'max wait',round(max(wait),2),'us')
if delay: print('4 FPP packets',len(delay),'from first sample to end of frame min/max (us)',round(min(delay),2),round(max(delay),2),'late at TX >250 us',sum(x>=250 for x in delay),'over 200 us',sum(x>200 for x in delay))
