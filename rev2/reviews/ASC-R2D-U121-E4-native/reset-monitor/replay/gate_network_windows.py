"""Apply a trial gate network to the original powered fixtures and audit the resulting cycles."""
import argparse
import csv
import hashlib
import json
import re
import shutil
import subprocess
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from window_audit import audit

COLUMNS='start_us period_ns high_ns low_ns VIN_min_V TP122_min_V TP122_max_V FB_mVpp BST_min_V peak_winding_A'.split()

def once(deck,pattern,replacement):
    result,count=re.subn(pattern,replacement,deck,flags=re.M)
    if count!=1:raise ValueError(pattern)
    return result

def solve(source,dest,resistance,step,method,spice,low_resistance=None,low_gate_pF=0.0):
    dest.mkdir(exist_ok=True,parents=True)
    original=(source/'trial.cir').read_text()
    deck=original
    low_resistance=resistance if low_resistance is None else low_resistance
    if resistance or low_resistance:
        for side,pin,gate in [('h','ho','gh'),('l','lo','gl')]:
            ohms=resistance if side=='h' else low_resistance
            if not ohms:continue
            buffer='bufgate'+side
            deck=once(deck,f'^R{gate} {pin} {gate} 1.7$',f'R{gate} {buffer} {gate} 1.7\nRturn{side} {pin} {buffer} {ohms}\nDoff{side} {buffer} {pin} trial_discharge')
        deck=once(deck,r'^\.options', '.model trial_discharge D(Is=5n N=1.08 Rs=.5 Cjo=12p)\n.options')
    if low_gate_pF:
        # External capacitor attaches to the gate pad before the die's series resistance.
        pin='bufgatel' if low_resistance else 'lo'
        deck=once(deck,r'^\.options',f'Ctrialsink {pin} ls {low_gate_pF}p\n.options')
    if '@supper[i]' not in deck:
        deck=once(deck,r'^(.save .*)$',r'\1 @supper[i] @slower[i] v(sw) v(ls)')
        deck=once(deck,r'^(wrdata closed.dat .*) v\(gh,sw\) v\(gl,ls\)$',r'\1 v(vin,sw) @supper[i] v(sw,ls) @slower[i] v(gh,sw) v(gl,ls)')
    deck=once(deck,r'^\.tran \S+ 420u 380u \S+ uic',f'.tran {step/2:g}n 420u 380u {step:g}n uic')
    deck=once(deck,r'(\.options )method=\w+',r'\g<1>method='+method)
    (dest/'trial.cir').write_text(deck)
    for name in ('.spiceinit','vendor.lib'):shutil.copyfile(source/name,dest/name)
    result=dict(case=source.name,group=dest.parent.name,resistor_ohm=resistance,lower_resistor_ohm=low_resistance,lower_external_cap_pF=low_gate_pF,solver=method,max_step_ns=step,source_sha256=hashlib.sha256(original.encode()).hexdigest(),trial_sha256=hashlib.sha256(deck.encode()).hexdigest(),solve='incomplete')
    with (dest/'solve.log').open('wb') as f:
        rc=subprocess.run([spice,'-b','trial.cir'],cwd=dest,stdout=f,stderr=subprocess.STDOUT,timeout=2400).returncode
    log=(dest/'solve.log').read_bytes()
    if rc==0 and not re.search(rb'timestep too small|aborted|^Error:',log,re.M|re.I):
        with (dest/'closed.dat').open() as f:
            fields=f.readline().split()
            indices=[fields.index('v(gh,sw)'),fields.index('v(gl,ls)')]
            end=vg=0
            for line in f:
                vals=line.split();end=float(vals[0]);vg=max(vg,*[abs(float(vals[i])) for i in indices])
        if end>=419.99e-6:
            cycles=audit(dest)
            with (dest/'cycles.csv').open('w') as f:
                w=csv.writer(f,lineterminator='\n');w.writerow(COLUMNS);w.writerows(cycles)
            lo=lambda i:min(r[i] for r in cycles)
            hi=lambda i:max(r[i] for r in cycles)
            hz=len(cycles)/sum(r[1] for r in cycles)*1e9
            result.update(solve='measured',cycles=len(cycles),Hz=hz,on_min_ns=lo(2),on_max_ns=hi(2),off_min_ns=lo(3),rail_min_V=lo(5),rail_max_V=hi(6),FB_min_mVpp=lo(7),BST_min_V=lo(8),peak_winding_A=hi(9),max_abs_VGS=vg,passed=(hz<=1e6 and lo(2)>50 and hi(2)<=1000 and lo(3)>=200 and lo(5)>=4.9 and hi(6)<=5.1 and lo(7)>=12 and lo(8)>0 and hi(9)<3.7 and vg<=10))
    (dest/'result.json').write_text(json.dumps(result,indent=2)+'\n')
    return result

def main(a):
    jobs=[]
    for family in ('powered','clock'):
        for group in sorted((a.work/('balanced-'+family)).iterdir()):
            if not group.is_dir() or group.name.startswith('retry'):continue
            for cir in sorted(group.glob('*/trial.cir')):
                if a.focus and (family!='clock' or group.name!='locked' or cir.parent.name not in ('16-3.3-3.3-0.503-0.04-0.15-420','8-3.267-3.135-0.503-0.16-0.99-420')):continue
                jobs.append((cir.parent,a.out/(family+'-'+group.name)/cir.parent.name))
    if len(jobs)!=(2 if a.focus else 30):raise ValueError('unexpected fixture count')
    with ThreadPoolExecutor(a.jobs) as workers:
        rows=list(workers.map(lambda job:solve(*job,a.ohms,a.step,a.method,a.spice,a.low_ohms),jobs))
    with (a.out/'windows.csv').open('w') as f:
        w=csv.DictWriter(f,fieldnames=list(dict.fromkeys(k for r in rows for k in r)),lineterminator='\n')
        w.writeheader();w.writerows(rows)
if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('work',type=Path);p.add_argument('out',type=Path);p.add_argument('--spice',default='ngspice')
    p.add_argument('--method',choices=['trap','gear'],default='trap');p.add_argument('--ohms',type=float,default=22)
    p.add_argument('--low-ohms',type=float,help='Override the low-side turn-on resistor')
    p.add_argument('--step',type=float,default=2);p.add_argument('--jobs',type=int,default=4);p.add_argument('--focus',action='store_true')
    main(p.parse_args())
