"""Matched diagnostics of substituted parts and conditional charger histories."""
import os,csv,lzma
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from dataclasses import asdict
from itertools import groupby
from operator import itemgetter
from pathlib import Path
import matrix,series,sites,focus,bounds,precision,resistor
from matrix import HERE,sim,assess,write,require

SETS={'matrix':matrix,'sites':sites,'focus':focus,'series':series,'precision':precision}
SUPPORT={'delay':bounds.delay,'supervisor':bounds.supervisor,'retained':bounds.charge,
         'resistance':resistor.resistance,'pulse':resistor.pulse,'rise':resistor.rise,
         'ratings':bounds.rated,'recovery':bounds.recovery, 'chatter':bounds.chatter}
ARCHIVE='events-HOLD.csv.xz'
OUTPUTS=[k+'-HOLD.csv' for k in ['cases','slices','witness']+list(SUPPORT)]+[ARCHIVE]

def choose(name):
    series.active(False)
    if name!='matrix':SETS[name].active(True)

def runs():
    seen=set()
    for group,module in SETS.items():
        choose(group)
        for i,s in enumerate(module.selections()):
            require(s.name not in seen,'repeated label '+s.name)
            seen.add(s.name)
            yield group,i,s

def ranked(group,s,raw):
    records=[assess.check_row(row,item,s) for row,item in zip(raw,sim.trials(s),strict=True)]
    upper=assess.reduce_rows(records)
    summary=dict(panel=group,**asdict(s),**upper)
    masks=s.name.split('_')
    bits=5 if group=='precision' else int(masks[-2] if group=='matrix' else masks[-1] if group=='focus' else masks[2] if group=='series' else masks[1])
    coil=int(masks[-1])*.01 if group=='series' else 0.
    summary.update(mask=bits,L415_uH=coil)
    slices=[]
    key=itemgetter('path','C409_uF')
    for (path,cap),values in groupby(sorted(records,key=key),key):
        a=list(values)
        sample=min(a,key=itemgetter('margin_mA'))
        roll=assess.reduce_rows(a)
        slices.append(dict(name=s.name,panel=group,mask=bits,C408_uF=s.C408,C411_uF=s.C411,C151_uF=s.ycer-.077,
                C175_uF=s.c175,R415_ohm=s.R415,L415_uH=coil,ESR408=s.ESR408,ESR411=s.ESR411,
                C162_mOhm=s.esrY*1000,I162_mA=s.leakage*1000,X_uF=s.xcap,I3_mA=1000*s.logic,
                pp_A=s.triangle,path=path,C409_uF=cap,peak_time_us=sample['peak_us'],
                worst_lag_us=sample['lag_us'],worst_gap_us=sample['gap_us'],**roll))
    return summary,slices

def read(file):
    with file.open() as f:return list(csv.DictReader(f))

def reduce(dest,records,archive=False):
    cases=[];scores=[];witness=[]
    target=None
    if archive:target=lzma.open(dest/ARCHIVE,'wt',newline='',preset=1)
    writer=None
    try:
        for (group,i,s),(name,base,rows) in zip(runs(),records,strict=True):
            require(s.name==name,'profile order')
            choose(group)
            profile,items=ranked(group,s,rows)
            cases.append(profile)
            scores.extend(items)
            if archive:
                prefix=base/(f'{s.width}-{s.foil}-{s.timing}-{s.amplitude}-rms')
                deck=base/s.name/'0'
                if writer is None:
                    writer=csv.DictWriter(target,fieldnames=list(rows[0]),lineterminator='\n')
                    writer.writeheader()
                writer.writerows(rows)
            else:
                prefix,deck,_=sim.build(s,dest/group,False)
            witness.append(dict(panel=group,name=name,**sim.seed(prefix,deck)))
    finally:
        if target:target.close()
    write(dest/'cases-HOLD.csv',cases)
    write(dest/'slices-HOLD.csv',scores)
    write(dest/'witness-HOLD.csv',witness)
    for key,fn in SUPPORT.items():write(dest/(key+'-HOLD.csv'),list(fn()))
    return cases,scores

def collect(dest,find):
    return reduce(dest,((s.name,find(group,i),read(find(group,i)/s.name/'out.csv'))
              for group,i,s in runs()),True)

def replay(dest,workers):
    def find(group,i):return dest/'raw'/group/str(i%workers)
    if workers>1:
        with ProcessPoolExecutor(max_workers=workers)as pool:
            list(pool.map(work,[(dest,j,workers) for j in range(workers)]))
    else:work((dest,0,workers))
    return collect(dest,find)

def work(arg):
    dest,j,workers=arg
    for group,i,s in runs():
        if i%workers==j:sim.simulate(s,dest/'raw'/group/str(j))

def readback(dest):
    with lzma.open(HERE/ARCHIVE,'rt') as f:
        return reduce(dest,((name,None,list(rows)) for name,rows in groupby(csv.DictReader(f),itemgetter('name'))))

def architecture():
    a=(bounds.ROOT/'operator/rails.py').read_text()
    require('valid-max(pg,raw)+2*skew<=100' in a and 'first+epoch+window+2*q<=2000000000' in a,
            'GNSS acceptance path')
    require('t+dt<=1500000' in a and '3000+q<=g["r415_min_mohm"]' in a and
            'g["r415_max_mohm"]<=3700-q' in a,'on limits')
    data=bounds.load('auxiliary/U406-truth-HOLD.csv')
    require(len(data)==8 and all(r['Y']==str(int(r['A_RAW'])*int(r['C_PG']))
            for r in data if r['B_tie']=='0'),'wired AND')
    rows=bounds.load('auxiliary/U406-switch-HOLD.csv')
    subset=[r for r in rows if float(r['VCC'])>=3. and float(r['ground_V'])==.03 and
            float(r['load_pF'])<=50. and float(r['slope_uncertainty_ns'])<=10.]
    require(len(subset)==20 and max(max(float(r[k]) for k in ('GPS_EN_2V_ns','GPS_EN_point4_ns'))
             for r in subset)<100.,'active transition reference')
    return max(float(r['GPS_EN_2V_ns']) for r in subset),max(float(r['GPS_EN_point4_ns']) for r in subset)
