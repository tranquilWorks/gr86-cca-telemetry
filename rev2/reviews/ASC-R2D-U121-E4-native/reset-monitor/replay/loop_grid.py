"""Test independent damping resistors, capacitor ESR and branch inductances on the native netlist."""
import argparse, cmath, csv, gzip, itertools, json, math, shutil, subprocess
from pathlib import Path
from native import read, value, verify
from stability import S, A, F


def run(a):
    parts=read(a.xml);verify(parts,json.loads(a.contract.read_text()))
    v=lambda r:value(parts,r)
    if a.mode==0 and (v('R174')!=v('R175') or parts['R174'][2]['2']==parts['R175'][2]['2']):
        raise ValueError('separate and identical damper values required')
    if a.mode and 'R175' in parts:raise ValueError('use common mode only for the single-damper schematic')
    a.out.mkdir(parents=True,exist_ok=True)
    variations=list(itertools.product([.9775,1.0225],[.65,1.25],[.95,1.25],[.945,1.055],[.9775,1.0225]))
    vals=[v(k) for k in ('R124','C125','C126','C138','R133')]
    with (a.out/'controller.dat').open('w') as out:
        for scales in variations:
            rc,cc,ch,cf,rf=[x*y for x,y in zip(vals,scales)]
            for freq,s,amp in zip(F,S,A):
                yi=1/(v('R122')+1/(1/.275+1/v('R129')+s*v('C130')))+1/(v('R135')+v('R150'))+1/v('R171')+1/(rf+1/(s*cf))
                yf=1/(rc+1/(s*cc))+s*ch
                ground=sum(1/v(k) for k in ('R123','R132','R136','R172','R173'))
                monitor=1/(v('R141')+1/(s*v('C140')))
                ea=(amp-5*yf)/(1+5*(yf+monitor))
                h=ea*yi/(yi+ground+(1+ea)*yf)*cmath.exp(-s*(.5/830507.8+150e-9))
                print(freq,h.real,h.imag,file=out)
    values=[v('L121'),v('R142'),v('C131'),sum(v(k) for k in ('C127','C128','C149','C150')),v('C401'),sum(v(k) for k in ('C1401','C1402','C1408')),v('C162')*.8+11e-6,v('R174')]
    (a.out/'values.dat').write_text(' '.join(map(str,values)))
    exe=(a.out/'loop_grid').resolve()
    subprocess.run(['c++','-O3','-std=c++17',str(Path(__file__).with_name('loop_grid.cpp')),'-o',str(exe)],check=True)
    raw=a.out/'stages.csv'
    stats=subprocess.check_output([str(exe),str(a.out/'controller.dat'),str(a.out/'values.dat'),str(raw),str(a.mode)],text=True).split()
    with raw.open() as f:
        p=g=None
        for row in csv.DictReader(f):
            if p is None or float(row['min_phase_deg'])<float(p['min_phase_deg']):p=row
            if g is None or float(row['min_gain_dB'])<float(g['min_gain_dB']):g=row
    summary=dict(rows=int(stats[0]),failures=int(stats[1]),minimum_phase_deg=float(stats[2]),minimum_gain_dB=float(stats[3]),phase_case=p,gain_case=g,compensation_profiles=variations)
    (a.out/'summary.json').write_text(json.dumps(summary,indent=2)+'\n')
    with raw.open('rb') as f,(a.out/'stages.csv.gz').open('wb') as out,gzip.GzipFile(fileobj=out,mode='wb',filename='',mtime=0) as gz:shutil.copyfileobj(f,gz)
    print(*stats)


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    for k in ('xml','contract','out'):p.add_argument(k,type=Path)
    p.add_argument('--mode',type=int,choices=[0,1,2],default=0,help='0 separate dampers; 1 common damper; 2 common damper, ESR >=10 mOhm and zero damper lead inductance')
    run(p.parse_args())
