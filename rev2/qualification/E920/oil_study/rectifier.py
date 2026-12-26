"""Explicit stationary RL and ESR witnesses below 1.2 V on U1401.

Only positive CCM cases go through the nonlinear current calculation.
Stationarity, loss and continuous feedback remain hypotheses.
"""
from functools import lru_cache
from itertools import product
from math import exp, expm1, floor
from oil_launch import network

HMIN,HMAX,L=network(2,2); F=.808; IBIAS=150e-9; VIN=4.65
IQ=.005

def trajectory(t,dt,H,cf,V0,C,trip,Vref=F):
    k=H/L; tau=H*cf
    a=-expm1(-t/tau)
    fb=t*Vref/dt
    ff=V0*(1.-a)+k*Vref/dt*(t-tau*a)+H*IBIAS*a
    v=fb+ff
    slope=Vref/dt+(fb/L+IBIAS-ff/H)/cf
    i=C*slope+fb/L+IBIAS+.00207+(.085 if v>=trip else 0.)
    return v,i,slope

def window(T,H,cf,V0,C,trip,Vref=F):
    fn=lambda t:trajectory(t,T,H,cf,V0,C,trip,Vref)
    def hit(v):
        if fn(T)[0]<v:return None
        lo=0.;hi=T
        for _ in range(40):
            m=(lo+hi)*.5
            if fn(m)[0]<v:lo=m
            else:hi=m
        return hi
    for label,t in [('0.100',.1),('half',T*.5),('edge',T),('before1V2',hit(1.199999)),('after1V2',hit(1.200001))]:
        if t is None:continue
        v,i,d=fn(t)
        yield dict(T_us=T,H=H,Cff=cf,V0=V0,C_uF=C,port=trip,ref=Vref,edge=label,t_us=t,V=v,I=i,dvdt_mVus=d*1000.,eq70=IQ+v*i/.7/VIN)

def buck(v,i,Vd=.6,fs=2.5,Lcoil=1.2,rw=.030,high=True,vin=VIN,diode=True):
    # Diode Vf is total voltage across either rectifier under body conduction.
    hs,ls,passHS=(.080,.160,.070) if high else (.050,.100,.040)
    vfree=Vd if v<1.2 and diode else i*ls
    vout=Vd if v<1.2 and diode else i*passHS
    up=vin-v-i*(rw+hs)-vout
    down=v+i*rw+vout+vfree
    d=down/(up+down)
    assert up>0 and 0<d<1
    pp=up*d/(Lcoil*fs)
    full=floor(fs)
    r=min(d,fs-full)
    avg=i*d+IQ
    peak=(full*i*d+r*(i+.5*pp*(1.-r/d)))/fs+IQ
    assert peak+1e-10>=avg
    return dict(vin=vin,fs_MHz=fs,L_uH=Lcoil,Rw_mohm=rw*1000.,maxR=high,Vf=Vd if v<1.2 and diode else 0.,
                                                    D=d,delta=pp,imin=i-.5*pp,imax=i+.5*pp,mean=avg,sliding=peak,
                                                    power_ratio=v*i/(vin*(avg-IQ)),N=full+1,E_allowed_nJ=(.48-peak)*vin*1000/(full+1),
                                                    spare_mA=1000*(.48-peak),spare_20nJ_mA=1000*(.48-peak)-20.*(full+1)/vin)
@lru_cache(None)
def edge(T,H,cf,V0,C,trip,ref,ev):
    return next(q for q in window(T,H,cf,V0,C,trip,ref) if q['edge']==ev)


def worst(v,i,vd,ell=1.2,rw=.030,vin=4.65,high=True):
    vals=buck(v,i,vd,2.7,ell,rw,high,vin)
    d=vals['D']
    c=vals['delta']*2.7/(2.*d)
    den=c*(d+4.)-2*i*(1.-d)
    fs=[2.1,2.7]
    if .1<=d<=.7:fs.append(2.+d)
    if den>0:
        f=4*c*(d+2.)/den
        if 2.1<f<min(2.+d,2.7):fs.append(f)
    return max((buck(v,i,vd,f,ell,rw,high,vin) for f in fs),key=lambda q:q['sliding'])


def exact(v,i,vd,f,ell,rw,high,vin):
    # Solve the 2-segment RL path at constant terminal voltage in both directions.
    # Select the duty enforcing the target mean output current. Take the last
    # part of the rising edge for the nonintegral tail of a 1 us interval.
    h,l,p=(.08,.16,.07) if high else (.05,.1,.04)
    if v<1.2:
        a=vin-v-vd;b=v+2*vd;r=rw+h;s=rw
    else:
        a=vin-v;b=v;r=rw+h+p;s=rw+l+p
    ra=a/r;rb=-b/s
    def duty(d):
        t=d/f;u=(1.-d)/f
        h=-expm1(-t*r/ell);l=-expm1(-u*s/ell)
        lo=(ra*h*(1.-l)+rb*l)/(h+l-h*l)
        hi=lo+(ra-lo)*h
        on=ra*t+(lo-ra)*h*ell/r
        off=rb*u+(hi-rb)*l*ell/s
        return (on+off)*f,on,lo,hi
    x,y=0.,1.
    for _ in range(50):
        d=(x+y)*.5
        if duty(d)[0]<i:x=d
        else:y=d
    im,on,lo,hi=duty(d)
    assert abs(im-i)<1e-8 and lo>=0
    tau=min(f-2.,d)/f
    last=ra*tau+(hi-ra)*expm1(tau*r/ell)*ell/r
    return dict(exact_D=d,exact_mean=on*f+IQ,exact_sliding=2.*on+last+IQ,exact_lo=lo,exact_hi=hi)

sets=(
    ('mid',1.,1.),('issued-low',.512,.20),('25-initial',1.20,1.10),('25-aged',1.2*1.1,1.15*1.10*1.02),
    ('85-initial',1.20*1.20,1.15*1.10*1.02),('85-aged',1.20*1.10*1.20,1.15*1.10*1.02),('105-initial',1.2*1.30,1.15*1.10*1.02),
    ('105-aged',1.2*1.1*1.3,1.15*1.10*1.02),('stack',1.716,1.56))
@lru_cache(None)
def steady(T,cf,term):
    def v(t):return trajectory(t,T,HMAX,cf,0.,1.,3.90)[0]
    x=0.;y=T
    for _ in range(44):
        m=(x+y)*.5
        if v(m)>term:y=m
        else:x=m
    assert abs(v(m)-term)<1.e-9
    return m

def jsupply(t,T,cf,poly,mlcc,esrP,esrX):
    tau=HMAX*cf
    a=(1.+HMAX/L)*F/T
    b=IBIAS/cf-F/T*(HMAX/L)
    def cap(c,r):
        dt=c*r
        if dt<1.e-15:return c*(a+b*exp(-t/tau))
        return c*(a*(1.-exp(-t/dt))+b*tau/(tau-dt)*(exp(-t/tau)-exp(-t/dt)))
    current=2*cap(47.*poly,esrP)+sum(cap(c*mlcc,esrX) for c in (2.2,4.7,.47))
    return current+F*t/(T*L)+IBIAS+.00207

def trial(name,p,m,T,cf,term,es,vs,vd,coil):
    ep,ex=es
    t=steady(T,cf,term)
    C=94*p+7.37*m
    I=jsupply(t,T,cf,p,m,ep,ex)
    Z=worst(term,I,vd,ell=coil,vin=vs)
    if Z['imin']<=.050:return None
    z=exact(term,I,vd,Z['fs_MHz'],coil,.030,True,vs)
    q20=z['exact_sliding']+.060/vs
    return dict(name=name,C_uF=C,T_us=T,Cff=cf,t_us=t,V=term,I=I,poly=p,ceramic=m,Rp=ep,Rx=ex,
                            with_20nJ=q20,spare_with_20nJ_mA=1000*(.48-q20))|Z|z


def generate(emit):
    panel = []
    bank_terms = []
    limits = []
    # Retain all the input floors and cold, precharged and premature-port
    # endpoints. The low-inductance witness needs a positive valley.
    for vin,cf,C,start,VF,T,Lcoil in product(
            (4.65,4.90,5.10),(.2068,.2332,.24276,.27234),(133.2,147.5,172.802),
            ((0.,3.9),(.35,3.9),(0.,0.)),(.4,.5,.6,.7,.8,1.),(400.,600.),(1.2,.7)):
        pre,trip = start
        a = edge(T,HMAX,cf,pre,C,trip,.808,'before1V2')
        z = worst(a['V'],a['I'],VF,Lcoil,vin=vin)
        if z['imin'] <= .050:
            continue
        exact_rl = exact(a['V'],a['I'],VF,z['fs_MHz'],Lcoil,.03,True,vin)
        panel.append(a | z | exact_rl |
                     dict(RL_spare_20nJ_mA=1000.*(.48-exact_rl['exact_sliding']-.060/vin)))
    # Save the limiting supply corner for every tested combination.
    keys = ('Cff','C_uF','V0','port','Vf','T_us','L_uH')
    def compress(rows, keys):
        seen = {}
        for row in rows:
            key = tuple(row[k] for k in keys)
            if key not in seen or row['RL_spare_20nJ_mA'] < seen[key]['RL_spare_20nJ_mA']:
                seen[key] = row
        return list(seen.values())
    emit('diode-witness',compress(panel,keys))
    for (name,p,m),T,cf,term,es,vs,vd,coil in product(
            sets,(400.,500.),(.2068,.2332),(1.10,1.18,1.199999),
            ((.020,.001),(.070,.020),(.21,.25)),(4.65,4.90,5.10),(.4,.5,.6,.7,.8,1.),(1.2,.7)):
        row = trial(name,p,m,T,cf,term,es,vs,vd,coil)
        if row is not None:
            region = 'anchor' if (term,cf,es,vs)==(1.18,.2068,(.070,.020),4.65) else 'challenge'
            bank_terms.append(dict(region=region,RL_spare_20nJ_mA=row['spare_with_20nJ_mA'],**row))
    emit('diode-banks',compress(bank_terms,('name','T_us','Vf','L_uH','region')))
    assert min(r['RL_spare_20nJ_mA'] for r in bank_terms)<0.
    for vin,vd,cf,energy,trip,ell in product(
            (4.65,4.90,5.10),(.40,.5,.60,.70,.80,1.),(.2068,.2332,.24276,.27234),
            (0.,20.),(3.9,0.),(1.2,.7)):
        def cost(t,c):
            a = edge(t,HMAX,cf,0.,c,trip,.808,'before1V2')
            z = worst(a['V'],a['I'],vd,ell,vin=vin)
            return z['sliding']+.003*energy/vin-.48
        lo, hi = 0., 250.
        for _ in range(30):
            m = (lo+hi)*.5
            if cost(400.,m)<0:
                lo=m
            else:
                hi=m
        x, y = 400., 1600.
        for _ in range(30):
            m = (x+y)*.5
            if cost(m,172.802)>0:
                x=m
            else:
                y=m
        limits.append(dict(vin=vin,Vf=vd,Cff=cf,nJ=energy,Iport=.085 if trip==0. else 0.,
                           L=ell,Cmax_uF=lo,Tmin_us=y,spare_400_mA=-1000*cost(400.,172.802)))
    emit('diode-endpoint',limits)
    print('CCM endpoints',len(panel),'individual ESR tests',len(bank_terms))
