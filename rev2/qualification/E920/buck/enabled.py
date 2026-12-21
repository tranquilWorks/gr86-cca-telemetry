"""R126 independent component, charge, bias, retry and derating regressions.

All results are conditional. The local input waveform is imposed in the
forced tests; coupled.py separately solves the loaded inlet.
"""
from concurrent.futures import ProcessPoolExecutor
from itertools import product
from pathlib import Path
import os
import sys
from inlet import HERE, require, write
import protection


C132_PF=1500
C135_PF=22
C134_PF=1000
C141_PF=1000

def tests():
    # The reviewed case uses .8 V threshold, cold-to-hot KP probes and
    # 64 us on the positive tail. Cross both R signs, including 4% allowance
    # beyond the inherited 2.5% board challenge. Treat C132 as 1% C0G plus
    # 1% additional, the other three C0G as 5% plus 1% each.
    cases=list(protection.cases())
    high=list(cases[60])
    high[2],high[6],high[7],high[9]=64,800,.0125,.8
    for r6,kp in product((2255.,2050.),(.06,.10)):
        trial=high[:]
        trial[11]=kp
        yield 'upper regression',trial,(1,-1,-1,-1),r6,663000.,0.
    for idx in (60,101,105,172,190,201):
        cfg=cases[idx]
        if idx==60:
            cfg=high[:]
            cfg[7],cfg[11]=.05,.10
        for cap,s,t in product(product((-1,1),repeat=4),(-1,1),(-1,1)):
            yield 'factorial',cfg,cap,2000*(1+.04*s),680000*(1+.04*t),-.2e-6 if s>0 else .2e-6
    # Separate the deglitch/sink pairing. Vary differential charge and
    # threshold independently around the largest positive tail, then
    # reapply power through retained POR bias. No <3.5 V samples dropped.
    for fall,(mos,vt,leak),delay,kp in product((64,64.5,65,70,76,80),
           (('typ',.8,0.),('typ',1.4,30.e-6),('double',2.4,30.e-6),
            ('junction',.8,30.e-6),('junction',2.4,0.)),
           (9.9,20.),(.04,.10)):
        cfg=['tail',16,fall,1,1.,delay,800,.05,mos,vt,leak,kp,.003,0]
        yield 'tail',cfg,(1,-1,-1,-1),2080.,652800.,-.2e-6
    for retry,(start,bank),vt,kp in product((1,15,50,200),((8,.35),(16,1.56)),(.8,2.4),(.04,.1)):
        cfg=['fast retry',start,start/.25,1,bank,20,start/.020,.05,
             'junction',vt,30.e-6,kp,.010,retry]
        yield 'fast retry',cfg,(-1,1,1,1),1920.,707200.,.2e-6


def install(block,cap,r6,r0,input_bias):
    lines=block.splitlines()
    parts={}
    for ref,base,drift,d in zip(('C132','C134','C135','C141'),(C132_PF,C134_PF,C135_PF,C141_PF),
                                (.02,.06,.06,.06),cap,strict=True):
        parts[ref]=base*(1+d*drift)
    parts.update(R126=r6,R140=r0)
    for ref,value in parts.items():
        found=[i for i,s in enumerate(lines) if s.startswith(ref+' ')]
        require(len(found)==1,ref)
        j=found[0]
        lines[j]=lines[j].rsplit(' ',1)[0]+' '+str(value)+('p' if ref[0]=='C' else '')
    lines=[s for s in lines if not s.startswith('Ben ')]
    lines.append(f'Ben EN 0 I={{{input_bias}*clip(v(VIN5),0,1)}}')
    return '\n'.join(lines)+'\n',parts


def solve(job):
    base,i,(kind,case,cap,ra,rb,leak)=job
    folder=base/str(i)
    folder.mkdir(parents=True,exist_ok=True)
    original=protection.follower
    values={}
    def wrapper(*a):
        block,parts=install(original(*a),cap,ra,rb,leak)
        values.update(parts)
        return block
    protection.follower=wrapper
    try:
        row,_=protection.ramp(folder,i,case)
    finally:
        protection.follower=original
    (folder/'forced.txt').unlink()
    return dict(group=kind,**{r+('_ohm' if r[0]=='R' else '_pF'):x for r,x in values.items()},
                EN_bias_nA=1e9*leak,**row)


def run(dest,folder):
    write(dest/"thresholds4-HOLD.csv",protection.limits(.04))
    jobs=[(folder,i,c) for i,c in enumerate(tests())]
    with ProcessPoolExecutor(max_workers=int(os.environ.get('EN_JOBS','2')))as pool:
        rows=list(pool.map(solve,jobs))
    write(dest/'independent-EN-HOLD.csv',rows)
    for r in rows:
        if r['absolute_spare_V']<0 or r['active_margin_V']<0 or r['EN_before_release']>.3:
            print(r['group'],r['row'],r['absolute_spare_V'],r['active_margin_V'],r['EN_before_release'])


if __name__=='__main__':
    run(Path(sys.argv[1]),Path(sys.argv[2]))
