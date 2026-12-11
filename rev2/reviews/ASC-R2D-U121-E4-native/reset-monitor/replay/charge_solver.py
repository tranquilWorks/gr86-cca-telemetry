"""Compare alternate charge-capacitor representations without changing the fitted Q(V) curves."""
import argparse
import csv
import hashlib
import json
from pathlib import Path
import re
import shutil
import subprocess
from concurrent.futures import ThreadPoolExecutor
from window_audit import audit
from gate_network_windows import COLUMNS

def rewrite(deck,method):
    pat=r'(?m)^B(q\w+) (\S+) 0 V=\{([^\n]+)\}\nC\1 \2 (\S+) 1p\nV\1 \4 0 0\nF\1 (\S+) (\S+) V\1 1$'
    def replace(m):
        key,node,expression,probe,p,n=m.groups()
        if method=='native':return f"C{key} {p} {n} Q='1e-12*({expression})'"
        if method=='scaled':drive=f'B{key} {node} 0 V={{1e-3*({expression})}}'
        else:
            # 1 nF / 200 S = 5 ps. Finite bandwidth is explicit in the evidence.
            drive=f'B{key} 0 {node} I={{200*(1e-3*({expression})-v({node}))}}'
        return f'{drive}\nC{key} {node} {probe} 1n\nV{key} {probe} 0 0\nF{key} {p} {n} V{key} 1'
    out,total=re.subn(pat,replace,deck)
    if total not in (2,4):raise ValueError(('charge branches',total))
    return out

def run(job,a):
    variant,case=job;target=a.out/variant/case.parent.name/case.name;target.mkdir(parents=True,exist_ok=True)
    deck=rewrite((case/'trial.cir').read_text(),variant);(target/'trial.cir').write_text(deck)
    for f in ('.spiceinit','vendor.lib'):shutil.copyfile(case/f,target/f)
    with (target/'solve.log').open('wb') as log:rc=subprocess.run([a.spice,'-b','trial.cir'],cwd=target,stdout=log,stderr=subprocess.STDOUT,timeout=1800).returncode
    text=(target/'solve.log').read_text(errors='replace')
    j=dict(form=variant,case=case.name,drive=case.parent.name,solve='incomplete',deck_sha256=hashlib.sha256(deck.encode()).hexdigest())
    if not rc and not re.search(r'aborted|timestep too small|^Error:',text,flags=re.I|re.M):
        cycles=audit(target);j.update(solve='measured',cycles=len(cycles),rail_min_V=min(r[5] for r in cycles),rail_max_V=max(r[6] for r in cycles),on_min_ns=min(r[2] for r in cycles),off_min_ns=min(r[3] for r in cycles))
        with (target/'cycles.csv').open('w') as f:w=csv.writer(f,lineterminator='\n');w.writerow(COLUMNS);w.writerows(cycles)
    (target/'result.json').write_text(json.dumps(j,indent=2)+'\n')
    return j
if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('src',type=Path);p.add_argument('out',type=Path);p.add_argument('--spice',default='ngspice');p.add_argument('--forms',nargs='+',default=['scaled','native','finite5ps']);p.add_argument('--jobs',type=int,default=3);p.add_argument('--focus',action='store_true');a=p.parse_args()
    cases=[f.parent for f in sorted(a.src.glob('*/*/trial.cir')) if not a.focus or (f.parent.parent.name.startswith('direct') and f.parent.name.startswith('16-'))]
    with ThreadPoolExecutor(a.jobs) as pool:r=list(pool.map(lambda j:run(j,a),[(form,case) for form in a.forms for case in cases]))
    (a.out/'summary.json').write_text(json.dumps(r,indent=2)+'\n')
