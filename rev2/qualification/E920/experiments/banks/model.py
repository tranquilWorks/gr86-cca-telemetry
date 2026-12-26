"""Shared support for the optional capacitor-bank study. µs, V, µH, µF, A."""
from collections import defaultdict
from concurrent.futures import ProcessPoolExecutor
import csv
from functools import lru_cache
from hashlib import sha256
from itertools import product
from math import pi
import os
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

HERE = Path(__file__).resolve().parent
E = HERE.parents[1]
AUX = E / 'auxiliary'
sys.path.insert(0, str(AUX))
for key in ('OMP_NUM_THREADS','OPENBLAS_NUM_THREADS','MKL_NUM_THREADS'):
    os.environ[key]='1'
import numpy as np
import remote
remote.np=np
from report import require
from tracking import instrument
import switching as s
from parasitic import tracks, t
import b_sweep
import starting
import inrush

M22, M47 = "MCAST32MSB7226KPNA01","MCASL32MSB7476KPNA01"
LOCAL=("C155","C156","C157","C179")
REMOTE=("C201","C204")
FREQUENCIES=(100,1000,10000,25000,50000,100000,385000,440000,560000,570000,775000,1000000,2000000)
SOURCE_SHA="d8029f8c072291034a159ca571f440b5251219ce12e2d7c7b9711f489641f9d8"
C801_BASE=6.87760634  # issued bank-life-HOLD.csv, 1 h sensitivity, 10 y
BYPASS=(.1,6.4,.1)
COLD=(-55,-40)
LIMITS=(53.,38.,12.)


def read(file):
    with Path(file).open() as f:
        return list(csv.DictReader(f))


def load_bias(path):
    require(sha256(Path(path).read_bytes()).hexdigest()==SOURCE_SHA,"joint impedance source")
    data=read(path)
    out={}
    for r in data:
        k=r["MPN"],int(r["degC"]),float(r["V"]),int(r["Hz"])
        require(k not in out and r['status']=='HOLD',k)
        c=float(r["series_uF"]) if r["series_uF"] else None
        out[k]=complex(float(r['R_mOhm']),float(r['X_mOhm']))*.001,c
    require(len(data)==len(out)==1729,"joint rows")
    return out


def low(data,lo=(),far=(),*,temp=-40,age=.90,small=.60,k801=.80,hz=1000,
        tolerance=.90,bias=3.46):
    # The .90 factor on each large ceramic is tolerance only. The
    # impedance data already include temperature and voltage dependence.
    n22=data[M22,temp,bias,hz][1]
    n47=data[M47,temp,bias,hz][1]
    small_factor=.8*.85*age*small
    chosen=tuple(lo)+tuple(far)
    def cap(k):
        return age*tolerance*(n47 if k in chosen else n22)
    left=[cap(k) for k in LOCAL]
    right=[cap(k) for k in REMOTE]+[C801_BASE*k801]
    left[0]+=BYPASS[0]*small_factor
    right[0]+=BYPASS[1]*small_factor
    sd=cap("C803")+BYPASS[2]*small_factor
    return (*left,*right,sd)


def margin(v):
    return sum(v[:4])-53.,sum(v[4:7])-38.,v[7]-12.


def high(lo=(),far=(),extra=0.,factor=1.56,card=34.788):
    # 88.1 local, 233.392 on-board at 1.56x with 6 large devices. Count
    # every installed small load on the remote side after C201.
    chosen=tuple(lo)+tuple(far)
    def base(k):
        return factor*(47. if k in chosen else 22.)
    left=[base(k) for k in LOCAL]
    left[0]+=.1*1.56
    right=[base(k) for k in REMOTE]+[10.*factor]
    right[0]+=233.392-(6.*22.+10.+.1)*1.56+extra
    return (*left,*right,card)


@lru_cache(None)
def inputs(ac=False):
    return tuple(t.select(ac))


def commands(caps,ac=False,r=19100.,z=1800.,load=5.,sd=None,step=None,custom=None):
    a,b,c,d,e,f,g,h=caps
    near=a+b+c+d
    ratio=tuple(v/near for v in (a,b,c,d))
    cp,cz,cg=tuple(x+load for x in tracks())
    for name,args in t.adjust(inputs(ac) if custom is None else custom,r,z):
        rc,zero,pole,ff=args['setting']
        args.update(setting=(rc,zero+cz,pole+cp,ff),cs=near,cb=e+f+g,cap_split=ratio)
        if sd is not None and args.get('bank',8.)>0:
            args['bank']=h if sd=='self' else float(sd)
        if step is not None:
            args['step']=step
        row,command=s.sample(name,**args)
        parts=command.split()
        require(float(parts[180])==row['feedback_scale'] and abs(sum(map(float,parts[29:32]))-e-f-g)<1e-8,"ports")
        parts[29:32]=map(str,(e,f,g))
        row.update(C201_group=e,C204_group=f,C801_group=g,C801_effective_uF=g)
        row['feedback_scale']/=1.+cg/ff
        parts[180]=str(row['feedback_scale'])
        yield row, ' '.join(parts)


def steps(job):
    exe,cmds=job
    return s.motion(exe,cmds)


def run_steps(pool,exe,cmds):
    pieces=[cmds[i:i+4] for i in range(0,len(cmds),4)]
    return [r for group in pool.map(steps, ((exe,p) for p in pieces)) for r in group]


def launch(tag,bank,css,iss,temp,sign,y,l,f,bias,current=.2543,
           wait=True,fold=(.30,.55),scaled=False,initial=0.,extra=0.,step=.0125):
    row,line=starting.case(tag,temp,sign,l,f,y,current,css=css,iss=iss,prebias=bias,fold=fold,
                          cap='stress',age=.002,wait=wait,tracking=scaled,initial=initial,step=step)
    x=line.split()
    a,b,c,d,e,h,g,_=bank
    require(len(x)==265 and abs(float(x[28])-137.436/4)<1.e-7 and x[32] in ('0.0','0'),"startup input")
    caps=(a,e,h,g,0.,b,c,d)
    x[28:36]=map(str,caps)
    row.update(local_uF=a+b+c+d, remote_uF=e+h+g, total_uF=sum(caps))
    return row,' '.join(x)


def fmt(v):
    if isinstance(v,float):
        require(np.isfinite(v),'nonfinite value')
        return format(v,'.10g')
    return str(v)


def dump(name,rows,write=False):
    import io
    rows=list(rows)
    require(rows and "status" not in rows[0],name)
    f=io.StringIO()
    keys=tuple(rows[0])
    w=csv.writer(f,lineterminator="\n")
    w.writerow((*keys,"status"))
    for r in rows:
        require(r.keys()==rows[0].keys(),name+" header")
        w.writerow([*(fmt(r[k]) for k in keys),"HOLD"])
    data=f.getvalue().encode()
    path=HERE/(name+"-HOLD.csv")
    if write:
        path.with_suffix('.tmp').write_bytes(data)
        path.with_suffix('.tmp').replace(path)
    require(path.read_bytes()==data,name+" replay")
    print(name,len(rows),sha256(data).hexdigest()[:16],flush=True)
