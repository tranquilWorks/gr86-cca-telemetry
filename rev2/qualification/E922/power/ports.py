"""E9.22 port load steps. Sensitivity of the passive delivery path to source
response, multi-port copper, local capacitance, lead and edge. V, A, us, uF.
The LDO source is a Thevenin response, not a TI internal or stability model.
"""
from concurrent.futures import ProcessPoolExecutor
import csv, itertools, os, subprocess, sys, tempfile
from pathlib import Path
import numpy as np

here=Path(__file__).resolve().parent
r=np.loadtxt(here/'ports-R.csv',skiprows=1,delimiter=',')
assert r.shape==(9,9) and np.linalg.eigvalsh(r).min()>0
assert np.max(abs(r.T-r))<.0001
r=.5*(r+r.T)
# .35 us times mOhm gives nH. The high case independently increases mutual
# inductance, retaining the full (positive definite) common-feed matrix.
def deck(port,edge,cap,scale,pitch,esr,esl,lead,mode,dt,rd,c14):
    rn=r*scale
    L=r*pitch+np.diag([esl+.5]+[1.25]*4+[esl+1.25]*4)
    # Additional 1 mV source allowance at each end. Local load includes
    # 220 ohm bleeder, dividers, monitoring, ADC supply and amplifiers.
    source={0:4.949,1:5.051}[mode%2]
    lag=(.5,2.,5.,10.)[mode//2]
    d=[f"""LDO sensitivity, service transient
Vreg set 0 {source}
Rreg set coil .025
Lreg coil v5 {lag*.025}u
R1404 v5 c14 .005
C1404 c14 0 {c14}u
Ilocal v5 0 .042
Rb v5 ub {scale*(.026 if scale==1 else .022)+rd}
Lb ub feed 30n
R502 feed c502 .012
C502 c502 0 1u
Vmeter feed p 0
Ron p op {.25 if scale==1 else .080}
Lp op out 3n
R504 out c504 .009
C504 c504 0 9.9u
R505 out q505 {scale*.026}
L505 q505 c505 12n
C505 c505 0 9.9u
Rbulk out ns {scale*.042+.021}
Lbulk ns rail 20n
Iaux rail 0 .00055"""]
    for i in range(9):
        d.append(f'V{i} rail r{i}x0 0')
        for j in range(9):
            d.append(f'H{i}m{j} r{i}x{j} r{i}x{j+1} V{j} {rn[i,j]*.001}')
        d.append(f'L{i}b r{i}x9 t{i} {L[i,i]}n')
        for j in range(i):
            d.append(f'K{i}m{j} L{i}b L{j}b {L[i,j]/(L[i,i]*L[j,j])**.5}')
        if i==0 or i>4:
            d.extend((f'Rc{i} t{i} cap{i} {esr if i else .012}',
                      f'Cc{i} cap{i} 0 {cap if i else 1.}u'))
    if lead:
        d+= [f'Rloom t{port} wire .25','Lloom wire ext 5u',f'Cext ext 0 {lead}u']
    d.append(f"""Istep t{port} 0 PULSE(0 .075 2u {edge}u {edge}u 150u 600u)
.options method=gear maxord=2 reltol=1e-5 vntol=1e-7
.tran {dt}u 320u 0 {dt}u
.control
run
set wr_singlescale
set numdgt=9
wrdata port.txt v(t1) v(t2) v(t3) v(t4) v(v5) i(vmeter) i(Lreg)
quit
.endc
.end
""")
    return '\n'.join(d)
def run(args):
    with tempfile.TemporaryDirectory() as tmp:
        path=Path(tmp)/'port.cir'
        path.write_text(deck(*args))
        p=subprocess.run([os.environ['NGSPICE'],'-n','-b',str(path)],cwd=tmp,
                         capture_output=True,text=True,timeout=45)
        dest=path.parent/'port.txt'
        if p.returncode or not dest.exists():
            raise RuntimeError((args,p.stderr[-320:],p.stdout[-320:]))
        t,*out=np.loadtxt(dest).T
        assert abs(t[-1]*1e6-320)<1e-6 and np.all(np.diff(t)>0),args
    x=dict(zip('plug edge_us local_uF Rscale Lscale ESR ESL_nH cable_uF response dt_us R1402_ohm C1404_uF'.split(),args))
    x.update(plug=f'J70{args[0]}',out_low=min(min(i) for i in out[:4]),
             out_high=max(max(i) for i in out[:4]),ldo_low=min(out[4]),ldo_high=max(out[4]),
             switch_A=max(out[5]),reverse_A=min(out[5]),source_A=max(out[6]),min_A=min(out[6]))
    return {k:round(float(v),7) if isinstance(v,np.floating) else v for k,v in x.items()}
def cases(dt):
    for i,m in itertools.product(range(1,5),range(8)):
        for cap,sc,p,esr,esl,wire in (
            (.35,1,.35,.010,.8,0),(.35,1,1.8,.075,2,0),
            (.35,.45,1.8,.003,.10,0),(.35,1,.35,.015,.8,100),
            (.05,1,1.8,.075,2,0),(1.47,1,1.8,.015,.8,0)):
            # Keep the predecessor, the installed branch and low-loss control.
            for c in (9.9,29.):
                for rd in (0.,.106 if sc==1 else .094):
                    if cap<.35 and rd:continue
                    if not rd and i>1 and cap>=.35:continue
                    yield (i,.1,cap,sc,p,esr,esl,wire,m,dt,rd,c)
if __name__=='__main__':
    with ProcessPoolExecutor(6) as pool:
        for i,row in enumerate(pool.map(run,cases(float(sys.argv[1]) if len(sys.argv)>1 else .025))):
            if i==0:
                w=csv.DictWriter(sys.stdout,list(row),lineterminator='\n')
                w.writeheader()
            w.writerow(row)
