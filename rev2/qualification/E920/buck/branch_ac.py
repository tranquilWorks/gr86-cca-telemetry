"""Search long copper branches for gain-margin loss in the installed plant."""
import os
from pathlib import Path
from itertools import product
from concurrent.futures import ProcessPoolExecutor
import sys
from loop import measure,plant,contour
from installed import passes
from inlet import write


def inputs():
    for ff in (33,39,47,68):
        for t in ('service','short R'):
            for tx,x,g,xl,gl,xr,f in product((.03666,.04534),(6.65,16.44,24,31.2),
                 (3.5,9.,15.6),(0,40,60,80),(0.,40.,80.),
                 ((.010,.035,.110) if t=='service'else (.001,)),(440000,500000,560000)):
                b=(13.2,288,28,x,376,8.127,tx,.141,7.7,16,.065,xr,.08,g,2.135,
                   .010 if t=='service' else .001,.96,.001,.001,.5,.3,.003,.004,xl,gl,0,0,.5)
                yield (t,ff),ff*1.06,b,.098,None,f,20,1.2,1.
        for x,g,xr,gr,al,l in product((6.65,31.2),(3.5,9.,15.6),(.010,.110),
                   (.010,.1055),(2.135,9.516),(0.,80.)):
            b=(102.96,288,68.64,x,376,8.127,.03666,.141,7.7,16,.065,xr,.08,
                    g,al,gr,.96,.001,.001,2.,1.,.003,0.,l,l,l,l,.5)
            yield ('high C',ff),ff*.94,b,.04418,None,440000,20,.8,1.


def trial(args):
    label,*parameters=args
    b=parameters[1]
    q=measure(*parameters)
    q['RHP_at_plus6dB']=contour(plant(*parameters),parameters[4],scale=10**(6/20))[1]
    return label,dict(rTX=b[6],x_ESR=b[11],gps_C=b[13],analog_C=b[14],gps_R=b[15],
             x_nH=b[23],gps_nH=b[24],**q,within=passes(q))


def run(dest):
    groups={}
    with ProcessPoolExecutor(max_workers=int(os.environ.get('AC_JOBS','2'))) as pool:
        for k,(label,r) in enumerate(pool.map(trial,inputs(),chunksize=16)):
            groups.setdefault(label,[]).append(r)
            if k%500==0:print(k,label,flush=True)
    rows=[]
    for (tag,ff),tests in groups.items():
        head=dict(case=tag,nominal_pF=ff,count=len(tests),misses=sum(not r['within']for r in tests))
        for key,op in (('PM_deg',min),('clockwise_dB',min),('fc_over_fsw',max)):
            subset=[r for r in tests if r[key]is not None]
            if subset:rows.append(dict(**head,extreme=key,**op(subset,key=lambda r:r[key])))
        rows.extend(dict(**head,extreme='miss',**q)for q in tests if not q['within'])
    write(dest/'branch-ac-HOLD.csv',rows)


if __name__=='__main__':
    run(Path(sys.argv[1]))
