"""U151 capacitance, startup-charge and effective-aging budgets for C1210C106J3RACAUTO."""
from keeper import HERE,CHECK,h
from math import log10
from itertools import product
from pathlib import Path
import sys

PART='C1210C106J3RACAUTO'
OTHER='C0805C106J8RACAUTO'
OLD=6.87760634*.40
AGE=1.-.03*log10(87660./48.)
GRID=(100,1000,10000,25000,50000,100000,385000,440000,560000,570000,775000,1000000)
TEMPS=(-55,-40,0,25,60,85,125)
UPPER=(8*15.6+.156,5*15.6+15.6+11.716+1.608,2*15.6+.468)
BAND=(53.,38.,12.)


def load(root):
    sys.path.insert(0,str(root))
    import k_model
    CHECK(Path(k_model.__file__).resolve()==(Path(root)/'k_model.py').resolve(),'Y-SIM reader')
    CHECK((k_model.FITTED,k_model.REMOTE)==(PART,OTHER),'capacitor identities')
    return k_model.report()


def value(data,part,temperature,hz,retention,adjust=True,tolerance=.95,v=3.5):
    r=data[part,temperature,v,100000 if hz=='band' else hz]
    raw=float(r['to_1MHz_floor_uF' if hz=='band' else 'C_uF'])
    ac=1.+.01*float(r['VCAC_min_pct']) if adjust else 1.
    CHECK(raw>0. and 0.<ac<=1.,'effective capacitance')
    return raw*retention*tolerance*ac


def independent(data,part,age,tol=.95,printed=False):
    """Distinct T, bias and AC multipliers on the 25 °C zero-bias response."""
    low=min(float(data[part,25,0.,f]['C_uF']) for f in GRID[:6])
    cold=min((r for (p,t,v,f),r in data.items()if p==part and v==3.5 and f in GRID[:6]),
             key=lambda r:float(r['C_uF']))
    thermal=.85 if printed else 1.+float(cold['TCC_min_pct'])*.01
    direct=1.+float(cold['Vbias_pct'])*.01
    amplitude=1.+float(cold['VCAC_min_pct'])*.01
    return low*thermal*direct*amplitude*tol*age


def aggregate(unit,site,age):
    small=.8*.85*.60*age
    return 8*unit+.1*small,5*unit+site+6.4*small,2*unit+.1*small


def record(label,t,f,age,small,site,raw,which):
    a,b,c=raw
    fixed=site if which=='legacy' else 0.
    required=max(53./a,(38.-fixed)/(b-fixed),12./c)*age
    # Installed unit threshold with the stated bypasses and C801 held fixed.
    low=max((53.-(a-8*small))/8.,(38.-(b-5*small))/5.,(12.-(c-2*small))/2.)
    return dict(scenario=label,degC=t,Hz=f,retention=age,partner=which,unit_uF=small,C801_uF=site,
                local_uF=a,remote_uF=b,socket_uF=c,unconnected_uF=a+b,
                local_spare_uF=a-53.,remote_spare_uF=b-38.,socket_spare_uF=c-12.,
                requires_unit_uF=low,requires_joint_retention=required if which!='upper' else '',
                direct_charge_uC=(a+b)*3.46,all_minimum=all(x>=y for x,y in zip(raw,BAND)))


def floors(data):
    temps=sorted({t for p,t,v,f in data if p==PART and v==3.5 and f==100000})
    for t,f,age in product(temps,(100000,'band'),(AGE,.85,.70)):
        u=value(data,PART,t,f,age)
        k=value(data,OTHER,t,f,age)
        for site,kind in ((k,'ysim'),(OLD,'legacy')):
            yield record('joint',t,f,age,u,site,aggregate(u,site,age),kind)
    for f,t in product((100000,'band'),(-35,-37)):
        u=value(data,PART,t,f,AGE,False)
        k=value(data,OTHER,t,f,AGE,False)
        yield record('without_ac',t,f,AGE,u,k,aggregate(u,k,AGE),'ysim')
    for u,k,name in ((6.86,3.22,'rounded'),(6.86,OLD,'legacy'),(6.20,OLD,'earlier')):
        yield record(name,'','band',AGE,u,k,aggregate(u,k,AGE),'legacy' if k==OLD else 'ysim')
    CHECK(abs(sum(UPPER[:2])-231.88)<1.e-9 and abs(UPPER[2]-31.668)<1.e-9,'upper layout')
    for sd in (31.668,34.788,54.632):
        yield record('maximum','','',1.,15.6,15.6,UPPER[:2]+(sd,),'upper')


def charges(data):
    # Published levels are differential capacitances. Use extrema of adjacent
    # samples to expose the sensitivity to bias during a rising voltage.
    nodes=(0.,.6,1.2,1.8,2.4,2.7,3.,3.4,3.46)
    for t,f in product(TEMPS,(100,1000,10000,100000)):
        def on(part,volts):
            return value(data,part,t,f,1.,False,1.05,v=volts)
        v=tuple((13*on(PART,x)+on(OTHER,x)+13.48)
                for x in (*nodes[:-1],3.5))
        q0=q1=q2=0.
        for i,(a,b) in enumerate(zip(nodes,nodes[1:])):
            ca,cb=v[i:i+2]
            hi=cb if b<3.46 else ca+(cb-ca)*.6
            q0+=(b-a)*min(ca,cb)
            q1+=(b-a)*.5*(ca+hi)
            q2+=(b-a)*max(ca,cb)
        yield dict(temp=t,Hz=f,peak_direct_uF=max(v),end_direct_uF=v[-2]+.6*(v[-1]-v[-2]),
                   lower_uC=q0,linear_uC=q1,upper_uC=q2,legacy_uC=231.88*3.46,
                   average_uF=q1/3.46,charge_spare_uC=231.88*3.46-q2)

