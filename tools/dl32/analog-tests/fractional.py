"""Supplemental test for the simulator built by test-box-locked. Run in boxes/behringer-sd16/aoip with the simulation folder as argv[1]."""
import sys
from pathlib import Path
src=Path('sim/test_locked.py').resolve()
sys.path.insert(0,str(src.parent))
content=src.read_text()
for old,new in [('PUT /gain/3/5','PUT /gain/3/42.5'),('[0, 0, 5]','[0, 0, 42]'),("[1, 1, 3] + [1] * 29","[1, 1, 18] + [1] * 29"),('last[2] > first[2]','last[2] == 18 and first[2] == 1')]:
    assert content.count(old)==1
    content=content.replace(old,new)
exec(compile(content,str(src),'exec'),{'__file__':str(src),'__name__':'__main__'})
print('OK 42.5 dB over simulated HTTP, code 18 from the FPGA mailbox, confirmed by the controller model.')
