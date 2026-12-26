"""U154.4 descent under known supply paths, and deliberately broken controls.

The step is removal of source current at P, just as U154.4 is at 4.125 V.
With steady prior load l and instantaneous load i>=l, turn off l at P,
add reverse r there, and immediately apply i-l at the ISO pins. This does
not make the fall representative of an abrupt short on U154.4 itself.
"""
from bisect import bisect_left
from itertools import product
from pathlib import Path
from tempfile import TemporaryDirectory
import os
import subprocess
import sys

from inlet import write,require
import rebuild


def cases():
    # Exact low and high capacitor projections plus opposing corners.
    # Series R151 includes all the way into U151, an intentional overdrop.
    for c,b,a in product((13.2,102.96),(128.,288.),(28.,68.64)):
        for rx,x,ri in ((.04534,6.65,.23),(.03666,31.2,.141)):
            for i,l,r in ((.93,0.,.10),(.93,.6,.10),(.93,.93,.10),
                          (.93,.93,0.),(.60,.60,0.),(.25,.25,0.)):
                yield 'bounded',c,b,a,rx,x,ri,i,l,r
    for ri in (.141,.180,.230,.30):
        for r in (0.,.10,.40,1.0):
            yield 'overlap',13.2,128.,28.,.04534,6.65,ri,.93,0.,r
        for cap in ((.0001,.0001,.0001),(.0001,128.,.0001),(13.2,.0001,28.)):
            yield 'open',*cap,.04534,6.65,ri,.93,0.,.10


def interp(rows,t):
    j=bisect_left(rows,(t,))
    if j==0:return rows[0][1]
    require(j<len(rows),'shelf time')
    a,b=rows[j-1],rows[j]
    return a[1]+(t-a[0])*(b[1]-a[1])/(b[0]-a[0])


def crossing(rows,v):
    if rows[0][1]<=v:return 0.
    for a,b in zip(rows,rows[1:]):
        if b[1]<=v:
            return a[0]+(v-a[1])*(b[0]-a[0])/(b[1]-a[1])
    return -1.


def one(key,args,run):
    kind,c,b,a,rx,x,ri,i,l,r=args
    old=4.125
    ix=old+ri*l
    ip=ix+rx*l
    deck=f"""U154.4 from 4.125 V
R128 p x {rx}
R151 x iso {ri}
Cs ia 0 .035u ic={old}
Rs ia iso .030
C1402 o 0 {x}u ic={ix}
Rx x o .110
C127 c 0 {c}u ic={ip}
Rc p c .014
C131 b 0 {b}u ic={ip}
Rb p b .049
C140 a 0 {a}u ic={ip}
Ra p a .010
Irev p 0 {r}
Iwork iso 0 {i}
.options reltol=1e-7 abstol=1e-12 vntol=1e-10 method=gear maxord=2
.control
set wr_singlescale
set numdgt=13
tran 1n 620u 0 .25u uic
wrdata raw v(iso) v(ia) v(o) v(c) v(b) v(a)
quit
.endc
.end
"""
    (run/'trial.cir').write_text(deck)
    cp=subprocess.run([os.environ.get('NGSPICE','ngspice'),'-n','-b','trial.cir'],cwd=run,
                      stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True)
    require(cp.returncode==0 and 'Error' not in cp.stdout and 'aborted' not in cp.stdout,cp.stdout[-600:])
    rows=[]
    worst=0.
    for line in (run/'raw').read_text().splitlines():
        sec,v,vs,vx,vc,vb,va=map(float,line.split())
        us=1.e6*sec
        q=.035*(old-vs)+x*(ix-vx)+c*(ip-vc)+b*(ip-vb)+a*(ip-va)
        worst=max(worst,abs(q-us*(i+r)))
        require(not rows or v<=rows[-1][1]+1.e-7,'shelf monotonicity')
        rows.append((us,v))
    require(worst<.001,'shelf charge identity '+str(worst))
    # Passive RC step: all capacitor nodes start at steady state. After
    # removing l at P, the incremental sinks r+l and i-l are nonnegative.
    # The RC conductance matrix has nonpositive off-diagonals. Its
    # grounded-resistor-node Schur complement has the same sign, so
    # every step derivative of stored voltage stays nonpositive.
    # The three P-bank currents then sum to at most i+r. Their charge
    # weighted mean voltage falls by <=(i+r)t/C, and at any instant
    # exceeds P by <=max(ESR_k*C_k)*(i+r)/C. Neither downstream path
    # can deliver more than i toward the ISO sink.
    charge=a+b+c
    delta=(i+r)*max(.014*c,.049*b,.010*a)/charge
    start=ip-delta-i*(ri+rx)
    slope=(i+r)/charge
    guard=min(v-(start-slope*t) for t,v in rows)
    require(guard>=-1.e-6,'passive RC inequality '+str(guard))
    facts=dict(case=key,kind=kind,c127_uF=c,c131_uF=b,c140_uF=a,x_uF=x,rtx_ohm=rx,riso_ohm=ri,
               load_A=i,prior_A=l,reverse_A=r,initial_V=rows[0][1],after10_V=interp(rows,10.),
               after40_V=interp(rows,40.),after50_V=interp(rows,50.),to390_us=crossing(rows,3.90),
               to350_us=crossing(rows,3.50),to100_us=crossing(rows,1.00),charge_error_nC=1000.*worst,
               floor50_V=start-slope*50.,min100_us=max(0.,(start-1.)/slope),guard_V=guard)
    grid=(0.,.0001,.001,.002,.005,.01,.015,.02,.025,.03,.04,.05,.075,.1,.2,.3,.5,
          *[.5*j for j in range(2,21)],*[float(j) for j in range(11,61)],
          *[float(j) for j in range(65,151,5)],*[float(j) for j in range(160,621,10)])
    return facts,[dict(case=key,t_us=t,supply_V=interp(rows,t)) for t in grid]


def evaluate(write_now):
    rebuild.pins()
    facts=[]
    waves=[]
    base=Path(__file__).resolve().parent
    with TemporaryDirectory() as name:
        run=Path(name)
        for key,args in enumerate(cases()):
            item,wave=one(key,args,run)
            facts.append(item)
            waves.extend(wave)
        good=[q for q in facts if q['kind']=='bounded']
        require(len(facts)==124 and len(good)==96 and min(q['floor50_V'] for q in good)>3.52 and
                min(q['min100_us'] for q in good)>464. and
                min(q['after50_V'] for q in good)>3.55 and
                any(q['after50_V']<1. for q in facts if q['kind']=='open'),'U154 RC controls')
        for stem,rows in (('shelf',facts),('shelf-wave',waves)):
            fn='watch-'+stem+'-HOLD.csv'
            write(run/fn,rows)
            if write_now:
                (base/fn).write_bytes((run/fn).read_bytes())
            else:
                require((base/fn).read_bytes()==(run/fn).read_bytes(),fn+' stale')
    print('U154 shelf',len(facts),len(waves),min(q['floor50_V'] for q in good),
          min(q['after50_V'] for q in good),min(q['min100_us'] for q in good))


if __name__=='__main__':
    require(sys.argv[1:] in ([],['--write']),'options')
    evaluate(bool(sys.argv[1:]))

