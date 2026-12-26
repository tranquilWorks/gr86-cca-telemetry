"""Paired electrode and resistance sensitivities for the U1401 loop.

Do not substitute a controller estimate for the measured phase and gain.
"""
from itertools import product
from math import pi
import numpy as np
import terminals
from input_sensor_control import s,hz,at_cross,load
from inlet import require


def probe(circuit,b,upper,bottom,electrode,ff,w,damping,gain):
    f,k,t,p,ext,ef,rt,rb=circuit
    reg=load(f,k,t,rt,p,ext,0.,rb,b,True)
    full=load(f,k,t,rt,p,ext,ef,rb,b,True)
    # Invert the original series connection to expose the OIL_5V node
    # immediately after R507. At zero electrode admittance the full
    # reduced model must be recovered, to roundoff.
    a=ef+b['U501.1']
    b507=.0207+b['R507.1']
    yout=10.01*k*1e-6*s
    yport=1./(1./(1./(1./(full-reg)-a)-yout)-b507)
    def supply(y):
        return reg+1./(a+1./(yout+1./(b507+1./(yport+y))))
    require(np.max(np.abs(supply(0.)-full))<2.e-10,'AC branch partition')
    # R1218 and R521/522 are after R507. C521 is in parallel with R522.
    leg=upper/(1.+s*upper*ff*1e-6)
    total=supply(electrode)+1./(leg+bottom)
    c=(100.9 if gain else 6.9*f+94*t)*1.e-6
    loop=(w*w*c/s+2*damping*w*c)/(1+s/(5*w))*(upper+bottom)/(leg+bottom)/total
    db=20*np.log10(abs(loop))
    base=np.unwrap(np.angle(loop))*180./pi
    for delay in (0.,.5,1.):
        phase=base-360.*delay*hz/2.1e6
        zero=list(at_cross(db,phase,0.))
        require(zero,'unity crossing')
        pm,xc=min(zero)
        pole=list(at_cross(phase,db,-180.))
        gm=-max(m for m,_ in pole) if pole else None
        yield 180.+pm,gm,xc,(pm>=-135. and (gm is None or gm>=6.)and xc<=210000.)


def rows():
    pp=terminals.path
    ctl=terminals.ctl
    foil=pp.read('foil',pp.HERE)
    paths=ctl.terminals({w:{q['pin']:float(q['transfer_mOhm'])*.001
                      for q in foil if q['case']==w and q['pin']==q['other']}
                      for w in ('nominal','fine','thin')})
    boards=(
        (.20,.20,.512,.64,0.,.001,.020,.012),
        (.20,.20,.512,.64,100.,.25,.210,.096),
        (1.47,1.47,1.716,1.44,0.,.001,.020,.012),
        (1.47,1.47,1.716,1.44,100.,.25,.210,.096))
    def electrode(case):
        if case=='open':return 0.
        sign=1. if case=='low'else -1.
        c=.20 if sign>0 else 1.56
        scale=1.+.0035*sign
        return 1./(1.e5*(1.+.05*sign))+1./(20000.*scale+1./(s*c*1.e-6+1./(499.*scale)))
    upper=(1./(1./5344.5785+1./40.e6),5355.4215)
    for count,a,b,loadcase,ff in product((2,3),(0,1),(0,1),('open','low','high'),(.2068,.2332)):
        delta=.85+14.3*.00175+count*(14.3*.005+.05)+.05
        bottom=1014.3+(.05+delta if b else -delta)
        y=electrode(loadcase)
        H=upper[a]
        panel=[]
        for lines,hot,target,f,z in product(boards,(False,True),(False,True),
                            (2500.,8000.,15000.,40000.),(.5,1.)):
            panel.extend(probe(lines,paths[hot],H,bottom,y,ff,2*pi*f,z,target))
        yield dict(history=count,top_ohm=H,bottom_ohm=bottom,electrode=loadcase,ff_uF=ff,
            rows=len(panel),min_PM_deg=min(x[0]for x in panel),
            min_finite_GM_dB=min(x[1]for x in panel if x[1]is not None),
            max_crossover_Hz=max(x[2]for x in panel),nonpositive=sum(x[0]<=0.
                or (x[1]is not None and x[1]<=0.)for x in panel),miss=sum(not x[3]for x in panel))
