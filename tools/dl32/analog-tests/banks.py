"""Exercise all 16 output rings together, using both network receivers."""
import os, sys, subprocess
from pathlib import Path
sys.path.insert(0, 'sim')
from audio_rx_scenes import Scene, LATENCY, packet, udp
from audio_model import RX_FLOW, RX_FLOW_B
from frames import MAC_B
from test_audio_rx import collisions

parent = Path(os.environ['BENCH'])
d = parent / 'banks'
d.mkdir(exist_ok=True)
rate = 48000
delays = [12, 24, 48, 96, 192, 240, 24, 48]
fpps = [4, 8, 16, 16, 16, 16, 8, 16]
s = Scene(12, 745, rate)
s.c.at(3).link_b(1)
off = rate * 3 - 256
entries = []
for f, (delay, size) in enumerate(zip(delays, fpps)):
    b = f in (5, 6, 7)
    group = bytes([239, 254 if b else 255, 201, 92]) if f in (2, 7) else None
    s.c.write(LATENCY, 0x800 | f << 8 | delay)
    s.c.rx_flow(f, 2, group, reg=RX_FLOW_B if b else RX_FLOW)
    for k in range(2):
        s.output(2*f+k, f, k)
    for date in range(48, 432, size):
        words = [((2*f+k+1)<<17) | ((date+off+i)&0x1ffff) for i in range(size) for k in range(2)]
        ip = dict(dst=group) if group else dict(to=MAC_B) if b else {}
        data = packet(words, *divmod(date+off, rate))
        frame = udp(4321 if group else 14336+f, data, sport=9923+f, **ip)
        start = s.tick(date+size) + 11000 + (900000 if f == 3 else 0)
        entries.append((start, f, date, frame, words, b))
s.open(12, off)
for start, f, date, frame, words, b in sorted(entries):
    s.frame(start+80*(len(frame)+12), frame, 0, f, date+off, 2, words)
    if b:
        s.frames_b.append(s.frames[-1])
s.frames = [fr for fr in s.frames if fr not in s.frames_b]
s.save(str(d))
if not os.getenv('RECHECK'):
    with (d/'vvp.log').open('w') as w:
        subprocess.run(['vvp', '-n', str(parent/'gateware/tb_fpp4.vvp'), '+rate=48000'], cwd=d, stdout=w, check=True)
assert not collisions(str(d))
got = [list(map(int, l.split())) for l in (d/'dac.txt').read_text().splitlines()]
assert len(got) >= s.end-5
for f, delay in enumerate(delays):
    # The upstream reference player has one scalar latency. Compare one stereo pair per run.
    s.first_lat = delay
    _, lines = s.expected()
    pair = slice(2*f, 2*f+2)
    wrong = [j for j, *v in got if j>=2 and v[pair] != lines[j-2][pair]]
    assert not wrong, (f, delay, wrong[:10])
    # The mute circuit fades in and out. Check onset and each unfaded sample separately.
    for k in range(2*f, 2*f+2):
        assert next(j for j,*v in got if v[k]) == 48+delay+3
        steady = [(j,v[k]) for j,*v in got if 176 <= j-delay-2 < 432]
        assert len(steady)==256
        for j, sample in steady:
            assert sample == ((k+1)<<17) | ((j-delay-2+off)&0x1ffff), (k,j,sample)
ctl, bad, gaps, late, *_ = map(int, (d/'read.txt').read_text().splitlines())
assert not bad and not gaps and not late&65535, (bad, gaps, late)
print('PASS all 16 outputs, 384 distinct samples each including wrap, offsets', delays,
      'packets A/B', len(s.frames), len(s.frames_b), 'no gaps or data mismatches')
