"""Read-only pilot of feedback influence on the first TPS63070 current packet."""
import csv,sys,os,subprocess,tempfile
from pathlib import Path
from dataclasses import dataclass,replace,asdict
import numpy as np

HERE=Path(__file__).resolve().parent
SENSOR=Path(os.getenv('SOFT_SENSOR',HERE.parent/'sensor'))
sys.path.insert(0,str(SENSOR))
import drive,snapshot,integral,sweep


@dataclass(frozen=True)
class Edit:
    kind:str
    value:float=0.
    resistor:float=0.
    initial:float=0.


def circuit(p,edit):
    base=drive.deck(p)
    lines=[]
    def sub(before,after):
        nonlocal base
        assert base.count(before)==1
        base=base.replace(before,after)
    k,x,r,s=edit.kind,edit.value,edit.resistor,edit.initial
    if k=='issued':pass
    elif k=='isolate':
        # Counterfactual sense input. Avoid changing the external rail by
        # injecting current into the 220nF feedforward capacitor.
        sub('Xreg ven fb fb2','Xreg ven fbdiag fb2')
        if s:
            lines=[f'Voverride fbdiag 0 PWL(0 0 {s}u 0 {s+.050}u {x})']
        else:
            lines=[f'Voverride fbdiag 0 {x}']
    elif k=='series':
        sub(f'C1409 out fb {p.fb}n',f'C1409 out spaced {x}n')
        lines=[f'Rspaced spaced fb {r}']
    elif k=='split':
        sub(f'C1409 out fb {p.fb}n',f'C1409 out fb {p.fb-x}n')
        lines=[f'Cslow out slow {x}n',f'Rslow slow fb {r}']
    elif k=='kick':
        lines=[f'Vstim step 0 PWL(0 0 5u 0 5.1u {s})',
               f'Rcouple step couple {r}',f'Cboost couple fb {x}n']
    elif k=='leak':
        lines=[f'Iinject 0 out {x}u']
    elif k=='gate':
        d=p.lead+5.
        lines=['EfbFeed sense5 0 supply 0 1','R1408 sense5 vg 47000','C1411 vg 0 1.5n',
               f'Vgate cmd 0 PWL(0 0 {d}u 0 {d+.4}u 1)',
               'Bpull vg 0 I=V(cmd)*V(vg)/50',
               f'Rbias vg fb {x}']
    elif k=='plain':
        lines=[f'Rbias aux fb {x}']
    else:
        raise ValueError(k)
    if lines:sub('Bdemand out 0','\n'.join(lines)+'\nBdemand out 0')
    return base


def run(p,edit,archive):
    with tempfile.TemporaryDirectory()as d:
        path=Path(d)/'probe'
        ng=drive.prepare(path,p,archive)
        text=circuit(p,edit)
        (path/'input.cir').write_text(text)
        env=dict(os.environ,HOME=str(path),SPICE_SCRIPTS=str(path),LC_ALL='C',
                 LANG='C',TZ='UTC',OMP_NUM_THREADS='1',OPENBLAS_NUM_THREADS='1')
        with (path/'g.log').open('wb')as log:
            subprocess.run([ng,'-n','-b','input.cir'],cwd=path,env=env,stdout=log,
                           stderr=subprocess.STDOUT,check=True,timeout=600)
        old=snapshot.deck
        try:
            snapshot.deck=lambda src:circuit(src,edit)
            z=snapshot.data(path,p)
        finally:snapshot.deck=old
        result=score(z,p)
        result['sha256']=drive.digest(text.encode())
        result['points']=len(z)
        return result


def score(z,p):
    t=z[:,0]
    clk=integral.edge(t,z[:,10],.5)
    terminal=integral.edge(t,z[:,2],.5)
    y=z[:,8]
    assert np.isfinite(z).all() and np.abs(y).max()<10 and abs(z[:,2:4]).max()<16
    def one(x):
        return float(np.interp(clk[0],t,x))
    raw=integral.cycles(t,y,clk)
    sw=integral.cycles(t,y,terminal)
    slide,at=integral.moving(t,y)
    return dict(clock_us=raw['first_us'],clock_ns=raw['first_ns'],first_mA=raw['first_mA'],
                maxclk_mA=raw['highest_mA'],maxterm_mA=sw['highest_mA'],slide_mA=slide*1000,
                at_us=at*1e6,peak=y.max(),winding=z[:,4].max(),v0=z[0,5],fb0=z[0,1],
                out_clock=one(z[:,5]),fb_clock=one(z[:,1]),fb_low=min(z[:,1]),
                fb_high=max(z[:,1]),end_V=z[-1,5],pg_n_clock=one(z[:,13]))


def initial():
    p=replace(sweep.EXPORT['nominal'],end=83.,tmax=6.)
    for i,e in enumerate([Edit('issued')]+[Edit('isolate',x)for x in (0.,.35,.75,.80,.85,1.,2.)]+
                        [Edit('kick',v,220.,3.3)for v in (10.,47.,100.)]+
                        [Edit('series',220.,r)for r in (1.,100.,1000.)]+[Edit('plain',1.e7)]):
        yield f'p{i}',p,e


def bias():
    p=replace(sweep.EXPORT['nominal'],end=82.,tmax=8.)
    for j,e in enumerate((Edit('isolate',.35,0,1.),Edit('isolate',.85,0,5.),
                          Edit('isolate',.001),Edit('isolate',.01),Edit('isolate',.1))):
        yield f'd{j}',p,e
    for j,res in enumerate((1.e12,1.e7,2.2e6,1.e6,470e3,220e3,100e3)):
        yield f'b{j}',replace(p,dump=20.,launch='dividers'),Edit('gate',res)
    for j,res in enumerate((1.e12,2.2e6,220e3)):
        yield f'g{j}',replace(p,lead=1000.,ramp=500.,dump=20.,launch='dividers'),Edit('gate',res)


def gates():
    for key,p,e in bias():
        if e.kind=='gate':
            yield key,p,e


def drains():
    p=replace(sweep.EXPORT['nominal'],end=84.,tmax=8.,launch='dividers')
    for j,(r,i) in enumerate(((20.2,0.),(10.,0.),(10.,5.),(10.,100.),
                              (15.,0.),(13.7,0.),(12.,0.),(8.2,0.),(4.7,0.),
                              (4.7,10.),(4.7,100.))):
        yield f'c{j}',replace(p,dump=r),Edit('leak',i)
    for j,r in enumerate((20.2,10.,4.7)):
        yield f'u{j}',replace(p,dump=r,uic=True),Edit('leak',0.)


def diagnosis():
    p=replace(sweep.EXPORT['nominal'],end=82.,tmax=8.)
    for j,e in enumerate((Edit('isolate',.35,0,1.),Edit('isolate',.85,0,5.))):
        yield f'd{j}',p,e
    for j,(rd,e) in enumerate(((10.,Edit('leak',0.)),(10.,Edit('gate',2.2e6)),
                              (20.2,Edit('kick',47.,220.,3.3)))):
        yield f'forced{j}',replace(p,dump=rd,launch='dividers',state=.51),e


def emit(index,p,e,archive):
    record=dict(index=index,**asdict(e),**asdict(p))
    try:
        data=run(p,e,archive)
        print(index,e.kind,e.value,e.resistor,*(round(data[t],5)for t in
            ('first_mA','slide_mA','v0','fb0','out_clock','fb_clock','end_V')),flush=True)
        record.update(data,status='complete')
    except Exception as err:
        record.update(status='failed',why=type(err).__name__)
        print(index,'FAILED',repr(err)[:260],flush=True)
    return record


if __name__=='__main__':
    jobs=globals()[sys.argv[1]]
    archive=Path(sys.argv[2])
    rows=[emit(name,p,e,archive)for name,p,e in jobs()]
    with Path(sys.argv[3]).open('w',newline='')as f:
        writer=csv.DictWriter(f,list(dict.fromkeys(k for r in rows for k in r)),lineterminator='\n')
        writer.writeheader()
        writer.writerows(rows)
