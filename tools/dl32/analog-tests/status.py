"""Verify the transmit table in both controller and web responses, before and after a deletion.
Use only on the local Verilator model with the same working directory and arguments as fractional.py."""
from pathlib import Path
import sys
import struct
sys.path[:0] = ['sim', 'tests']
from controller import ask, put, wait, MS
from cosim import Browser, Sim, nb
from peers import Peers

def ping():
    replies = []
    start = sim.now
    body = bytes.fromhex('0800000012340001') + bytes(range(32))
    def receive(at, f):
        if f[12:14] == b'\x08\x00' and f[23] == 1 and f[34:36] == b'\0\0':
            assert not nb.csum(f[34:]) and f[38:] == body[4:]
            replies.append(at)
    sim.hear.append(receive)
    sim.send(nb.ip(1, body[:2] + struct.pack('>H', nb.csum(body)) + body[4:]))
    wait(sim, 'echo', lambda: replies, 30 * MS)
    sim.hear.remove(receive)
    print('OK ICMP echo at %.3f ms, %.3f ms after request' % (replies[0]/MS, (replies[0]-start)/MS))


def check(ids, port):
    result, a = ask(sim, net, 0x2200, bytes((0, 1, 0, 1, 0, 0)))
    assert result == 1 and a[11] == len(ids), (result, a.hex())
    code, e = put(web, b'GET /e', port)
    assert code == 200 and e['slots'] == [8 if j in ids else 0 for j in range(1,9)], e
    announced = set()
    for i, flow in enumerate(ids):
        loc = struct.unpack_from('>H', a, 12+2*i)[0]
        fid, kind, rate, bits, targets, size, dest = struct.unpack_from('>HHIIHHH', a, loc)
        assert (fid, kind, rate, bits, targets, size) == (flow, 2, 48000, 24, 1, 8), a.hex()
        first = (8-flow)*8+1
        assert struct.unpack_from('>8H', a, loc+18) == tuple(range(first, first+8))
        address = a[dest+4:dest+8]
        assert address[:2] == bytes([239,255]) and struct.unpack_from('>H', a, dest+2)[0] == 4321
        assert list(address) == e['to'][4*(flow-1):4*flow]
        assert e['size'][flow-1] == 16 and e['ways'][flow-1] == 1
        announced.add(address)
    assert len(announced) == len(ids)
    start = len(net.bundle)
    sim.until(sim.now + 3*MS)
    assert {header[30:34] for _, _, header in net.bundle[start:]} == announced
    print('OK controller flow IDs', ids, 'and all assignments match the expected layout. Web destinations match transmitted packets.')


sim = Sim(Path(sys.argv[1]))
net, web = Peers(sim), Browser(sim)
try:
    wait(sim, 'obtain address and start multicast', lambda: len(net.bundle) >= 8, 60*MS)
    ping()
    check([5,6,7,8], 1035)
    assert ask(sim, net, 0x2202, bytes.fromhex('000100000005'))[0] == 1
    check([6,7,8], 1036)
    ping()
    result,a=ask(sim,net,0x1100)
    assert result==1
    props={}
    for i in range(a[11]):
        k,v=struct.unpack_from('>HH',a,12+i*4)
        props[k]=struct.unpack_from('>I',a,v)[0] if k&32768 else v
    assert [props[k] for k in [0x8306,0x8204,0x8301,0x213,0x214]]==[250000,1000000,1000000,4,16],props
    for i,n in enumerate((4,8,16)):
        net.wants([25,26,27,28],n)
        sim.until(sim.now+5*MS)
        code,e=put(web,b'GET /e',1080+i)
        assert code==200 and e['slots'][0]==4 and e['size'][0]==n,e
        assert len(net.audio)>3 and all(len(pkt)==9+12*n for _,pkt,_ in net.audio[-3:])
        r,a=ask(sim,net,0x2200,bytes((0,1,0,1,0,0)))
        assert r==1 and a[11]==4
        for j in range(4):
            where=struct.unpack_from('>H',a,12+j*2)[0]
            target=struct.unpack_from('>H',a,where+16)[0]
            samples,_,lat=struct.unpack_from('>HHI',a,target+16)
            assert (samples,lat)==((16,1000000) if j else (n,62500*n)),(samples,lat)
        print('Unicast',n,'FPP, web, controller and RMII packet lengths match.')
finally:
    sim.end()
