# Copyright (c) 2026 Rieger Gergő and the OpenStagebox contributors
"""whose_image.py: the image of each box passes for that box alone, in each of the three kinds, and a mark, a program or a manifest of another one is refused. The images are made here, as the text that
ecpunpack gives; no tool is needed."""
import itertools

import whose_image
from whose_image import lineup

KINDS = ('aoip', 'soundgrid', 'first-test')


def program(box, kind):
    """A program that says its name somewhere, in words of 36 bits: the upper four are the web page."""
    d = lineup.read(box)
    said = {'aoip': f'\0{d["NAME"]}-\0', 'soundgrid': f'\0{d["SHORT_NAME"]}-soundgrid V2\0', 'first-test': f'\0{d["NAME"]}-B-TEST.local\0{d["NAME"]}-B-TEST\0'}[kind].encode()
    data = (bytes(range(256)) * 2 + said).ljust(8192, b'\xa5')
    return [int.from_bytes(data[i:i + 4], 'little') | 0x9 << 32 for i in range(0, 8192, 4)]


def image(marked, words, before=2):
    text = '.device LFE5U-25F\n\n' + (f'.comment {marked}\n' if marked else '') + '.comment Part: LFE5U-25F-8CABGA381\n'
    columns = [[w >> 9 * k & 511 for w in words] for k in range(4)]
    blocks = [[0] * 2048] * before + columns[::-1] + [[511] * 2048] * 3
    return text + ''.join(f'\n.bram_init {i}\n' + ''.join(' '.join(f'{w:03x}' for w in b[r:r + 8]) + '\n' for r in range(0, 2048, 8)) for i, b in enumerate(blocks))


def manifest(folder, revision, kind, **change):
    return {'id': f'{folder}-{kind}-0.4.0', 'path': f'{folder}-b-{kind}-0.4.0.bit', 'device': folder, 'revisions': [revision]} | change


every = list(itertools.product(whose_image.BOXES, KINDS))
images = {(b, k): image(whose_image.mark(b, k, 1), program(b, k)) for b, k in every}
for mine in every:
    for asked in every:
        wrong = whose_image.check(images[mine], *asked, 1)
        assert bool(wrong) == (mine != asked) and len(wrong) in (0, 2), (mine, asked, wrong)
folders = [lineup.read(b)['FOLDER'] for b in whose_image.BOXES]
assert len(set(folders)) == len(folders)
for before in range(4):                                      # wherever the program begins among the block RAMs
    assert not whose_image.check(image(whose_image.mark('dl8', 'aoip', 2), program('dl8', 'aoip'), before), 'dl8', 'aoip', 2)

sd8 = whose_image.mark('sd8', 'aoip', 1)
for marked, words, said in ((None, program('sd8', 'aoip'), 'mark'), (sd8, program('sd16', 'aoip'), 'program'), (sd8, program('sd8', 'soundgrid'), 'program'), (sd8, program('sd8', 'first-test'), 'program'), (sd8, [0] * 2048, 'program'),
                            (sd8.replace('sd8', 'sd16'), program('sd8', 'aoip'), 'mark'), (sd8.replace(' B ', ' A '), program('sd8', 'aoip'), 'mark'),
                            (sd8 + '\n.comment ' + whose_image.mark('dl8', 'aoip', 1), program('sd8', 'aoip'), 'mark')):
    wrong = whose_image.check(image(marked, words), 'sd8', 'aoip', 1)
    assert len(wrong) == 1 and wrong[0].startswith('the ' + said), (marked, wrong)
assert whose_image.check(images['sd8', 'aoip'], 'sd8', 'aoip', 2)                 # another unit of the same box: another address

for box, kind in every:
    folder = lineup.read(box)['FOLDER']
    assert not whose_image.check_manifest(images[box, kind], manifest(folder, 'B', kind))
    for other in folders:
        if other != folder:
            assert len(whose_image.check_manifest(images[box, kind], manifest(other, 'B', kind))) == 3
            assert len(whose_image.check_manifest(images[box, kind], manifest(folder, 'B', kind, device=other))) == 1
    assert whose_image.check_manifest(images[box, kind], manifest(folder, 'A', kind))
    assert whose_image.check_manifest(images[box, kind], manifest(folder, 'B', kind, revisions=['A', 'B']))
    for other in KINDS:
        assert bool(whose_image.check_manifest(images[box, kind], manifest(folder, 'B', other))) == (other != kind), (box, kind, other)
assert whose_image.check_manifest(image(None, program('sd8', 'aoip')), manifest('behringer-sd8', 'B', 'aoip')) == ['0 marks in the file']
print(f'OK whose image: {len(every)} images of {len(whose_image.BOXES)} boxes, each passes for its own box and kind alone')
