"""Check candidate MOSFET channel and Miller charge equations against the supplier's switching test."""
import argparse
import csv
import json
import math
import subprocess
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

# Typical 25 C data. Crss/Ciss/Coss at VDS=25 V and VGS=0, 1 MHz.
# Gate charges at 80 V, 5 A and 5 V. Dynamic time test at 80 V, 15 ohms and Rg(ext)=5 ohms.
PARTS={
    'BUK9M43-100E':dict(crss=70,ciss=1736,coss=111,qgd=8.2,qtot=20.2,qgs=3.8,ron=.035,plateau=2.5,times=(9.8,16.7,32.1,17.8)),
    'BUK9M120-100E':dict(crss=35,ciss=663,coss=52,qgd=3.9,qtot=8.8,qgs=1.7,ron=.1,plateau=2.8,times=(6.1,9.1,14.1,8.3))}

def miller(d, roll):
    # Bias argument x=V(drain)-V(gate). Interpolate between two measured constraints.
    vp=d['plateau']
    span=vp+roll*(1-math.exp(-(80-vp)/roll))
    amp=(1000*d['qgd']-80*d['crss'])/(span-80*math.exp(-25/roll))
    floor=d['crss']-amp*math.exp(-25/roll)
    if min(floor,amp)<=0:raise ValueError('nonpassive capacitance fit')
    def q(x):return floor*x+amp*(x if x<0 else roll*(1-math.exp(-x/roll)))
    assert abs((q(80-vp)-q(-vp))/1000-d['qgd'])<1e-9
    assert abs(floor+amp*math.exp(-25/roll)-d['crss'])<1e-8
    return floor,amp

def replacement(g,drain,source,ident,d,roll):
    floor,amp=miller(d,roll)
    x=f'v({drain},{g})'
    # Work in pC, then a 1 pF auxiliary capacitor converts dQ/dt to amperes.
    q=f'{floor:.10g}*{x}+{amp:.10g}*(min({x},0)+{roll:g}*(1-exp(-max({x},0)/{roll:g})))'
    return f'Bq{ident} cq{ident} 0 V={{{q}}}\nCq{ident} cq{ident} cc{ident} 1p\nVq{ident} cc{ident} 0 0\nFq{ident} {drain} {g} Vq{ident} 1'

def source_charge(g,source,ident,d,roll):
    floor,amp=miller(d,roll)
    def miller_q(x):
        return floor*x+amp*(x if x<0 else roll*(1-math.exp(-x/roll)))
    p=d['plateau'];c0=d['ciss']-d['crss']
    y1=d['qgs']*1000-(miller_q(80)-miller_q(80-p))
    y2=d['qtot']*1000-(miller_q(80)-miller_q(5*d['ron']-5))
    a=2*(y1-c0*p)/p**2;c1=c0+a*p
    b=2*(y2-y1-c1*(5-p))/(5-p)**2;c5=c1+b*(5-p)
    if min(c0,c1,c5)<=0:raise ValueError('nonpassive gate capacitance')
    v=f'v({g},{source})' if source!='0' else f'v({g})'
    q=f'{c0}*{v}+({a/2})*max({v},0)^2+({(b-a)/2})*max({v}-{p},0)^2-({b/2})*max({v}-5,0)^2'
    return f'Bqs{ident} cqs{ident} 0 V={{{q}}}\nCqs{ident} cqs{ident} ccs{ident} 1p\nVqs{ident} ccs{ident} 0 0\nFqs{ident} {g} {source} Vqs{ident} 1'

def crosses(t,x,h,up,start,stop):
    for i in range(1,len(t)):
        if t[i]<start or t[i-1]>stop:continue
        if (x[i-1]<h<=x[i]) if up else (x[i-1]>h>=x[i]):
            return t[i-1]+(t[i]-t[i-1])*(h-x[i-1])/(x[i]-x[i-1])
    raise ValueError((h,up,start,stop,min(x),max(x)))

def run(job,a):
    part,roll,rg,fit_gate,plateau=job;d=dict(PARTS[part],plateau=plateau);out=a.output/(part+'-'+str(roll)+'-'+str(rg)+'-'+str(fit_gate)+'-'+str(plateau));out.mkdir(exist_ok=True,parents=True)
    vp=d['plateau'];vt=1.7;kp=10/(vp-vt)**2;rd=d['ron']-(3.3-math.sqrt(3.3**2-10/kp))/5
    cap=replacement('g','d','0','m',d,roll) if roll else f'Cgd g d {d["crss"]}p'
    gate=source_charge('g','0','m',d,roll) if fit_gate else f'Cgs g 0 {d["ciss"]-d["crss"]}p'
    src=f'''Nexperia 80 V resistive test at 25 C
.temp 25
Vs bus 0 80
Rload bus d 15
Vdrive src 0 PULSE(0 5 200n 1n 1n 400n 2u)
Rexternal src pad 5
Rinternal pad g {rg}
Mtest d g 0 0 channel L=10u W=10u
.model channel NMOS(level=1 VTO={vt} KP={kp} RD={rd} IS=1e-30 LAMBDA=0)
{gate}
Cds d 0 {d['coss']-d['crss']}p
{cap}
.options method=gear reltol=1e-5
.tran .1n 900n 0 .2n
.control
set wr_singlescale
run
wrdata edges.dat v(src) v(pad) v(g) v(d)
quit
.endc
.end
'''
    deck=out/'trial.cir';edges=out/'edges.dat'
    cached=deck.exists() and deck.read_text()==src and edges.exists() and (out/'solve.log').exists()
    deck.write_text(src)
    inputs=dict(part=part,roll_V=roll,internal_gate_ohm=rg,plateau_V=plateau,fit_Qgs_Qtot=fit_gate)
    if not cached:
        try:r=subprocess.run([a.spice,'-b','trial.cir'],cwd=out,capture_output=True,timeout=15)
        except subprocess.TimeoutExpired:return dict(inputs,solve='timeout')
        (out/'solve.log').write_bytes(r.stdout+r.stderr)
        if r.returncode or not edges.exists():return dict(inputs,solve='incomplete')
    samples=[list(map(float,v.split())) for v in (out/'edges.dat').read_text().splitlines()]
    if not samples or samples[-1][0]<899.9e-9:return dict(inputs,solve='incomplete')
    t,drive,pad,g,vds=zip(*samples);low=min(vds);dv=max(vds)-low
    times=[];pad_delay=[]
    for t0,t1,turn in [(180e-9,400e-9,True),(598e-9,800e-9,False)]:
        inp=crosses(t,drive,.5 if turn else 4.5,turn,t0,t1)
        edge=crosses(t,vds,low+dv*(.9 if turn else .1),not turn,t0,t1)
        end=crosses(t,vds,low+dv*(.1 if turn else .9),not turn,t0,t1)
        times.extend(((edge-inp)*1e9,(end-edge)*1e9))
        at_pad=crosses(t,pad,.5 if turn else 4.5,turn,t0,t1)
        pad_delay.append((edge-at_pad)*1e9)
    return dict(inputs,solve='measured',td_on_from_pad_ns=pad_delay[0],td_off_from_pad_ns=pad_delay[1],**dict(zip(('td_on_ns','rise_ns','td_off_ns','fall_ns'),times)),maximum_relative_error=max(abs(x-y)/y for x,y in zip(times,d['times'])))
if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('output',type=Path);p.add_argument('--spice',default='ngspice');p.add_argument('--fit',action='store_true');a=p.parse_args()
    jobs=[(n,s,r,g,PARTS[n]['plateau']) for n in PARTS for s in (0,2,5,8) for r in (1.0,1.7,3) for g in ([0,1] if s else [0])]
    if a.fit:
        jobs=[(n,s,r,1,v) for n in PARTS for s in (2,5,8) for r in (1.7,3.,4.,5.) for v in ((2.3,2.45,2.6,2.75) if n=='BUK9M43-100E' else (2.35,2.55,2.75,2.95))]
    with ThreadPoolExecutor(3) as pool:rows=list(pool.map(lambda j:run(j,a),jobs))
    with (a.output/'comparison.csv').open('w') as f:
        w=csv.DictWriter(f,fieldnames=list(dict.fromkeys(k for r in rows for k in r)),lineterminator='\n');w.writeheader();w.writerows(rows)
