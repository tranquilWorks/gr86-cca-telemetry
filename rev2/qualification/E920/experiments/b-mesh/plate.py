"""Component assignment on the 18-port source, remote, and switched network."""
from dataclasses import replace
import catalog as c
import keeper
from keeper import cfg
from basis import Bank,profiles,tens as t,r,h,m,np,CHECK,ac,ig

common=keeper.reuse('plate')
setpoint=common.setpoint


def make(name,u,k,j,w,temp=-40,age=.85,source='explicit',socket=None,extra=0.,upper=False,
         scales=(1.,1.)):
    if upper:
        CHECK(u==15.6 and abs(k-c.HOST)<1.e-9 and abs(j-c.BYPASS)<1.e-9 and
              abs(w-c.LAST)<1.e-9 and extra in (0.,1.608),
              'maximum charge')
        L,R,S=.156,11.716+extra,.468
    else:
        L,R,S=[n*(.80*.85*.60*age) for n in (.1,6.4,.1)]
    a,b=scales
    # Sites C180,C181 join C179, C182,C183 join C155. C185 is
    # represented near C156 for construction of eight-port stimuli.
    cap=(3*u*a+L,u*a+j,u*a,3*u*a,3*u*b+R,2*u*b+w,k,
         2*u+S if socket is None else socket)
    desc=profiles.Test(name,cap,profiles.BASE,temp,age,.60,k/m.C801_BASE,
                       100000,profiles.FITTED,source,'self')
    return Bank(name,desc,u,k,j,'3.5V',remote_aux=w)


def from_table(data,temp):
    def get(part):
        plus=1. if temp==25 else 1.+c.band(part)
        return c.value(data,part,temp,100000,1.,False,plus)
    return make('linked'+str(temp),get(c.PART),get(c.OTHER),get(c.EXTRA),get(c.OUTER),temp,1.,'joint')


def scenarios(data):
    if cfg.DUAL:
        CHECK(max(abs(x-y)for x,y in zip(cfg.RATED,c.aged(data),strict=True))<1.e-9,'rated age assignment')
    b=make('rated',*cfg.RATED,source='tenYears' if cfg.DUAL else 'explicit')
    yield b
    yield make('lower',*cfg.LOWER)
    yield make('upper',15.6,c.HOST,c.BYPASS,c.LAST,temp=125,age=1.,extra=1.608,upper=True)
    yield make('basic',15.6,c.HOST,c.BYPASS,c.LAST,temp=125,age=1.,upper=True)
    yield setpoint(b,'highLoss',temp=-55)
    yield setpoint(b,'lowLoss',temp=125)
    yield setpoint(b,'fixture8',8.)
    yield setpoint(b,'fixture816',8.16)
    yield setpoint(b,'charged',34.788)
    yield setpoint(b,'absent',0.)
    for label,hz,age in (('coarse',100000,c.AGE),('dense','band',c.AGE),
                         ('life85','band',.85),('life70','band',.70)):
        def weakest(part):
            return min(c.value(data,part,t,hz,age)for t in c.DENSE)
        yield make(label,weakest(c.PART),weakest(c.OTHER),weakest(c.EXTRA),weakest(c.OUTER),-40,age,
                   'independent with -40 ESR')
    yield make('narrow',*cfg.TEST)
    L,R,_=c.aggregate(0.,0.,0.,0.,.85)
    u,k,j,w=cfg.RATED
    pop=make('floor',u,k,j,w,source='exact floors',socket=12.,
               scales=((53.-L-j)/(8*u),(38.-R-(k+w))/(5*u)))
    CHECK(max(map(abs,m.margin(pop.t.cap)))<1.e-8,'53 / 38 / 12')
    yield pop
    for temp in (-55,-40,25,125):
        yield from_table(data,temp)


def parts(b,bank):
    a,b1,u,d,e,f,g,_=b.t.cap
    v=(f-b.second)*.5
    s=min(bank*.5,b.unit)
    out=np.array([a-2*u,e-2*v,v,g,bank-s,b1-b.little,u,d-2*u,u,u,u,u,v,v,v,b.second,s,b.little])
    CHECK(out.size==18 and min(out)>=0. and min(out[list(r.UP+r.DOWN)])>0.,'pad C')
    for ids,charge in ((r.UP,a+b1+u+d),(r.DOWN,e+f+g),(r.SW,bank)):
        CHECK(abs(sum(out[k] for k in ids)-charge)<1.e-8,'cap KCL')
    CHECK(abs(g-b.site)<1.e-9 and abs(u-out[5])<1.e-9,'balancing split')
    return out


def part(j):
    return {17:c.EXTRA,15:c.OUTER,3:c.OTHER}.get(j,c.PART)


def series(data,key,temp,f):
    item=data[key,temp,3.5,f]
    return float(item['ESR_mOhm']),c.IND[key]


def package(data,b,loss,row,spec='hf'):
    rate={'hf':560000,'loop':50000,'unit':100000,'lf':10000}[spec]
    out=np.array([series(data,part(j),b.t.temp,rate)for j in range(18)])
    out[:,0]=out[:,0]*loss.r_scale+loss.added_mOhm
    out[:,1]+=loss.element_nH+loss.common_nH
    return out.T*.001


def impedances(data,b,row,z,loss):
    caps=parts(b,row['SD_uF'])
    def mounted(imp):
        return imp.real*loss.r_scale+1j*imp.imag+(
            loss.added_mOhm+z*(loss.element_nH+loss.common_nH))*.001
    cols=[]
    small=(row['ESR_mOhm']+z*row['ESL_nH'])*.001
    for j,x in enumerate(caps):
        if not x:
            CHECK(j in r.SW and row['SD_uF']==0.,'unloaded card')
            cols.append(np.ones(len(z)))
            continue
        ceramic=min(x,caps[6] if j==0 else caps[2]if j==1 else b.unit if j==4 else x)
        raw=mounted(common.curve(data,part(j),b.t.temp,z,ceramic))
        if x-ceramic>1.e-8:
            raw=1./(1./raw+1./(small+1./(z*(x-ceramic))))
        cols.append(raw)
    arr=np.stack(cols,axis=1)
    CHECK(np.min(arr.real)>0.,'positive real parts')
    return arr


ig.unpack=parts
ig.package=package
ac.impedances=impedances

