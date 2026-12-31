"""Run from boxes/behringer-sd16/aoip with the built webbench path as argv[1]."""
import sys,os,json,math
from pathlib import Path
sys.argv=[sys.argv[0],sys.argv[1],"base/sd16/tests/host"]
src=Path("tests/test_web.py")
ns={"__file__":str(src)}
exec(compile(src.read_text().split('\nfor name, test in list(globals().items()):')[0],str(src),'exec'),ns)
ns['test_page']()
ns['test_not_released']()
ns['test_only_the_whole_request_switches_48v_on']()
print('Packed page and 48 V interlocks passed')
u=ns['Unit']()
def get(url):
 u.port+=1
 c,h,b=ns['get'](u,url,u.port)
 assert c==200 and int(h['Content-Length'])==len(b),(c,h,len(b))
 return b
s=json.loads(get(b'/s'))
d=json.loads(get(b'/d'))
e=json.loads(get(b'/e'))
assert 'adc13' not in e and 'req_ms' not in e and e['v']==17 and len(get(b'/e'))==342
page=ns['gzip'].decompress(get(b'/'))
assert s['step']==[1]*32 and s['gain']==[0]*32 and s['p48']==[0]*32 and s['label']==d['label']=='PLL8 Up 12'
assert b'S.step[n]' in page and b'{{' not in page and b'Math.min(60,Math.max(-3,' not in page
if 'LOG_FOLDER' in os.environ:
 root=Path(os.environ['LOG_FOLDER'])
 (root/'page.html').write_bytes(page)
 (root/'state.json').write_text(json.dumps(s))
 (root/'device.json').write_text(json.dumps(d))
 (root/'flows.json').write_text(json.dumps(e))
sys.path.insert(0,str(Path('../../../flasher/src').resolve()))
from atsb.live.web_api import state,details
state(s);details(d)
assert s['rx_samples']==[0]*16
for i in range(16):u.ask('O %d 3 3031 5374616765'%i)
mixed=json.loads(get(b'/s'))
assert mixed['rx_samples']==[12,24,48,96]*4
assert mixed['rx_fpp']==[4,8,16]*5+[4]
state(mixed)
for i in range(16):u.ask('O %d 0 3031 5374616765'%i)
assert json.loads(get(b'/s'))['rx_samples']==[0]*16
print('Flasher Live state parser, exact Content-Length and boot values OK')
assert s['rx_fpp']==[0]*16 and s['reject']==s['acquire']==[0]*4
assert e['failure']==[0]*5 and e['failed_s']==0 and e['min_us']==[0]*8
assert s['dual']==1 and s['ptpc']==[0]*8 and s['rxmon']==[0]*4
assert b'0.3.5.17' in page
for old in (b'id=ka',b'id=ll',b'RX minimum',b'/latency/',b'/dual/',b'Keepalive A+B',b'adc13',b'req_ms',b'ADC banks',b'Startup / ms'):
 assert old not in page,old
for val in (b'0',b'1',b'2',b''):
 assert u.send(b'PUT /dual/'+val)[0]==404
 assert json.loads(get(b'/s'))['dual']==1
print('PASS permanent A+B keepalive, removed writes, counters and slim flow report')
assert s["ptp"]==4 and s["priority1"]==248 and s["gm"]==[0]*8
assert b'id=pr' in page and b'PTPv2 Priority 1' in page
for val in (128,64,16,248):
 c,x=u.send(('PUT /priority1/%d'%val).encode())
 assert c==200 and x['priority1']==val and x['preferred']==0 and x['ptp']==4
for val in ('','0','64x','1','255','249','2480','128.0'):
 assert u.send(('PUT /priority1/'+val).encode())[0]==400
assert s['preferred']==0 and b"id=pl" in page
for value,expected in [('1',200),('2',400),('1x',400),('0',200)]:
 c,x=u.send(('PUT /preferred/'+value).encode())
 assert c==expected,(c,x)
 assert json.loads(get(b'/s'))['preferred']==(0 if value=='0' else 1)
assert u.send(b'PUT /ptp/2')[0]==200
assert u.send(b'PUT /preferred/1')[0]==400
assert u.send(b'PUT /priority1/64')[0]==400
assert u.send(b'PUT /ptp/1')[0]==200
print('Preferred Leader off by default, on/off, invalid and v2-only writes OK')
assert b"id=pt" in page and b"/ptp/" in page
for value,expected in [(2,200),(0,400),(5,400),(3,200),(4,200),(1,200)]:
 c,x=u.send(("PUT /ptp/%d"%value).encode())
 assert c==expected,(c,x)
 assert json.loads(get(b"/s"))["ptp"]==(value if c==200 else 2)
print("Bridge v2-first default, v2 priority presets and invalid writes, PTPv2 mode switch and invalid settings OK")
assert b'Outputs / RX latency' in page
for us in (250,500,1000,2000,4000,5000,1000):
 c,x=u.send(('PUT /latency/%d'%us).encode())
 assert c==200 and x['latency_us']==us,(c,x)
 d=json.loads(get(b'/d'))
 assert d['latency']==us/1000,d
 state(x);details(d)
for arg in ('0','125','250x','100000','250.0',''):
 assert u.send(('PUT /latency/'+arg).encode())[0]==400
assert u.send(b'GET /s')[1]['latency_us']==1000
print('OK 6 receive settings, numeric sub-ms /d, /s, parser and invalid requests')
prev=[1]*32
for ch in range(1,33):
 for i in range(20):
  db=(i-1)*2.5
  c,x=u.send(f'PUT /gain/{ch}/{db:g}'.encode())
  prev[ch-1]=i
  assert c==200 and x['step']==prev and x['gain'][ch-1]==math.floor(db),(ch,i,c,x)
  assert u.does()[3]==[1+5*j for j in prev]
  assert state(x).gain[ch-1]==math.floor(db)
 assert u.send(f'PATCH /gain/{ch}/up'.encode())[0]==400
 assert u.send(f'PATCH /gain/{ch}/down'.encode())[1]['step'][ch-1]==18
 assert u.send(f'PATCH /gain/{ch}/up'.encode())[1]['step'][ch-1]==19
print('640 exact dB PUTs passed on 32 channels along with 96 PATCH tests')
for v in ('-3','-1','1','42','44.5','45.5','47.5','60','2.50','2.51','5x','+5','NaN','0.25','-3.5','.5','','999'):
 before=u.does()
 assert u.send(('PUT /gain/32/'+v).encode())[0]==400,v
 assert before==u.does()
assert u.send(b'PUT /gain/0/0')[0]==u.send(b'PUT /gain/33/0')[0]==400
assert u.send(b'PUT /gain/1/-2.5')[1]['step'][0]==0 and u.send(b'PATCH /gain/1/down')[0]==400
assert u.send(b'PUT /gain/1/0.0')[1]['step'][0]==1
assert s['ref']==[21]*16 and b'+21 dBu @ 0 dBFS' in page
assert all(x not in page for x in [b'/out/',b'<button>+18',b'<button>+24'])
for ch in range(1,17):
 for v in (18,21,24):
  before=u.does()
  assert u.send(f'PUT /out/{ch}/{v}'.encode())[0]==404
  assert u.does()==before
assert u.send(b'GET /s')[1]['ref']==[21]*16
print('Boundaries and 0 dB passed. All 48 output writes rejected, all output refs 21, no pad control.')
u.close()

# U simulates elapsed ms on a separate firmware host, including wrap with no requests.
assert s['uptime_s']==0 and b'SPI monitor' not in page and b"'/i'" not in page
u=ns['Unit']()
assert u.send(b'GET /i')[0]==404
def check_time(ms,step,n,expect):
    u.ask('U %d %d %d' % (ms,step,n))
    status=json.loads(get(b'/s'))
    state(status)
    assert status['uptime_s']==expect,(status,expect)
check_time(999,0,1,0)
check_time(1000,0,1,1)
check_time(1001,0,1,1)
check_time(2000,1000,4294966,4294967)
check_time(4294967295,0,1,4294967)
check_time(0,0,1,4294967)
check_time(703,0,1,4294967)
check_time(704,0,1,4294968)
check_time(1704,1000,10000000-4294968,10000000)
assert u.send(b'PUT /gain/1/2.5')[1]['uptime_s']==10000000
print('PASS millisecond wrap, 10 million seconds without polling, GET and PUT length, old /i retired')
u.close()
