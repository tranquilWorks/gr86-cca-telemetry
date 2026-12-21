"""Measure socket-vs-logic skew and the differential seen by U804B.
Reuse switched trajectories without altering controller or switching equations.
"""
import sys
import csv
from hashlib import sha256
from check import BASE, require
from pathlib import Path
from itertools import product
import subprocess
from tempfile import TemporaryDirectory
sys.path.insert(0,str(BASE.parent/"auxiliary"))
from experiment import trial
from witness import solve

def instrument(src):
    def add(a,b):
        nonlocal src
        if src.count(a)!=1:raise RuntimeError(a)
        src=src.replace(a,b)
    add('double nextSample=first-10;','''double nextSample=first-10;
        double gapMax=-9,ref_min=99,ref_raw=99,ref_life=99,ref_cond=99,imax=-9,tc=0;
        double vf[3]={},vc[3]={};
        for(int i=0;i<3;++i){vf[i]=x.v[3];vc[i]=x.v[4];}
    ''')
    add('                if(t>=first-25.){','''                for(int i=0;i<3;++i){
            double tf[]={.04,.1,.22},tc[]={.022,.11,.22};
            vf[i]+=h/tf[i]*(.5*(startv.u[3]+endv.u[3])-vf[i]);
            vc[i]+=h/tc[i]*(.5*(startv.u[4]+endv.u[4])-vc[i]);
        }
        if(t>=first-25.){
            double f=*max_element(vf,vf+3),c=*min_element(vc,vc+3);
            auto spare=[](double v,double sd,double age){
                double lo=.00135,hi=.004125+age;
                return sd/(1.+(36500*(1+hi)+.05)/(4990*(1-.001725)-.05))
                     -v/(1.+(36500*(1-hi)-.05)/(4700*(1+lo)+.05))-.005;
            };
            gapMax=max(gapMax,startv.u[3]-startv.u[4]);
            if(spare(f,c,.006)<ref_min){ref_min=spare(f,c,.006);tc=rel;}
            double h36500=36500*(1+.001+.003125+.0057)+.14;
            double l36500=36500*(1-.001-.003125-.0057)-.14;
            double l4990=4990*(1-.0001-.000625-.002)-.05;
            double h4700=4700*(1+.0001+.00025+.002)+.05;
            ref_life=min(ref_life,c/(1+h36500/l4990)-f/(1+l36500/h4700)-.005);
            ref_raw=min(ref_raw,spare(startv.u[3],startv.u[4],.006));
            ref_cond=min(ref_cond,spare(f,c,.010));
            imax=max(imax,x.i[4]);''')
    add('<<plateau_high<<','<<plateau_high<<\',\'<<gapMax<<\',\'<<ref_min<<\',\'<<ref_life<<\',\'<<ref_raw<<\',\'<<ref_cond<<\',\'<<imax<<\',\'<<tc<<')
    add('plateau_high_V','plateau_high_V,gap,ref_min,ref_life,ref_raw,ref_cond,imax,tcond')
    return src


def inputs():
    for i,(v,t,L,cf,es,el,dc,card,shift,cb) in enumerate(product(
              (4.55,5.1),(-40,125),(4.352,8.16),(450.,700.),(.001,.01),(.00025,.002),(-1,1),
              (8.,12.,34.476,34.632),(.05,.5),(38.,94.848))):
        info,row=trial(f"V{i:04d}",temperature=t,vin=v,level=dc,freq=cf,L=L,card=card,
                        cff=323.4,esr=es,esl=el,kind="simultaneous",cb=cb,phase=shift,
                        pulses=1,hold=1000.,shaped=True,fitted=True)
        # Move potential 70 uA mux load from the aggregate logic budget
        # to the downstream bank for the whole test. Keep the high load.
        tokens=row.split()
        require(abs(float(tokens[38])-.0036)<1e-12 and abs(float(tokens[42])-.228)<1e-12,
                "load tap order")
        tokens[28+6+4]=str(float(tokens[28+6+4])+70e-6)
        tokens[28+12+2]=str(float(tokens[28+12+2])-70e-6)
        info['low_A']+=70e-6
        yield info," ".join(tokens)


def run(emit,full):
    if full:
        with TemporaryDirectory() as d:
            p=Path(d)
            q=p/'t.cpp'
            q.write_text(instrument((BASE.parent/'auxiliary/pcmc.cpp').read_text()))
            subprocess.run(['g++','-O3','-std=c++17','-ffp-contract=off',str(q),'-o',str(p/'a')],check=True)
            rows=solve(p/'a',list(inputs()))
        data=[]
        for bank in (8.,12.,34.476,34.632):
            samples=[d for d in rows if d["SD_uF"]==bank]
            require(len(samples)==512 and all(d["admitted"] for d in samples),"socket transfer")
            digest=sha256()
            for row in samples:
                digest.update((",".join(format(v,".9g") if isinstance(v,float) else str(v)
                                        for v in row.values())+"\n").encode())
            for metric in ("ref_min","ref_life","ref_raw","ref_cond","lower_guard_mV","upper_guard_mV","imax","gap"):
                worst=(max if metric in ("imax","gap") else min)(samples,key=lambda r:r[metric])
                data.append(dict(metric=metric,cases=len(samples),solver_sha256=digest.hexdigest(),**worst))
        emit("tracking",data)
    with (BASE/"tracking-HOLD.csv").open() as f:
        data=list(csv.DictReader(f))
    require(len(data)==32 and len(set(r["solver_sha256"] for r in data))==4 and
            all(int(r["cases"])==512 for r in data),"tracking coverage")
    def low(k):
        return min(float(r[k]) for r in data)
    require(low("ref_min")>0 and low("ref_life")>0 and low("ref_raw")>0 and low("ref_cond")<0 and
            low("lower_guard_mV")>0 and low("upper_guard_mV")>0,"card differential margins")
    print("U804B 2048 cases fitted mV",low("ref_min")*1000,"adverse mV",low("ref_cond")*1000)
