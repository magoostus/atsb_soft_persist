#!/usr/bin/env python3
# Copyright (c) 2026 Rieger Gergő and the OpenStagebox contributors
"""The network around the simulated test image (tb_first.v), and what has to be true of its balls, of its page and of its answers to the original controller.
usage: test_first.py <folder> sd8-b|sd16-b|dl8-b|s32-a|dl32-a <scene>

What is watched from the first moment to the end, in every scene: the balls that must never move, STILL; the answer line to the controller, which may be ours only while it reads; the clock and
data lines of the PLL, on which nothing may move outside of a transfer for it. The other outputs are Ethernet; no other ball exists in this image. In the scenes with a controller that speaks:
its version, its status and all 15 words and the flag of the mailbox for gain and 48 V, read over and over. The page has to say what the bench did: rate of the PLL, length of the preamp chain,
values of register 0x0B, and of each network chip what it answered on its bus (phys.txt). The scenes:
  start     a DHCP server; ARP, ping, name, page, a request that wants 48 V; then the cable moves from A to B, where the same server gives another address
  hostile   the same with every output of the processor forced that could open something, a PLL at twice the rate, another chain; the cable in B is a second one, without a server
  restart   the processor starts again after 60 ms: all of start must be true afterwards. No clock from the PLL, a network chip that never answers at B, a third length of the chain
  alone     a controller that never says a word, no server at all: an address of its own at A, page, ping and name; cable out and in again, then all of it at B alone
The frames and the browser are those of the SD16."""
import re
import struct
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / 'behringer-sd16/aoip/sim'))
import cosim  # noqa: E402
from cosim import nb  # noqa: E402

folder, scene = Path(sys.argv[1]), sys.argv[3]
MS = 1_000_000
BOX = sys.argv[2]
# What it calls itself, third byte of its address, version for its controller, chain that its page asks for. Written here a second time on purpose, as the levels below.
TITLE, HOST, BYTE, VERSION, CHAIN, SHOULD = {
    'sd8-b': ('Behringer SD8, revision B', b'SD8-B-TEST', 0x51, 0x80020000, 72, ', 72 expected'),
    'sd16-b': ('Behringer SD16, revision B', b'SD16-B-TEST', 0x55, 0x80020000, 144, ', 144 expected'),
    'dl8-b': ('Midas DL8', b'DL8-B-TEST', 0x59, 0x80020002, 72, ', not known what it should be'),
    's32-a': ('Behringer S32, revision A', b'S32-A-TEST', 0x31, 0x80010002, 0, ''),
    'dl32-a': ('Midas DL32, revision A', b'DL32-A-TEST', 0x35, 0x80010002, 0, '')}[BOX]
OTHERS = {'SD8,', 'SD16,', 'DL8<', 'S32,', 'DL32,'} - {TITLE.split()[1].rstrip(',') + ('<' if BOX == 'dl8-b' else ',')}          # must not be on its page
# Revision B: preamps off 1, latch 1, reset 0 (DL8: T1 0), two selects 1, control clock 1 and data 0, then audio data, frames and clocks 0. Old boxes: the two resets.
STILL = {'sd8-b': '1101110000000', 'sd16-b': '1101110000000', 'dl8-b': '1100111000000000000', 's32-a': '00', 'dl32-a': '00'}[BOX]
# Of each scene: arguments of the bench, and what the page has to make of them: rate of the PLL (in the bench it counts for 10 ms and not for 1 s: a hundredth), bits, values of 0x0B.
OTHER_CHAIN = 72 if CHAIN == 144 else 144
SCENES = {'start': (['+chain=%d' % CHAIN], 480, CHAIN, '0 1 2 3 '),
          'hostile': (['+hostile', '+more', '+half=10172', '+chain=%d' % OTHER_CHAIN], 960, OTHER_CHAIN, '0 1 2 3 5 and others'),
          'restart': (['+restart=60', '+half=0', '+deaf', '+chain=100'], 0, 100, '0 1 2 3 '),
          'alone': (['+silent'], 480, 0, 'no value yet')}
PLAYS, HZ, BITS, VALUES = SCENES[scene]
NAME = bytes([len(HOST)]) + HOST + b'\x05local\0'
GROUP, GROUP_MAC = bytes([224, 0, 0, 251]), bytes.fromhex('01005e0000fb')


class Bench(cosim.Sim):
    """tb_first.v in place of tb_top.v: the same pipes, one more word for the scene."""

    def __init__(self):
        run = cosim.subprocess.Popen
        cosim.subprocess.Popen = lambda cmd, **k: run([c for c in cmd if not c.startswith('+')] + PLAYS, **k)
        super().__init__(folder)
        cosim.subprocess.Popen = run


sim = Bench()


def frame(want, longest=60 * MS, side=0):
    """Runs until the unit sends a frame of which `want` is true."""
    end = sim.now + longest
    while sim.now < end:
        sim.step()
        for _, f in (sim.fresh_b if side else sim.fresh):
            if want(f):
                return f
    sys.exit('waited %d ms for nothing' % (longest / MS))


def is_dhcp(f):
    return f[12:14] == b'\x08\0' and f[23] == 17 and f[36:38] == b'\0\x43'


def dhcp(kind, side=0):
    f = frame(is_dhcp, side=side)
    nb.US = f[6:12]                                          # its address follows from the number of the chip
    got, xid, _, options = nb.dhcp_read(nb.Sent(f))
    assert got == kind and options[12] == HOST, options
    return xid


def question(name, kind=1, **k):
    return nb.udp(5353, 5353, bytes([0, 0, 0, 0, 0, 1, 0, 0, 0, 0, 0, 0]) + name + struct.pack('>HH', kind, 1), dst=GROUP, mac=GROUP_MAC, **k)


def page(browser, port):
    code, head, body = nb.get(browser, b'/', port)
    text = body.decode()
    assert code == 200 and head['Content-Type'] == 'text/html' and all(w in text for w in (TITLE, 'TEST IMAGE WITHOUT AUDIO', HOST.decode())) and not any(o in text for o in OTHERS), text
    assert text.endswith('</table>') and len(text) < 2900, len(text)              # all of it, with room to spare in the memory for it (page.c)
    where = [text.index(w) for w in ('TEST IMAGE', 'Running for', 'Port A', 'Port B', 'PLL', 'Original controller', 'Its register', 'Preamp chain')]
    assert where == sorted(where), text
    return text


def board(text):
    """What the page says of PLL, controller and network chips is what the bench did."""
    assert '<td>PLL<td>%d Hz<br>48000 is expected. Any other value: stop and report it<' % HZ in text, text
    assert '<td>Its register 0x0B had<td>%s<' % VALUES in text and '<td>Preamp chain<td>%d bits%s' % (BITS, SHOULD) in text, text
    said = {}
    for line in (folder / 'phys.txt').read_text().split('\n')[:-1]:
        at, register, value = line.split()
        said.setdefault((int(at), int(register)), set()).add(value)
    for side, name in enumerate('AB'):
        chip = re.search(r'Port %s<td>[^<]*<br>network chip([^<]*)' % name, text)[1]
        if side and '+deaf' in PLAYS:
            assert chip == ': no answer', chip
            continue
        two, three, at = re.fullmatch(r' ([0-9a-f]{4}) ([0-9a-f]{4}) at (\d+)', chip).groups()
        # A gateware that does not search for the chips asks at 0 and 1, and has register 18 in the place of the address, which the model answers with its number.
        at = int(at) if int(at) != 18 else side
        assert two in said[at, 2] and three in said[at, 3], (chip, said)
    print('the page: PLL %d Hz, register 0x0B %s, chain of %d bits, and the network chips as they answered' % (HZ * 100, VALUES.strip(), BITS))


def server(side=0, ip=nb.IP_US):
    """A DHCP server at that port gives the unit the address `ip`. Returns the Ethernet address that it has there; nb.US stays that of port A."""
    of_a = nb.US
    sim.send(nb.udp(67, 68, nb.dhcp_msg(nb.OFFER, xid := dhcp(nb.DISCOVER, side), ip, chaddr=nb.US), dst=ip, mac=nb.US), side=side)
    assert dhcp(nb.REQUEST, side) == xid
    sim.send(nb.udp(67, 68, nb.dhcp_msg(nb.DACK, xid, ip, chaddr=nb.US), dst=ip, mac=nb.US), side=side)
    arp = nb.Sent(frame(lambda f: f[12:14] == b'\x08\x06', side=side)[:42])
    assert arp.spa == ip and nb.US[:3] == bytes([2, 0x53, BYTE ^ 3 * side]), nb.US.hex()
    print('address by DHCP at port %s: %s, %d ms after the start' % ('AB'[side], '.'.join(map(str, ip)), sim.now // MS))
    mac = nb.US
    if side:
        nb.US = of_a
    return mac


def is_name_answer(f):
    return f[12:14] == b'\x08\0' and f[23] == 17 and f[34:36] == b'\x14\xe9'


def reachable(port, far=None):
    """ARP, ping, name and page at port A, at the address nb.IP_US; `far` = (address of the browser, IPv4 and Ethernet address of the unit): at port B."""
    side, (host, us, mac) = int(bool(far)), far or (nb.IP_HOST, nb.IP_US, nb.US)
    sim.send(nb.arp(1, nb.HOST, host, bytes(6), us), side=side)
    f = frame(lambda f: f[12:14] == b'\x08\x06' and f[21] == 2, side=side)
    assert f[:12] == nb.HOST + mac and f[22:32] == mac + us and f[38:42] == host, f.hex()
    echo = struct.pack('>BBHHH', 8, 0, 0, 7, 1) + bytes(range(56))
    echo = echo[:2] + struct.pack('>H', nb.csum(echo)) + echo[4:]
    sim.send(nb.ip(1, echo, host, us, mac=mac), side=side)
    f = frame(lambda f: f[12:14] == b'\x08\0' and f[23] == 1, side=side)
    assert f[26:34] == us + host and f[42:98] == bytes(range(56)), f.hex()
    sent = sim.sent_b if side else sim.sent
    before = len(sent)
    sim.send(question(b'\x04SD16\x05local\0', src=host), side=side)      # not ours
    sim.send(question(NAME, 28, src=host), side=side)                     # IPv6: we have none
    sim.send(question(NAME.lower(), src=host), side=side)
    f = frame(is_name_answer, side=side)
    assert f[:6] == GROUP_MAC and f[30:34] == GROUP and f[42:54] == bytes([0, 0, 0x84, 0, 0, 0, 0, 1, 0, 0, 0, 0]) and f[54:] == NAME + bytes([0, 1, 0x80, 1, 0, 0, 0, 10, 0, 4]) + us, f[42:].hex()
    assert nb.csum(nb.pseudo(f[26:30], f[30:34], 17, len(f) - 34) + f[34:]) == 0
    sim.until(max(sim.now, 11 * MS))                                     # the first measurement of the PLL is over
    text = page(cosim.Browser(sim, far), port)
    assert 'Port %s<td>cable in, address %s, frames right ' % ('AB'[side], '.'.join(map(str, us))) in text, text
    answers = [f for _, f in sent[before:] if is_name_answer(f)]
    assert len(answers) == 1, '%d answers to one question for our name and two that are not for us' % len(answers)
    print('port %s, %s: ARP and ping answered, found as %s.local and only by that name, the page with %d bytes' % ('AB'[side], '.'.join(map(str, us)), HOST.decode().lower(), len(text)))
    board(text)
    return text


def own_address(side, first):
    """The unit has found no server and takes an address of its own, which begins with `first`. Returns its two addresses at that port."""
    f = frame(lambda f: f[12:14] == b'\x08\x06' and f[28:32] != bytes(4), 300 * MS, side)
    assert f[28:30] == bytes(first), f[28:32]
    return f[6:12], f[28:32]


def second_port(cables, port):
    sim.cables(*cables)
    mac, ip = own_address(1, [172, 31])
    assert mac == nb.US[:2] + bytes([BYTE ^ 3]) + nb.US[3:], mac.hex()
    reachable(port, (bytes([172, 31, 9, 9]), ip, mac))


if scene == 'alone':
    nb.US = frame(is_dhcp)[6:12]
    cosim.moved(own_address(0, [169, 254])[1])
    text = reachable(40001)
    assert '<td>0 writes, last word 00000000' in text, text
    print('no server, a silent controller: %s' % '.'.join(map(str, nb.IP_US)))
    sim.cables(0, 0)
    sim.until(sim.now + 5 * MS)
    sim.cables(1, 0)
    assert own_address(0, [169, 254])[1] == nb.IP_US
    reachable(40002)
    print('cable out and in again: the same address')
    second_port((0, 1), 40003)
else:
    if scene == 'restart':
        server()
        reachable(40000)
        assert sim.now < 60 * MS
        sim.until(61 * MS)
        print('the processor starts again')
    server()
    text = reachable(40001)
    assert 'Port B<td>' + ('link not known, address ' if '+deaf' in PLAYS else 'no cable, address none') in text and '<td>2 writes, last word 18020001' in text, text
    sim.send(nb.ip(17, bytes(8)))                                # a datagram for nobody, and a request that wants to change something
    code, _, body = nb.answer(nb.Client(cosim.Browser(sim), 40002, isn=1234).run(b'PUT /48v/1/on?confirm=yes HTTP/1.1\r\nHost: 1.2.3.4\r\n\r\n'))
    assert code == 200 and b'WITHOUT AUDIO' in body
    print('a request for 48 V gets the same page')
    if scene == 'start':                                         # as a tester does it: one cable, one network
        sim.cables(0, 1)
        ip = bytes([10, 1, 2, 4])
        reachable(40003, (nb.IP_HOST, ip, server(1, ip)))
    if scene == 'hostile':
        second_port((1, 1), 40003)
        sim.cables(0, 1)
        sim.until(sim.now + 10 * MS)
sim.end()

# The balls, the whole time.
levels = (folder / 'levels.txt').read_text().split('\n')[:-1]
assert levels == ['0 ' + STILL] + ['restart'] * (scene == 'restart') + ['end 0 0'], levels
print('%d balls still from the first ps to the end: %s. The answer line ours only while the controller reads, no stray edge at the PLL' % (len(STILL), STILL))
if scene != 'alone':
    assert (folder / 'pll.txt').read_text().split('\n')[:-1] == ['24 9e018b', '24 9e0355'], 'what reached the PLL'
    print('the PLL got the two words for it and nothing that was for others')
    reads = [tuple(int(x, 16) for x in line.split()) for line in (folder / 'controller.txt').read_text().split('\n')[:-1]]
    assert reads[0] == (0x10, VERSION) and len(reads) > 100 and {a for a, _ in reads} >= set(range(0x42000, 0x4200F))
    for a, v in reads[1:]:
        assert v == {0x0F: 0x0F}.get(a, 0), 'register %x read as %08x' % (a, v)
    print('controller: version %08x; %d reads after it: status always 0000000f, muted; never a message in the mailbox' % (VERSION, len(reads) - 1))
print('OK', scene)
