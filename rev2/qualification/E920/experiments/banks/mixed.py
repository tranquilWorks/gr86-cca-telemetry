"""A 22 µF C157 with seven 10 µF local ceramics. Unfitted groups, unchanged controller."""
from dataclasses import dataclass, replace
from math import pi
from profiles import m, cases, crossed
import tens as t
import ac
import ramp
import wave
import ten_start


@dataclass(frozen=True)
class Mixed(t.Build):
    rout: float
    lout: float

    def summary(self):
        return super().summary() | dict(C157=m.M22,C157_uF=self.t.cap[2],
                                      outer_mOhm=self.rout,outer_nH=self.lout)

    def series(self,data,spec):
        key=m.M22,self.t.temp,3.46
        r=data[(*key,50000 if spec=='loop' else 560000)][0].real*1000.
        x=data[(*key,2000000)][0].imag
        c=data[(*key,100000)][1]
        l=(x+1.e6/(2.*pi*2.e6*c))*1.e9/(2.*pi*2.e6)
        m.require(.05<l<5.,'C157 ESL')
        return r,l

    def dynamic_ports(self,data,loss,row,spec):
        # The issued eight-node model has one state per cluster. The
        # outward route at each cluster is imposed either on every package
        # or on none. The frequency solve also checks a true split.
        es,el=t.scalar(data,self,loss,spec)
        r22,l22=self.series(data,spec)
        resistance=[]
        inductance=[]
        for i,n in enumerate(self.counts()):
            if not n:
                r,l=row['ESR_mOhm'],row['ESL_nH']
            else:
                if i==6:
                    x,y=r22*loss.r_scale,l22+loss.element_nH
                else:
                    x,y=es,el
                r=x/n+loss.added_mOhm
                l=y/n+loss.common_nH
                if n>1:
                    r+=self.rout
                    l+=self.lout
            resistance.append(.001*r)
            inductance.append(.001*l)
        return resistance,inductance

    def complex_ports(self,data,loss,z):
        # Keep original site local to its own pads. Each added site
        # sees the outer impedance on the way to the original terminal.
        w=z.imag*1.e6
        p=m.M22,self.t.temp,3.46
        scale=self.t.cap[2]/data[(*p,self.t.hz)][1]
        z22=ac.impedances(data,m.M22,self.t.temp,w,self.t.hz,3.46,scale)
        z10=t.base_series(data,self,w/(2.*pi))*.001
        def shell(val):
            return val.real*loss.r_scale+1j*val.imag+z*loss.element_nH*.001
        inner=shell(z10)
        outer=inner+(self.rout+z*self.lout)*.001
        common=(loss.added_mOhm+z*loss.common_nH)*.001
        def leg(n):
            return 1./(1./inner+(n-1.)/outer)+common
        def load(row):
            base=(row['ESR_mOhm']+z*row['ESL_nH'])*.001
            a,b,c,d=self.local
            e,f=self.remote
            def with_small(n,extra):
                m.require(extra>0.,'parallel ceramic')
                return 1./(1./leg(n)+1./(base+1./(z*extra)))
            cs=self.t.cap
            each=[with_small(a,cs[0]-a*self.unit),with_small(e,cs[4]-e*self.unit),leg(f),
                  base+1./(z*cs[6]),leg(b),shell(z22)+common,leg(d)]
            if row['SD_uF']:
                sd=with_small(2,cs[7]-2.*self.unit)+row['series_SD_ohm']+z*.005
                each[3]=1./(1./each[3]+1./sd)
            return m.np.stack(each,axis=1)
        return load


def make(data,name,temp=-55,age=.85,hz=100000,local=(3,1,1,3),remote=(3,3),delta=None,
         route=(0.,0.),u10=None,u22=None):
    if delta is not None:
        u10=15.6
        u22=34.32
    base=t.bank(data,name,age,.4,temp=temp,hz=hz,
                local=local,remote=remote,unit=u10,extra=delta or 0.)
    c=list(base.t.cap)
    c[2]=data[m.M22,temp,3.46,hz][1]*.9*age if u22 is None else u22
    m.require(sum(local)==8 and local[2]==1 and sum(remote)==6,'mixed count')
    if delta is not None:
        m.require(abs(sum(c[:7])-264.592-delta)<1e-7,'mixed max')
    return Mixed(base.name,replace(base.t,cap=tuple(c)),base.unit,base.local,base.remote,
                 t.TY,*route)


def trials(data):
    yield make(data,'mixed')
    yield make(data,'outer',route=(10.,5.))
    yield make(data,'long',route=(30.,10.))
    yield make(data,'mixedUpper',delta=1.608)
    yield make(data,'mixedBasic',delta=0.)
    yield make(data,'warm',temp=125)
    yield make(data,'rated',temp=-40)
    yield make(data,'slow',hz=1000)
    yield make(data,'equal',local=(2,2,1,3))
    yield make(data,'heavy',local=(1,1,1,5),remote=(1,5),route=(10.,5.))
    yield make(data,'light',local=(4,2,1,1),remote=(5,1),route=(10.,5.))
    yield make(data,'life70',age=.7)
    yield make(data,'pressure620',u10=6.2,u22=9.5)


def floors(data):
    for (temp,v,f),(age,k) in m.product(t.profiles_rail(),((.90,.8),(.90,.4),(.85,.4),(.70,.4))):
        a=data[t.TY,temp,v,f][1]*.9
        b=data[m.M22,temp,v,f][1]*.9
        local=7.*a+b+.1*.68*.6
        remote=6.*a+6.4*.68*.6
        card=2.*a+.1*.68*.6
        need=53./local,(38.-k*m.C801_BASE)/remote,12./card
        yield dict(temp_C=temp,V=v,Hz=f,life=age,k801=k,C10_uF=a*age,C22_uF=b*age,
                   local_spare_uF=local*age-53.,remote_spare_uF=remote*age+k*m.C801_BASE-38.,
                   socket_spare_uF=card*age-12.,required_age=max(need),
                   C10_min_uF=(53.-(b+.1*.68*.6)*age)/7.,C22_min_uF=53.-(7.*a+.1*.68*.6)*age)


def frequency(data):
    for b in trials(data):
        for loss in t.LOSSES:
            yield t.ac_test(data,b,loss,cases(b.t,True),'selected',600)
        if b.name in ('mixed','outer','long','mixedUpper','life70'):
            for loss in (t.BASE,t.CROSS,t.HIGH):
                yield t.ac_test(data,b,loss,cases(b.t,True,custom=crossed()),'crossed')


def dynamics(data,jobs):
    groups={b.name:b for b in trials(data)}
    with m.ProcessPoolExecutor(jobs) as pool,m.TemporaryDirectory() as tmp:
        exe=m.s.build(tmp,t.dynamic_code(wave.source()))
        def run(name,loss=t.BASE,kind='selected',band='hf'):
            b=groups[name]
            row=t.run_step(data,pool,exe,b,loss,band,kind)
            print('mixed',name,loss.label,band,kind,row['misses'],row['card_misses'],
                  row['low_mV'],row['high_mV'],flush=True)
            return row
        for name in ('mixed','outer','long','mixedUpper'):
            for loss in (t.BASE,t.CROSS,t.HIGH):
                yield run(name,loss)
        for name in list(groups)[4:]:
            yield run(name)
        for loss in (t.BARE,t.LOW,t.REMOTE,t.TALL):
            yield run('mixed',loss)
        yield run('mixed',band='loop')
        for name in ('mixed','outer','mixedUpper'):
            yield run(name,kind='fine')
            yield run(name,kind='crossed')


def starts(data,jobs):
    banks={b.name:b for b in trials(data)}
    def generate():
        i=0
        for key in ('mixedUpper','mixed','outer','long','mixedBasic'):
            for sign,V,f,fast in m.product((-1,1),(4.55,5.1),(570.,1090.),(True,False)):
                i+=1
                yield ten_start.launch(data,banks[key],'M'+str(i),t.BASE,-40 if sign<0 else 125,
                      sign,V,4.352,f,.1,fast,key)
    with m.ProcessPoolExecutor(jobs) as pool,m.TemporaryDirectory() as tmp:
        exe=m.s.build(tmp,t.dynamic_code(ramp.code()))
        yield from pool.map(m.starting.solve,((exe,a) for a in generate()))

