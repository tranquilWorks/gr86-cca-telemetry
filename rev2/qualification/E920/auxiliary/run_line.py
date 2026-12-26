"""Load-line and release test at U154.2, relative to U154.4 crossing."""
from itertools import product
from functools import lru_cache
from pathlib import Path
from hashlib import sha256
import csv,os,re,subprocess,tempfile
from concurrent.futures import ThreadPoolExecutor
from report import HERE,require,materialize
from run_monitor import TOP,LOW,BIAS,VERTICES,node,make
from handoff import CONFIG

VERSIONS=((1100.,604.,2260.,4420.),(1130.,619.,2320.,4420.),
          (1150.,634.,2370.,4420.),(1180.,649.,2430.,4420.),(1240.,681.,2550.,4420.))
def contact(emit,versions=VERSIONS):
    rows=[]
    # The load includes R827 + R829 referred to their actual divider.
    # 800 uA is the sourcing test, never a model of sink ability.
    # Assume passive load and monotone sourcing up to that test point.
    for parts,x in product(versions,(4.50,4.501,4.65,4.84,5.10)):
        points=[]
        for es,a,b,d,f,i,r,v in product(VERTICES,(-10e-6,10e-6),(-2e-6,2e-6),
                    (-1,1),(-1,1),(-1,1),(-1,1),(1.60,3.49)):
            p,q,t,g=[k*(1.+.0125*j) for k,j in zip(parts,es,strict=True)]
            _,u,z=node((TOP+1000.)*(1+.0125*r),LOW*(1.+.0125*f),
                         BIAS*(1.+.025*d),v,-.08,i*1.e-6)
            den=p+q+t
            bias=a*t+b*(q+t)
            def draw(source):
                return (source-bias)/den+(source-u)/z
            # Beyond this voltage a demand >800 uA is a sensitivity.
            limit=(.0008+bias/den+u/z)/(1./den+1./z)
            raw=min(limit,x-1.50)
            minimum=(raw-bias)/den
            vgs=raw-minimum*p-.05
            drive=5.10/g+11.e-6
            gate=.05+drive*85.e-3*10.
            en=(raw+(p+q)*a+p*b)*t/den
            dyn=(2.8e-9*(x+.05)+2.*.10e-9*(x+.05)+.25e-9*x)/.140
            # Bound U154 dissipation with maximum load AND maximum
            # headroom together, plus a full transition each 140 ms.
            power=(x*15e-6+x*dyn+draw(x)*(x-raw))*1.e3
            i1=(x-bias)/den
            i2=i1+b
            i3=i2+a
            maxpw=max(i1*i1*p,i2*i2*q,i3*i3*t,5.1*5.1/g)*1.e3
            points.append((raw,vgs,gate,en,draw(3.001)*1.e6,limit,draw(x)*1.e6,power,
                       maxpw,drive*1.e3,drive*drive*.85*1.e6,draw(x-1.5)*1.e6))
        mn=list(map(min,zip(*points,strict=True)))
        mx=list(map(max,zip(*points,strict=True)))
        # Adjacent 20 mA output, package derated 320−4×15=260 mW at
        # 85 C and 20 mW installed resistor stress screen.
        rows.append(dict(R159=parts[0],R166=parts[1],R167=parts[2],R164=parts[3],supply_V=x,
                 source_spec_active=x>4.5,point_uA=mx[4],source_spare_uA=800.-mx[4],
                 current_limit_V=mn[5],minimum_RUN_V=mn[0],minimum_EN_V=mn[3],minimum_GS_V=mn[1],
                 Q152_off_V=mx[2],Q153_on_mA=mx[9],Q153_on_uW=mx[10],stiff_uA=mx[6],
                 loaded_floor_uA=mx[11],nominal_voltage_needs_extra=mx[11]>800.,
                 U154_mW=mx[7],dissipation_spare_mW=260.-mx[7],
                 resistor_mW=mx[8],resistor_spare_mW=20.-mx[8],states=len(points)))
    emit("RUN-loadline",rows)
    selected=[q for q in rows if q["R159"]==CONFIG[0] and q["source_spec_active"]]
    require(len(selected)==4 and all(q["minimum_RUN_V"]>=3.001 and q["minimum_EN_V"]>1.65
       and q["source_spare_uA"]>0 and q["Q152_off_V"]<.30 and q["minimum_GS_V"]>1.80 and
       q["stiff_uA"]<20000. and min(q["dissipation_spare_mW"],q["resistor_spare_mW"])>0.
       for q in selected) and any(q["nominal_voltage_needs_extra"] for q in selected),
       "RUN load line or saturation controls")
    # Equivalent charge guard on the actual gate swing. The 4.3nC
    # datum includes Qgd and is typical for 4.5V, ID=3.6A and 10V DS.
    # Do not add it twice, nor assume typical is a guaranteed maximum.
    charge=[]
    for cgs,cgd,x,cold in product((339.,955.56,1200.,1800.,2800.),
                                   (34.,100.,156.863),(.30,3.001,4.125,5.1),(False,True)):
        vgs=(x-.05 if cold else x+.05)
        gd=cgd*(vgs+5.10)*.001
        qgate=cgs*vgs*.001+gd
        charge.append(dict(RUN_V=x,Cgs_pF=cgs,Cgd_pF=cgd,minus50mV=cold,Qgd_nC=gd,
            upper_charge_nC=qgate,ratio_to_4V5_typ=qgate/4.3,ratio_gate_end=gd/.8))
    emit("RUN-gate-charge",charge)
    return rows
