"""Static and dynamic capacitance distributions with rail limits unchanged."""
from math import pi
from dataclasses import replace
import catalog as c
from basis import Bank,profiles,tens as t,r,h,m,np,CHECK,ac,ig


def make(name,unit,site,temp=-40,age=c.AGE,source='explicit',socket=None,extra=0.,upper=False,
         scales=(1.,1.)):
    if upper:
        CHECK(unit==site==15.6 and extra in (0.,1.608),'charge')
        L,R,S=.156,11.716+extra,.468
    else:
        L,R,S=[n*(.80*.85*.60*age) for n in (.1,6.4,.1)]
    a,b=scales
    cap=(3*unit*a+L,unit*a,unit*a,3*unit*a,
         3*unit*b+R,2*unit*b,site,2*unit+S if socket is None else socket)
    desc=profiles.Test(name,cap,profiles.BASE,temp,age,.60,site/m.C801_BASE,
                       100000,profiles.FITTED,source,'self')
    return Bank(name,desc,unit,site,'3.5V')


def setpoint(base,name,cap=None,temp=None):
    if cap is None:
        cap=base.t.cap[7]
    if temp is None:
        temp=base.t.temp
    return replace(base,name=name,t=replace(base.t,name=name,cap=base.t.cap[:7]+(cap,),temp=temp))


def from_table(data,temp,age=1.,tol=1.,small_ac=False):
    def get(part):
        return c.value(data,part,temp,100000,age,small_ac,tol)
    return make('linked'+str(temp),get(c.PART),get(c.OTHER),temp,age,'joint')


def scenarios(data):
    b=make('rated',6.86,3.22)
    yield b
    yield make('old801',6.86,c.OLD)
    yield make('upper',15.6,15.6,temp=125,age=1.,extra=1.608,upper=True)
    yield make('basic',15.6,15.6,temp=125,age=1.,upper=True)
    yield setpoint(b,'highLoss',temp=-55)
    yield setpoint(b,'lowLoss',temp=125)
    yield setpoint(b,'fixture8',8.)
    yield setpoint(b,'fixture816',8.16)
    yield setpoint(b,'charged',34.788)
    yield setpoint(b,'absent',0.)
    for label,hz,temp,age in (('coarse',100000,-35,c.AGE),('dense','band',-37,c.AGE),
                              ('life85','band',-37,.85),('life70','band',-37,.70)):
        el=lambda p:c.value(data,p,temp,hz,age)
        yield make(label,el(c.PART),el(c.OTHER),-40,age,'dense C with -40 ESR')
    yield make('earlier',6.20,c.OLD,age=.85)
    # Hold all small bypasses fixed when solving the three exact floors.
    # Vary the 1210 storage in each group independently.
    L,R,_=c.aggregate(0.,0.,c.AGE)
    f=make('floor',6.86,3.22,source='exact floors',socket=12.,
             scales=((53.-L)/(8*6.86),(38.-R-3.22)/(5*6.86)))
    CHECK(max(map(abs,m.margin(f.t.cap)))<1.e-8,'53 / 38 / 12')
    yield f
    for temp,tol in ((-55,1.05),(-40,1.05),(25,1.),(125,1.05)):
        yield from_table(data,temp,tol=tol)


def parts(b,bank):
    # Ratios are reconstructed from the second (single) local pad and
    # the unaugmented remote pair. Support the exact-floor control as
    # well as common, reduced storage throughout the array.
    a,b1,c1,d,e,f,g,_=b.t.cap
    u,v=b1,f*.5
    s=min(bank*.5,b.unit)
    out=np.array([a-2*u,e-2*v,v,g,bank-s,u,c1,d-2*u,u,u,u,u,v,v,v,s])
    CHECK(out.size==16 and min(out)>=0. and min(out[list(r.UP+r.DOWN)])>0.,'pad C')
    for ids,charge in ((r.UP,a+b1+c1+d),(r.DOWN,e+f+g),(r.SW,bank)):
        CHECK(abs(sum(out[k] for k in ids)-charge)<1.e-8,'net cap KCL')
    CHECK(abs(g-b.site)<1.e-9,'C801')
    return out


def series(data,part,temp,f):
    # Derive an effective series L from the 100 kHz and 1 MHz
    # reactance shift. C in the vendor table is already apparent
    # series capacitance and includes part of the reactance.
    q=lambda hz:data[part,temp,3.5,hz]
    def X(w):
        return 1.e6/float(q(w)['C_uF'])
    H=(X(100000)-X(1000000))/(4*pi*pi*(1e12-1e10))
    resistance=float(q(f)['ESR_mOhm'])
    CHECK(.1e-9<H<1.6e-9 and resistance>0.,'intrinsic series')
    return resistance,H*1.e9


def package(data,b,loss,row,spec='hf'):
    rate={'hf':560000,'loop':50000,'unit':100000,'lf':10000}[spec]
    elem=lambda part:series(data,part,b.t.temp,rate)
    out=np.tile(elem(c.PART),(r.N,1))
    out[3]=elem(c.OTHER)
    if b.passive_l:
        out[:,1]=.85
        out[3,1]=.48
    out[:,0]=out[:,0]*loss.r_scale+loss.added_mOhm
    out[:,1]+=loss.element_nH+loss.common_nH
    return out.T*.001


def curve(data,part,temp,z,desired):
    # Interpolate in log frequency. Preserve dissipation separately
    # from the shift in inverse capacitance at 100 kHz.
    u=np.log(z.imag*1.e6/(2.*pi))
    knots=np.log(c.GRID)
    records=[data[part,temp,3.5,f]for f in c.GRID]
    rs=np.log([float(x['ESR_mOhm'])*.001 for x in records])
    cap=np.array([float(x['C_uF']) for x in records])
    inv=np.interp(u,knots,1./cap)+1./desired-1./cap[c.GRID.index(100000)]
    return np.exp(np.interp(u,knots,rs))+inv/z


def impedances(data,b,row,z,loss):
    cap=parts(b,row['SD_uF'])
    def mounted(imp):
        return imp.real*loss.r_scale+1j*imp.imag+(
            loss.added_mOhm+z*(loss.element_nH+loss.common_nH))*.001
    cols=[]
    small=(row['ESR_mOhm']+z*row['ESL_nH'])*.001
    for j,x in enumerate(cap):
        site=c.OTHER if j==3 else c.PART
        if not x:
            # Both disconnected branches are projected out of the KVL.
            CHECK(j in r.SW and row['SD_uF']==0.,'isolated port')
            cols.append(np.ones(len(z)))
            continue
        ceramic=min(x,b.t.cap[1] if j in r.UP else b.t.cap[5]*.5 if j in r.DOWN and j!=3
                    else b.site if j==3 else b.unit)
        raw=mounted(curve(data,site,b.t.temp,z,ceramic))
        if x-ceramic>1.e-8:
            raw=1./(1./raw+1./(small+1./(z*(x-ceramic))))
        cols.append(raw)
    arr=np.stack(cols,axis=1)
    CHECK(np.min(arr.real)>0.,'AC resistance')
    return arr


ig.unpack=parts
ig.package=package
ac.impedances=impedances

