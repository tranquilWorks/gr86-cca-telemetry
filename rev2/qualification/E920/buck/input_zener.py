"""A24 and C24 comparator-clamp stresses with uncertainty at both current anchors."""
from concurrent.futures import ProcessPoolExecutor
from itertools import product
import os,sys
from pathlib import Path
from inlet import write,require
import input_derate as derate
import protection,enabled,rebuild

BINS={'A':(23.76,24.24),'C':(22.80,25.60)}


def trials():
    cases=list(protection.cases())
    # Retain low and high clamps, both permitted slope coefficients,
    # leakage and end-of-life assumptions at directly imposed inputs.
    for kind,temp,index,curr,corner in product(('A','C'),(-55.,25.,150.),(60,96,97,98,99),
                                              (1.,5.),(-1,1)):
        v=BINS[kind][int(corner>0)]
        alpha=22. if (temp-25.)*corner>=0 else 18.4
        # Nominal voltage is specified at 5 mA. The line through that
        # point using rdif at 1 or 5 mA is only a sensitivity.
        resistance=220. if curr==1 else 30.
        anchor=v+alpha*(temp-25.)*.001
        offset=anchor-resistance*.005
        trial=list(cases[index])
        if index==60:trial[2],trial[6],trial[7],trial[9],trial[11]=64,800,.025,.8,.10
        yield kind,temp,index,curr,corner,anchor,alpha,resistance,offset,trial


def solve(job):
    folder,i,spec=job
    kind,temp,index,curr,corner,anchor,alpha,resistance,offset,trial=spec
    # Deliberately retain the full 1 uA projection at elevated leakage.
    # The 50 nA maximum is tabulated at 16.8 V and 25 C only.
    leak=.05 if temp==25 else 1.
    with derate.bias(*derate.GATE):
        original=protection.follower
        def altered(*args):
            s=original(*args)
            old='B122 BIAS 0 I={max((v(BIAS)-25.6)/70,0)}'
            require(s.count(old)==1,'D122 gate branch')
            return s.replace(old,f'''B122 BIAS 0 I={{max((v(BIAS)-{offset})/{resistance},0)+{leak}u*clip(v(BIAS)/1.8,0,1)}}
C122z BIAS 0 55p''')
        try:
            protection.follower=altered
            r=enabled.solve((folder,i,('zener A or C sensitivity',trial,
               (1.,-1/3.,-1/3.,-1.),2080.,652800.,-.2e-6)))
        finally:
            protection.follower=original
    return dict(grade=kind,ambient=temp,point=index,slope_at_mA=curr,corner=corner,
           Vz_at_5mA=anchor,temp_mV_K=alpha,Rdif_ohm=resistance,intercept_V=offset,
           leakage_uA=leak,Cd_pF=55.,**r)


def run(dest,folder):
    rebuild.pins()
    workers=int(os.environ.get('SD_JOBS','2'))
    require(workers in range(1,5),'1 to 4 workers')
    with ProcessPoolExecutor(max_workers=workers)as pool:
        jobs=[(folder,i,q)for i,q in enumerate(trials())]
        rows=list(pool.map(solve,jobs))
    write(dest/'watch-zener-HOLD.csv',rows)
    for key in BINS:
        q=[r for r in rows if r['grade']==key and r['VIN']<=16]
        print(key,len(q),min(r['absolute_spare_V']for r in q),min(r['active_margin_V']for r in q))


if __name__=='__main__':run(Path(sys.argv[1]),Path(sys.argv[2]))
