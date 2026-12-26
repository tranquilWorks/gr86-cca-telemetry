"""Storage at 18 independent ports. Preserve the issued minimums and maximum-charge pressure."""
from pathlib import Path
import csv
from itertools import product
from math import log10
import keeper
from keeper import CHECK,h,HERE,cfg

prior=keeper.reuse('catalog')
PART=prior.PART
EXTRA,OTHER=cfg.EXTRA,cfg.OTHER
OUTER=cfg.OUTER
HOST=cfg.HOST_NOMINAL*1.56
LAST=cfg.OUTER_NOMINAL*1.56
TRIM_AGE=1.-.03*log10(87660./1000.)
SITES=(PART,OTHER,EXTRA,OUTER)
BYPASS=cfg.BYPASS_NOMINAL*1.56
DENSE=tuple(sorted(set(range(-55,126,5))|{-54,-41,-39,124}|set(range(-41,-28))))
IND={PART:.85,OTHER:cfg.R_ESL,EXTRA:cfg.L_ESL,OUTER:cfg.OUTER_ESL}
GRID,TEMPS,AGE=prior.GRID,prior.TEMPS,prior.AGE
BAND=prior.BAND
UPPER=(8*15.6+BYPASS+.156,5*15.6+(HOST+LAST)+11.716+1.608,31.668)


def load(root):
    data=prior.load(root)
    if cfg.DUAL:
        import d_model
        CHECK(Path(d_model.__file__).resolve()==(Path(root)/'d_model.py').resolve(),'aged catalog')
        CHECK((d_model.FOUR,d_model.FOUR,d_model.TWO)==(EXTRA,OTHER,OUTER),'aged parts')
        data=data|d_model.report()
    else:
        import b_model
        CHECK(Path(b_model.__file__).resolve()==(Path(root)/'b_model.py').resolve(),'balance catalog')
        data=data|b_model.report()
        if cfg.MODELS:
            import c_model
            CHECK(Path(c_model.__file__).resolve()==(Path(root)/'c_model.py').resolve(),'trim catalog')
            CHECK((c_model.TRIM,b_model.ALT)==(EXTRA,OTHER),'trim parts')
            data=data|c_model.report()
        else:
            CHECK((b_model.AUX,b_model.HOST)==(EXTRA,OTHER),'balancing parts')
    with (Path(root)/'k-esl-HOLD.csv').open()as stream:
        entries={s['MPN']:s for s in csv.DictReader(stream)}
    if cfg.MODELS:
        with (Path(root)/cfg.MODELS[-1]).open()as stream:
            entries.update((s['MPN'],s) for s in csv.DictReader(stream))
    for key,value in IND.items():
        entry=entries[key]
        CHECK(entry['model_digest']==data[key,25,3.5,100000]['model_digest'] and entry['status']=='HOLD'
              and max(abs(value-float(entry[k]))for k in ('min_nH','max_nH'))<1e-6,
              'network inductance')
    return data


def band(part):
    return .05 if part==PART else cfg.L_BAND if part==EXTRA else .10


def value(data,part,temperature,hz,retention,adjust=True,tolerance=None,v=3.5):
    if tolerance is None:
        tolerance=1.-band(part)
    return prior.value(data,part,temperature,hz,retention,adjust,tolerance,v)


def aggregate(unit,site,extra,far,age):
    a,b,d=prior.aggregate(unit,site,age)
    return a+extra,b+far,d


def record(label,t,hz,age,unit,site,extra,far,measure):
    a,b,c=measure
    need=max((53.-a+8*unit)/8.,(38.-b+5*unit)/5.,(12.-c+2*unit)/2.)
    need_age=max(53./a,38./b,12./c)*age
    return dict(scenario=label,degC=t,Hz=hz,retention=age,unit_uF=unit,C801_uF=site,
                C216_uF=far,C185_uF=extra,local_uF=a,remote_uF=b,socket_uF=c,unconnected_uF=a+b,
                local_spare_uF=a-53.,remote_spare_uF=b-38.,socket_spare_uF=c-12.,
                requires_unit_uF=need,requires_joint_retention=need_age if label not in ('maximum','tenYears')else'',
                direct_charge_uC=(a+b)*3.46,all_minimum=all(x>=y for x,y in zip(measure,BAND)))


def split_values(data,age=.85,printed=False):
    return tuple(prior.independent(data,p,age,1.-band(p),printed)for p in SITES)


def aged(data):
    # Each trim gets the 1,000 h basis only in the explicit D control.
    # Small parallel capacitors retain the independent .85 factor.
    CHECK(cfg.DUAL,'trim reference')
    return tuple(prior.independent(data,p,age,1.-band(p),True)
                 for p,age in zip(SITES,(AGE,TRIM_AGE,TRIM_AGE,TRIM_AGE),strict=True))


def floors(data):
    temps=sorted({t for p,t,v,f in data if p==PART and v==3.5 and f==100000})
    CHECK(tuple(temps)==DENSE,'temperature schedule')
    for hz,age in product((100000,'band'),(AGE,.85,.70)):
        samples=[]
        for t in temps:
            parts=tuple(value(data,p,t,hz,age) for p in SITES)
            samples.append(parts)
            yield record('joint',t,hz,age,*parts,aggregate(*parts,age))
        weak=tuple(map(min,zip(*samples)))
        yield record('independent','',hz,age,*weak,aggregate(*weak,age))
    for label,printed in (('separate',False),('ratedTCC',True)):
        for age in (AGE,.85,.70):
            v=split_values(data,age,printed)
            yield record(label,'','1e5',age,*v,aggregate(*v,age))
    if cfg.DUAL:
        v=aged(data)
        yield record('tenYears','','1e5',.85,*v,aggregate(*v,.85))
    for name,unit,site,extra,far in (('rounded',*cfg.RATED),('lower',*cfg.LOWER),
             ('test',*cfg.TEST),('early',6.2,*cfg.TEST[1:])):
        yield record(name,'','band',.85,unit,site,extra,far,aggregate(unit,site,extra,far,.85))
    CHECK(abs(sum(UPPER[:2])-cfg.DIRECT)<1e-8,'upper nominal')
    for sd in (31.668,34.788,54.632):
        yield record('maximum','','',1.,15.6,HOST,BYPASS,LAST,UPPER[:2]+(sd,))


def charges(data):
    nodes=(0.,.6,1.2,1.8,2.4,2.7,3.,3.4,3.46)
    for t,f in product(TEMPS,(100,1000,10000,100000)):
        def on(part,volts):
            return value(data,part,t,f,1.,False,1.+band(part),v=volts)
        v=tuple((13*on(PART,x)+(on(OTHER,x)+on(OUTER,x))+on(EXTRA,x)+13.48)
                for x in (*nodes[:-1],3.5))
        q0=q1=q2=0.
        for i,(a,b) in enumerate(zip(nodes,nodes[1:])):
            first,second=v[i:i+2]
            end=second if b<3.46 else first+(second-first)*.6
            q0+=(b-a)*min(first,second)
            q1+=(b-a)*.5*(first+end)
            q2+=(b-a)*max(first,second)
        yield dict(temp=t,Hz=f,peak_direct_uF=max(v),end_direct_uF=v[-2]+.6*(v[-1]-v[-2]),
                   lower_uC=q0,linear_uC=q1,upper_uC=q2,stress_uC=cfg.DIRECT*3.46,
                   average_uF=q1/3.46,charge_spare_uC=cfg.DIRECT*3.46-q2)

