"""Distributed 10 µF bank trials on the original eight-terminal extraction."""
from dataclasses import dataclass
from math import pi
import model as m
import profiles
import ac
import wave

TY='MCAST32MSB7106KPNA01'
KE='C1210C106J3RACAUTO'


def read_ten(base):
    rows=m.read(base/'ten-HOLD.csv')
    data={}
    for r in rows:
        key=r['MPN'],int(r['degC']),float(r['V']),int(r['Hz'])
        m.require(key[0]==TY and key not in data and r['status']=='HOLD','TY10 input')
        z=complex(float(r['R_mOhm']),float(r['X_mOhm']))*.001
        data[key]=z,float(r['series_uF']) if r['series_uF'] else None
    m.require(len(data)==7*9*13,'TY10 coverage')
    return data


@dataclass(frozen=True)
class Loss:
    r_scale: float
    added_mOhm: float
    element_nH: float
    common_nH: float
    label: str


# Hold all new routing impedance outside the issued conductor matrix.
# Shared mounting impedance is added once per group, never once per part.
BARE=Loss(1.,0.,0.,0.,'bare')
BASE=Loss(1.,.5,.25,.25,'mounted')
LOW=Loss(.5,0.,0.,0.,'half-R')
HIGH=Loss(2.,4.,1.,2.,'high-RL')
CROSS=Loss(.5,.0,.25,2.,'low-R-high-L')
REMOTE=Loss(1.,.5,.25,2.,'common-2n')
TALL=Loss(1.,1.,.5,5.,'common-5n')
LOSSES=(BARE,BASE,LOW,HIGH,CROSS,REMOTE,TALL)


@dataclass(frozen=True)
class Build:
    name: str
    t: profiles.Test
    unit: float
    local: tuple
    remote: tuple
    part: str

    def summary(self):
        x=self.t.summary()
        del x['local47'],x['remote47']
        return x|dict(part=self.part,unit_uF=self.unit,local_sites=' '.join(map(str,self.local)),
                      remote_sites=' '.join(map(str,self.remote)),socket_sites=2)

    def counts(self):
        a,b,c,d=self.local
        return (a,*self.remote,0,2,b,c,d)


def bank(data,label,age=.9,k=.8,temp=-40,part=TY,unit=None,local=(2,2,2,3),
         remote=(3,3),hz=50000,extra=0.,rc=profiles.FITTED):
    old=unit
    if unit is None:
        unit=data[part,temp,3.46,hz][1]*.9*age
    small=.8*.85*age*.60
    hi=unit==15.6
    left=.156 if hi else .1*small
    right=11.872-.156+extra if hi else 6.4*small
    site=15.6 if hi else m.C801_BASE*k
    sd=2*unit+(.468 if hi else .1*small)
    a,b,c,d=[v*unit for v in local]
    e,f=[v*unit for v in remote]
    t=profiles.Test(label,(a+left,b,c,d,e+right,f,site,sd),profiles.BASE,
                    temp,age,.60,k,hz,rc,'upper' if hi else 'fixed' if old is not None else 'joint','self')
    m.require(len(local)==4 and min(*local,*remote)>0,'multiplicity')
    return Build(label,t,unit,local,remote,part)


def targets(data):
    yield bank(data,'TY90')
    yield bank(data,'TY85',.85,.4)
    yield bank(data,'TY95',.85,.4,remote=(3,2))
    yield bank(data,'TY86',.85,.4,local=(2,2,2,2),remote=(3,3))
    yield bank(data,'K620',part=KE,unit=6.2)
    yield bank(data,'TY620',unit=6.2)
    yield bank(data,'TY620poor',.85,.4,unit=6.2)
    yield bank(data,'TY620small',.85,.4,unit=6.2,remote=(3,2))
    yield bank(data,'TYupper',unit=15.6)
    yield bank(data,'TYupper95',unit=15.6,remote=(3,2))
    yield bank(data,'TY70',.7,.4)
    yield bank(data,'TYhot',temp=125)
    yield bank(data,'TY55',temp=-55,age=.85,k=.4)
    yield bank(data,'TYflip',local=(3,2,2,2),remote=(2,3))
    yield bank(data,'TYlowC801',.90,.4)
    yield bank(data,'TY1k',hz=1000)
    yield bank(data,'TY100k',hz=100000)


def base_series(data,b,f):
    if b.part==KE:
        x=m.np.array([100.,1e3,10e3,25e3,50e3,100e3,385e3,560e3])
        y=m.np.array([2000.,200.,30.,14.,10.,8.,6.3,6.3])
        r=m.np.exp(m.np.interp(m.np.log(f),m.np.log(x),m.np.log(y)))
        return r+1j*(2*pi*f*.75e-6-1.e9/(2*pi*f*b.unit))
    # Interpolate only below 1 MHz and between actual frequency knots.
    # A fixed low or upper allocation shifts only inverse capacitance.
    scale=b.unit/data[TY,b.t.temp,3.46,b.t.hz][1]
    return 1.e3*ac.impedances(data,TY,b.t.temp,2*pi*f,b.t.hz,3.46,scale)


def physical(data,b,loss,z):
    # Per-device terminal data in mOhm. Combine independently placed
    # small bypasses before joining each group to the board.
    if hasattr(b,"complex_ports"):
        return b.complex_ports(data,loss,z)
    f=z.imag*1e6/(2.*pi)
    series=base_series(data,b,f)
    elementary=(series.real*loss.r_scale+1j*series.imag+z*loss.element_nH)*.001
    common=(loss.added_mOhm+z*loss.common_nH)*.001
    def leg(n):
        return elementary/n+common
    def load(row):
        base=(row['ESR_mOhm']+z*row['ESL_nH'])*.001
        a,b0,c,d=b.local
        e,f0=b.remote
        def with_small(n,extra):
            t=leg(n)
            return 1./(1./t+1./(base+1./(z*extra)))
        cs=b.t.cap
        each=[with_small(a,cs[0]-a*b.unit),with_small(e,cs[4]-e*b.unit),leg(f0),
              base+1./(z*cs[6]),leg(b0),leg(c),leg(d)]
        if row['SD_uF']:
            sd=with_small(2,cs[7]-2.*b.unit)+row['series_SD_ohm']+z*.005
            each[3]=1./(1./each[3]+1./sd)
        return m.np.stack(each,axis=1)
    return load


def scalar(data,b,loss,spec='hf'):
    # For the switched approximation preserve marked C and independently
    # test switching-frequency and loop-band dissipation. De-embed the
    # measured capacitance shift at 100 kHz before extracting ESL.
    if b.part==TY:
        p=b.part,b.t.temp,3.46
        r=data[(*p,50000 if spec=='loop' else 560000)][0].real*1e3
        hf=data[(*p,2000000)][0]
        cap=data[(*p,100000)][1]
        l=(hf.imag+1.e6/(2.*pi*2.e6*cap))*1.e9/(2.*pi*2.e6)
        m.require(.05<l<5.,'inductive estimate')
    else:
        r=10. if spec=='loop' else 6.3
        l=.75
    return r*loss.r_scale,l+loss.element_nH


def vectors(data,b,loss,row,spec='hf'):
    if hasattr(b,"dynamic_ports"):
        return b.dynamic_ports(data,loss,row,spec)
    es,el=scalar(data,b,loss,spec)
    if spec=='legacy':
        r,l=row['ESR_mOhm'],row['ESL_nH']
        return [(r if 1<=j<=4 else 1.2*r)*.001 for j in range(8)],[
                (l if 1<=j<=4 else 1.2*l)*.001 for j in range(8)]
    # One group per switched node. Per-package ESR and ESL divide by
    # count. Added common resistance and inductance follow the group.
    vec=b.counts()
    return ([(es/q+loss.added_mOhm if q else row['ESR_mOhm'])*.001 for q in vec],
            [(el/q+loss.common_nH if q else row['ESL_nH'])*.001 for q in vec])


def dynamic_code(src):
    def replace(old,new):
        nonlocal src
        m.require(src.count(old)==1,old)
        src=src.replace(old,new)
    replace('getline(in,tail);','getline(in,tail);Vec Rgroup{},Lgroup{};')
    replace('throw runtime_error("missing tap");','''throw runtime_error("missing tap");
            for(auto *vec:{&Rgroup,&Lgroup})for(auto &q:*vec)
                if(!(extra_columns>>q) || !(q>0.))throw runtime_error("group losses");''')
    replace('r[j]=es*((j==0 || j>=5)?1.2:1.);','r[j]=Rgroup[j];')
    replace('l[j]=el*((j==0 || j>=5)?1.2:1.);','l[j]=Lgroup[j];')
    return src


def cmds(data,b,loss,spec='hf',**kw):
    rows=[]
    for row,line in profiles.cases(b.t,**kw):
        r,l=vectors(data,b,loss,row,spec)
        rows.append((row,' '.join([line,*map(str,r+l)])))
    return rows


def summary(b,loss,band):
    return b.summary()|dict(profile=loss.label,band=band,loss_factor=loss.r_scale,
                    element_added_nH=loss.element_nH,cluster_R_mOhm=loss.added_mOhm,cluster_L_nH=loss.common_nH)


def ac_test(data,b,loss,grid,tag,points=300):
    rows=[]
    for row,_ in grid:
        def net(z):
            return physical(data,b,loss,z)(row)
        rows.append(ac.measure(data,b.t,row,'TY10',points,ports=net))
    ret=ac.summary(b.t,'Ztable',tag,points,rows)
    return summary(b,loss,'complex')|{k:v for k,v in ret.items() if k not in b.t.summary()}


def ac_panel(data):
    omega=2.*pi*m.np.array(m.FREQUENCIES)
    for t in profiles.TEMPS:
        z=ac.impedances(data,TY,t,omega,1000,3.46,1.)
        raw=m.np.array([data[TY,t,3.46,f][0] for f in m.FREQUENCIES])
        m.require(m.np.max(m.np.abs(z-raw))<1.e-12,'10uF knot reproduction')
    rows=[]
    for b in targets(data):
        grid=profiles.cases(b.t,True)
        print('AC',b.name,flush=True)
        for loss in LOSSES:
            rows.append(ac_test(data,b,loss,grid,'selected',600))
        if b.name in ('TY90','TY85','TY55','TY620','K620','TYupper'):
            grid=profiles.cases(b.t,True,custom=profiles.crossed())
            for loss in (BASE,CROSS,HIGH):
                rows.append(ac_test(data,b,loss,grid,'crossed'))
    return rows


def step_suite(data):
    groups={b.name:b for b in targets(data)}
    for name in ('TY85','TY55','TY620','TYupper','TY90','TY70','TYhot','K620'):
        b=groups[name]
        for loss in (BASE,CROSS,HIGH) if name in ('TY85','TY55','TY620','TYupper') else (BASE,):
            yield b,loss,'hf','selected'
    for b in groups.values():
        if b.name not in ('TY85','TY55','TY620','TYupper','TY90','TY70','TYhot','K620'):
            yield b,BASE,'hf','selected'
    for name in ('TY85','TY620','TYupper'):
        for loss in (BARE,LOW,REMOTE,TALL):
            yield groups[name],loss,'hf','selected'
        yield groups[name],BASE,'loop','selected'
    for name in ('TY85','TY620'):
        for los in (BASE,CROSS):
            yield groups[name],los,'hf','fine'
    for name in ('TY85','TY620','TYupper'):
        yield groups[name],BASE,'hf','crossed'
    yield groups['TY85'],BASE,'legacy','selected'


def run_step(data,pool,exe,b,loss,spec,kind):
    deck=cmds(data,b,loss,spec,custom=profiles.crossed() if kind=='crossed' else None,
              step=.005 if kind=='fine' else None)
    rows=m.run_steps(pool,exe,deck)
    v=wave.summary(b.t,rows,kind)
    # Exact reproduction when substituting the per-group ESR/ESL
    # implied by the original controller. Units are microhenry and ohm.
    if spec=='legacy':
        with m.TemporaryDirectory() as tmp:
            old=m.s.build(tmp,wave.source())
            ref=m.run_steps(pool,old,profiles.cases(b.t))
            m.require(m.b_sweep.digest(rows)==m.b_sweep.digest(ref),'controlled per-group identity')
    es,el=scalar(data,b,loss,spec)
    return summary(b,loss,spec)|dict(unit_R_mOhm=es if spec!='legacy' else '',
                  unit_L_nH=el if spec!='legacy' else '')|{k:a for k,a in v.items() if k not in b.t.summary()}


def step_panel(data,jobs):
    rows=[]
    with m.TemporaryDirectory() as tmp,m.ProcessPoolExecutor(jobs) as pool:
        exe=m.s.build(tmp,dynamic_code(wave.source()))
        for i,(b,loss,spec,kind) in enumerate(step_suite(data)):
            r=run_step(data,pool,exe,b,loss,spec,kind)
            print('step',i,b.name,loss.label,r['misses'],r['card_misses'],flush=True)
            rows.append(r)
    return rows


def sweep_floor(data):
    for layout in ((9,6),(9,5),(8,6)):
        a,b=layout
        for (t,v,hz),(age,k) in m.product(profiles_rail(),((.90,.8),(.9,.4),(.85,.4),(.70,.4))):
            z,unit=data[TY,t,v,hz]
            scale=.8*.85*.6
            gain=.90*unit
            # Solve required minimum retained fraction for each group
            # with C801 already given its separate low history.
            need=(53./(a*gain+.1*scale),(38.-k*m.C801_BASE)/(b*gain+6.4*scale),
                  12./(2*gain+.1*scale))
            yield dict(local=a,remote=b,temp_C=t,rail_V=v,hz=hz,age=age,k801=k,model_uF=unit,
                       element_uF=age*gain,local_spare_uF=(a*gain+.1*scale)*age-53.,
                       remote_spare_uF=(b*gain+6.4*scale)*age+k*m.C801_BASE-38.,
                       socket_spare_uF=(2*gain+.1*scale)*age-12.,required_age=max(need),
                       governing=('local','remote','socket')[need.index(max(need))])


def profiles_rail():
    return list(m.product(profiles.TEMPS,(3.,3.46),m.FREQUENCIES[:6]))

