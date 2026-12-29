#!/usr/bin/env python3
# Copyright (c) 2026 Rieger Gergő and the OpenStagebox contributors
"""The web interface of a box with 32 inputs and 16 outputs: the state as long as it says, every input and output, the page with its numbers, and the event log.
usage: test_web_wide.py <nettest built for such a box>"""
import gzip
import json
import shutil
import subprocess
import sys

from net_bench import Bench, Client, answer, get, lease

b = Bench(sys.argv[1])
lease(b, lease=0xffffffff)
b.ask('D 0 1 1 3 0 0 0 48000 2')
_, _, page = get(b, b'/', 1000)
page = gzip.decompress(page).decode()
for part in ('n<32?', '/out/${n-31}/', 'n<48;', '<title>DL32<', 'x&31', 'DL32 port: '):
    assert part in page, part
for part in ('SD16', 'OUT on', "'Switch'", 'pins off', '{{'):
    assert part not in page, part
if shutil.which('node'):
    r = subprocess.run(['node', '--check', '--input-type=commonjs', '-'], input=page.partition('<script>')[2].partition('</script>')[0], text=True, capture_output=True)
    assert not r.returncode, r.stderr


def ask(path, port):
    code, head, body = get(b, path, port)
    assert code == 200 and int(head['Content-Length']) == len(body) < 1000, (head, len(body))
    return json.loads(body)


for ch in range(32):
    b.ask('G %d %d' % (ch, 2 * ch)), b.ask('V %d %d' % (ch, ch % 3 == 0)), b.ask('G %d %d' % (ch, 2 * ch))
for ch in range(48):
    b.ask('P %d %d' % (ch, 8388608 >> ch % 12))
s = ask(b'/s', 1001)
assert s['gain'] == [ch - 3 for ch in range(32)] and s['p48'] == [int(ch % 3 == 0) for ch in range(32)] and s['ref'] == [24] * 16 and s['aes'] == [], s
assert all(abs(v + 6.02 * (c % 12)) < 1.6 for c, v in enumerate(s['in'] + s['out'])) and len(s['in']) == 32 and len(s['out']) == 16, s
assert s['lv1gain'] == [-4] * 32 and s['lv1p48'] == [-1] * 32 and s['firmware'].endswith('(dl32-soundgrid 2)')
ports = iter(range(1100, 1200))


def put(line):
    code, _, body = answer(Client(b, next(ports)).run(line + b' HTTP/1.1\r\nHost: 192.0.2.3\r\n\r\n'))
    return code, json.loads(body or b'{}')


assert put(b'PUT /gain/32/60')[1]['gain'][31] == 60 and put(b'PUT /48v/32/on?confirm=yes')[1]['p48'][31] == 1 and put(b'PUT /48v/32/off')[1]['p48'][31] == 0
assert put(b'PUT /48v/17/on')[0] == 428 and put(b'PUT /gain/33/0')[0] == put(b'PUT /48v/33/off')[0] == put(b'PUT /out/17/18')[0] == 400
assert put(b'PUT /out/16/18')[1]['ref'] == [24] * 15 + [18]
assert ask(b'/d', 1002)['aes'] == 0
b.close()
print('OK web interface: 32 inputs, 16 outputs')
