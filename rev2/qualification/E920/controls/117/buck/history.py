"""Reproduce the unmodified 32-row E9.18 SD overlay, then paired quiet trials."""
from concurrent.futures import ThreadPoolExecutor
import csv
import os
from pathlib import Path
import subprocess
import sys
from inlet import HERE,require,write


def compare(src,dest,folder):
    cases=[q for q in csv.DictReader(open(src/'stimuli.csv')) if q['study']=='service_study']
    require(len(cases)==32,'original overlay')
    folder.mkdir(exist_ok=True,parents=True)
    loaded=subprocess.run([sys.executable,'-B','-c','import recorder;print(recorder.harness())'],cwd=src,text=True,check=True,stdout=subprocess.PIPE).stdout
    rows=[]
    for reduction in (0,30):
        tests=[dict(x,study='1X',sd_edge=1960) for x in cases if not reduction]
        u=next(q for q in cases if q['case']=='upperLowC16')
        tests.extend(dict(u,study='1X',sd_edge=1960,case=f'upperLowC16_{ns}_{ohm}',maxstep_us=ns/1000,
                        Rpoly_plus_link_ohm=ohm)for ns,ohm in [(100,.057),(10,.098),(10,.057)])
        path=folder/'test.cpp'
        code=loaded if not reduction else loaded.replace('(.240+.230+rush)','(.210+.230+rush)')
        path.write_text(code)
        b=folder/'old'
        subprocess.run([os.environ.get('CXX','g++'),'-std=c++17','-O3','-ffp-contract=off',path,'-o',b],check=True)
        def solve(q):
            p=folder/q['case']
            p.mkdir(exist_ok=True)
            write(p/'s.csv',[q]);subprocess.run([b,p/'s.csv',p],check=True)
            ph={r['phase']:r for r in csv.DictReader(open(p/'phases-HOLD.csv'))}
            r=next(csv.DictReader(open(p/'runs-HOLD.csv')))
            return dict(case=q['case'],delayed_mA=reduction,ESR_ohm=q['Rpoly_plus_link_ohm'],ns=1000*float(q['maxstep_us']),IL_A=r['peak_A'],input_mA=ph['charge']['load_peak_mA'],cuts=r['limit_hits'],recording=r['recording'],winding_ok=float(r['peak_A'])<=1.25)
        with ThreadPoolExecutor(max_workers=int(os.environ.get("EN_JOBS","3"))) as pool:
            rows.extend(pool.map(solve,sorted(tests,key=lambda q:float(q['maxstep_us'])/(2 if float(q['dip_V']) else 1))))
    write(dest/'history-HOLD.csv',rows)
if __name__=='__main__':
    compare(HERE.parents[1]/'E918/buck',Path(sys.argv[1]),Path(sys.argv[2]))
