"""Late RUN_DIV displacement budget, with no comparator glitch suppression credit.

At a chosen observation time bound every later sampled value, including
the linearly interpolated leading edge. This is an additional calculation
on the original decks. Keep the timer and return stresses separately.
"""
from concurrent.futures import ProcessPoolExecutor
import argparse
import csv
from hashlib import sha256
from itertools import product
import os
from pathlib import Path
import subprocess
import tempfile

from prereg import E, digest, save
from retrigger import netlist, challenges, offsets, COMP, MR_TO_OFF, SECURE

OUT='si/reset-envelope-HOLD.csv'
BASIS='checks/si/reset-retrigger-HOLD.csv'
FIELDS=('case','R164_sign','Cgd_pF','total_pF','R831_drift_pct','dt_ns','stack')
RESERVE=(0,100,250,500,1000)
SHIFT=dict(offsets())


def schedule():
    for mode,mutual,low in challenges():
        for a in product([27,59],[-1,1],[100.,157.],
                         [low,35.,45.,52.54,53.54,60.,70.,78.5],[2.5,5.],[10.,2.5]):
            yield a+(mode,mutual)


def deck(s):
    c,rg,cgd,total,age,dt,mode,m=s
    return netlist(c,rg,cgd,total,m,age,dt,None,SHIFT).split('.end\n')[0]+f""".control
set wr_singlescale
set numdgt=14
run
wrdata levels.raw v(raw{c}) v(input{c})
quit
.endc
.end
"""


def window(t,v,start):
    import numpy as np
    i=int(np.searchsorted(t,start))
    assert 0<i<len(t)
    return max(float(np.interp(start,t[i-1:i+1],v[i-1:i+1])),float(v[i:].max()))


def evaluate(s):
    import numpy as np
    body=deck(s)
    with tempfile.TemporaryDirectory() as z:
        (Path(z)/'stress.cir').write_text(body)
        proc=subprocess.run([os.environ['NGSPICE'],'-n','-b','stress.cir'],cwd=z,
                            text=True,timeout=120,check=True,capture_output=True)
        assert 'aborted' not in proc.stdout+proc.stderr
        t,raw,level=np.loadtxt(Path(z)/'levels.raw',unpack=True)
    assert np.isfinite([t,raw,level]).all() and len(t)>149000/s[5]
    time=t*1.e6
    assert time[0]<1.e-3 and abs(time[-1]-150.)<1.e-7
    steps=np.diff(time)*1000.
    assert 0.<steps.min() and steps.max()<=s[5]+1.e-5
    edges=np.where((raw[:-1]>2.523)&(raw[1:]<=2.523))[0]
    assert len(edges)
    i=int(edges[0])
    anchor=time[i]+(2.523-raw[i])*(time[i+1]-time[i])/(raw[i+1]-raw[i])
    assert 85.<anchor<117.
    result=dict(zip(FIELDS,s[:-1],strict=True))
    result.update(deck_sha256=sha256(body.encode()).hexdigest(),samples=len(time),
                  anchor_us=float(anchor),last_us=float(time[-1]),status='HOLD')
    deadline=anchor+(20.-COMP-MR_TO_OFF)
    for extra in RESERVE:
        start=deadline-extra*.001
        headroom=(SECURE-window(time,level,start))*1.e3
        result[f'available_{extra}ns_mV']=headroom
    return result


def normalize(r):
    return tuple(round(float(r[k]),9) if k!='stack' else r[k] for k in FIELDS)


def audit(rows,original):
    old={normalize(r):r for r in original if float(r['offset_ns'])==0.}
    assert len(old)==192
    assert len(rows)==512 and list(map(normalize,rows))==[normalize(dict(zip(FIELDS,s[:-1],strict=True))) for s in schedule()]
    coarse={}
    diff=[]
    linked=0
    groups={}
    for r,s in zip(rows,schedule(),strict=True):
        case,rg,cgd,c,age,dt,kind,cc=s
        assert r['deck_sha256']==sha256(deck(s).encode()).hexdigest()
        assert r['status']=='HOLD' and int(r['samples'])>149000/dt
        assert 85.<float(r['anchor_us'])<117. and float(r['last_us'])==150.
        budgets=[float(r[f'available_{x}ns_mV']) for x in RESERVE]
        assert budgets==sorted(budgets,reverse=True) and all(-500.<v<300. for v in budgets)
        key=s[:5]+s[6:]
        if dt==10.:
            coarse[key]=budgets
        else:
            prior=coarse.pop(key)
            diff.extend(abs(a-b) for a,b in zip(prior,budgets,strict=True))
        if normalize(r) in old:
            other=old[normalize(r)]
            assert abs(float(other['anchor'])*1.e6-float(r['anchor_us']))<=.0001
            for label,motion in SHIFT.items():
                # Late extrema vs last crossing from the earlier independent calculation.
                assert (budgets[0]>motion*1000.)==(float(other[label+'_guard_us'])>0.),(r,label)
                linked+=1
        tag='spec' if c<=52.54 and cgd<=100. else 'stress'
        for name in ('all',tag,f'{int(cgd)}pF Cgd, {c:.3f}pF load'):
            g=groups.setdefault(name,[])
            g.append(budgets)
    assert linked==1152 and not coarse and len(diff)==1280
    change=max(diff)
    print('max mesh difference mV',change,flush=True)
    assert change<.2
    summary={g:{str(t):min(x[i] for x in items) for i,t in enumerate(RESERVE)}
             for g,items in groups.items()}
    print('Unidirectional mV',summary['spec'],summary['all'],flush=True)
    limit=SHIFT['flood_independent']*1.e3
    assert summary['spec']['0']>limit>summary['all']['0']>SHIFT['air_independent']*1.e3
    return dict(rows=len(rows),correlated_signs=linked,max_dt_change_mV=round(change,7),
                gate_us=20,comparator_us=COMP,downstream_us=MR_TO_OFF,
                extra_timing_ns_to_limit_mV=summary,status='HOLD')


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--simulate',action='store_true')
    p.add_argument('--write',action='store_true')
    p.add_argument('--jobs',type=int,default=2)
    opt=p.parse_args()
    assert __debug__ and opt.jobs>=1 and (opt.simulate or not opt.write)
    if opt.simulate:
        # Endpoints alone miss a peak after the timing boundary.
        import numpy as np
        t=np.array([0.,1.,2.,3.])
        y=np.array([4.,1.,2.,0.])
        assert window(t,y,.5)==2.5 and window(t,y,.8)==2. and window(t,y,1.5)==2.
        assert 'ngspice-39' in subprocess.check_output([os.environ['NGSPICE'],'-v'],text=True)
        with ProcessPoolExecutor(max_workers=opt.jobs) as pool:
            table=list(pool.map(evaluate,schedule()))
        save(OUT,table,opt.write)
    with (E/'checks'/OUT).open() as f,(E/BASIS).open() as g:
        grouped=audit(list(csv.DictReader(f)),csv.DictReader(g))
    names=('cad/GR86_Rev1.kicad_pcb','checks/'+OUT,BASIS,'design/quiet.py',
        'design/retrigger.py','design/threshold.py','checks/si/reset-field-HOLD.csv',
        'auxiliary/RUN-buffer.cir','auxiliary/RUN-hysteresis-HOLD.csv')
    grouped['inputs']={f:digest(f) for f in names}
    save(OUT.replace('.csv','.json'),grouped,opt.write)


if __name__=='__main__':
    main()
