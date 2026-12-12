"""Probe the rising edge of UVLO line 736. Run from unpacked BASE-3-verification."""
from concurrent.futures import ThreadPoolExecutor
import csv
from itertools import product
import os
from pathlib import Path
import subprocess
import sys
import tempfile

root = Path.cwd()
sys.path.insert(0, str(root / 'tools'))
os.environ['ISSUED_CASES'] = str(root / 'issued')
sys.argv[1:] = ['board']
from regulated import bind, read, conditions, simulate, E2

parts = bind('board/evidence/native.xml', 'board/evidence/BOM.csv')
row = read(E2 / 'uvlo.csv')[736-2]
assert row['slew_us']=='0' and row['step_A']=='0.99'
source = (root/'tools/phase.cpp').read_text()
old = 'double target=t<.006 || t>=unload_time ? initial : loaded;'
assert source.count(old)==1
source = source.replace(old, 'double target=t<.006+knob("LOAD_SHIFT_NS",0)*1e-9 || t>=unload_time ? initial : loaded;')


def run(job):
    dt, offset = job
    c, e = conditions(row, 'hot')
    c.update(dt_ns=dt)
    e.update(LOAD_SHIFT_NS=str(offset))
    z = simulate(str(exe), parts, c, env=e)
    return dict(dt_ns=dt, shift_ns=offset, **{k:z[k] for k in ('min_V','max_V','enables','resets','pass')})


with tempfile.TemporaryDirectory() as tmp:
    src = Path(tmp)/'load.cpp'
    exe = Path(tmp)/'load'
    src.write_text(source)
    subprocess.run(['c++','-O3','-std=c++17',str(src),'-o',str(exe)],check=True)
    with ThreadPoolExecutor(5) as pool:
        for i, row_out in enumerate(pool.map(run, product((5,1.25,.625),range(0,5100,100)))):
            if not i:
                w = csv.DictWriter(sys.stdout, row_out, lineterminator='\n')
                w.writeheader()
            w.writerow(row_out)
            sys.stdout.flush()
