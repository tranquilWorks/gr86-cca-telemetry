"""Independent installed-value limits at the interlock.

The signed sensitivity is monotonic in each leg. Bisection uses closed
integer ppm intervals. No cancellation, distribution or lifetime acceleration
factor is used for the selected or the deliberately opposed controls.
"""
from itertools import product
from math import exp,prod
from check import require
from life import stack

PRECISION=("R813","R815","R817","R819","R820")
BOTH=("R812","R814")
ENDPOINTS={"late_V":6.76,"early_V":7.94,"eight_V":8.0,"mismatch_V":.3,
           "veto3_V":.05,"abs_V":5.5}


def interval(a,b,pr,absolute,method,span=125.,change=None,trim=.0125,coef=0,
             koa_tcr=5.,r816_drift=None):
    def part(key,r,initial,tcr,after,ohm,extra=0.):
        if change and key in change[0]:
            after=change[1]
        effects=[d*1.e-6 for d in (initial,tcr*span,after,extra)]
        def side(sign):
            if method=="add":
                return r*(1+sign*sum(effects))+sign*ohm
            return r*prod(1+sign*d for d in effects)+sign*ohm
        return side(-1),side(1)
    d={k:part(k,1.e4,100.,2.,pr,.05) for k in PRECISION}
    d.update(R812=part("R812",1.e5,100.,2.,a,absolute,coef*65.),
             R814=part("R814",33200.,500.,koa_tcr,b,absolute),
             R821=part("R821",14.3,0.,0.,trim*1.e6,.05),
             R816=part("R816",40700.,500.,koa_tcr,b if r816_drift is None else r816_drift,absolute))
    def gain(top,bottom):
        return tuple(sum(d[r][1-i] for r in bottom)/
                     (sum(d[r][i] for r in top)+sum(d[r][1-i] for r in bottom))
                     for i in (1,0))
    # Compute actual attenuations independently of life.stack's gains.
    x,y=gain(("R812","R819"),("R813","R821"))
    f,g=gain(("R814","R820"),("R815",))
    j,k=gain(("R816",),("R817",))
    late=(3.11605*f-.015)/y
    early=(3.46*g+.005)/x
    card=(3.46*f-.005)/k
    veto=(3.*g+.005)/j
    return dict(late_V=late,early_V=early,eight_V=early+.050,
                mismatch_V=3.46-card,veto3_V=3.-veto,abs_V=65.*y)


def spare(result):
    return {k:(result[k]-target)*(1. if k in ("late_V","veto3_V") else -1.)
            for k,target in ENDPOINTS.items()}


def screen(emit):
    # Explicit rows validate each extreme against independent expressions.
    runs=[]
    for (p,q,extra),other,method,temp,fault in product(
            ((1300,2000,.15),(2000,2000,.15),(3500,3500,.25),
             (2000,4500,.30),(2000,5000,.35),(4500,4500,.30)),
            (1000,1500,2000,2500,3000,3500,4000,5000,8500),
            ("add","product"),(80.,100.,125.),
            ("none","PLTU_type","PLTU_10x","KOA_double_TCR","foot","R816_power")):
        kw={"coef":.10 if fault=="PLTU_type" else 1. if fault=="PLTU_10x" else 0.,
            "koa_tcr":10. if fault=="KOA_double_TCR" else 5.,
            "trim":.033 if fault=="foot" else .0125,
            "r816_drift":8700 if fault=="R816_power" else q}
        result=interval(p,q,other,extra,method,temp,**kw)
        if method=="add" and fault=="none":
            def s(v):
                return stack(v,2000,extra,other,temp,p,q)
            compare=(s(3.11605)[1],s(3.46)[2],s(3.46)[2]+.05,
                     3.46-s(3.46)[3],3.-s(3.)[4],65.*5.5/s(3.)[5])
            require(all(abs(result[k]-expected)<1.e-11 for k,expected in
                        zip(ENDPOINTS,compare,strict=True)),"divider sign check")
        # Independently oppose R809 installed limits, count U806,
        # and credit no additional discharge from the sense divider.
        bleed=1050*.9875
        bleed_hi=1050*1.0125
        sense=40700*(1-(500+kw["koa_tcr"]*temp+kw["r816_drift"])*1.e-6)-extra+10.e3*(1-(100+2*temp+other)*1.e-6)-.05
        current=50.+3.46e6*(1/bleed+1/sense)
        inj=13.e-6*bleed_hi
        at_140=inj+(3.46-inj)*exp(-.140/(bleed_hi*34.788e-6))
        limits=spare(result)
        critical=min(limits,key=limits.get)
        runs.append(dict(R812_ppm=p,R814_ppm=q,absolute_ohm=extra,RNCF_ppm=other,
             method=method,span_K=temp,excursion=fault,PLTU_ppm_V=kw["coef"],
             KOA_ppm_K=kw["koa_tcr"],R821_fraction=kw["trim"],R816_ppm=kw["r816_drift"],
             **result,combined_bleed_uA=current,remaining_uA=3600-current,
             SD_140ms_mV=at_140*1000,limiting=critical,minimum_mV=limits[critical]*1000,
             clears=limits[critical]>0))
    require(min(r["remaining_uA"] for r in runs)>0 and max(r["SD_140ms_mV"]
            for r in runs)<100.,"extended R809 and R817")
    emit("installed-history",runs)
    require(all(r["clears"] for r in runs if r["RNCF_ppm"]<=2000 and
                r["R812_ppm"]<=2000 and r["R814_ppm"]<=4500 and
                r["excursion"] in ("none","PLTU_type","PLTU_10x")) and
            any(not r["clears"] for r in runs if r["RNCF_ppm"]>=3500),
            "installed envelope extremes")
    data=[]
    # Increase additional drift of the named group only. Endpoints remain
    # independent. Unchanged arms keep their stated adverse values. Retain
    # raw endpoint + margin for the first failing integer ppm as well.
    groups={key:(key,) for key in BOTH+PRECISION+("R816",)}
    groups.update(RNCF=PRECISION,both=BOTH,all=BOTH+PRECISION+("R816",))
    for (p,q,absolute),pr,(key,group),method,coef in product(
            ((2000,2000,.15),(2000,4500,.30),(3500,3500,.25)),
            (2000,2500,3000),groups.items(),("add","product"),(0.,.1,1.)):
        def op(ppm):
            return spare(interval(p,q,pr,absolute,method,change=(group,ppm),coef=coef))
        low,high=-1,100000
        while low+1<high:
            m=(low+high)//2
            if min(op(m).values())>0:
                low=m
            else:
                high=m
        next_case=op(high)
        name=min(next_case,key=next_case.get)
        # A branch which cannot threaten the retained upper search bound
        # would need a separate open-ended witness, never a false ceiling.
        require(next_case[name]<=0 and (low<0 or min(op(low).values())>0),"installed limit")
        request=max(((p if k=="R812" else q if k in ("R814","R816") else pr)
                     for k in group))
        data.append(dict(group=key,R812_background_ppm=p,R814_background_ppm=q,
            RNCF_background_ppm=pr,absolute_ohm=absolute,method=method,PLTU_ppm_V=coef,
            first_bad_ppm=high,last_clear_ppm=low if low>=0 else "",
            limiting=name,last_clear_uV=1.e6*min(op(low).values()) if low>=0 else "",
            next_uV=next_case[name]*1.e6,reference_ppm=request))
    emit("installed-limits",data)
    primary=[r for r in data if r["R812_background_ppm"]==2000 and r["R814_background_ppm"]==2000
             and r["RNCF_background_ppm"]==2000 and r["PLTU_ppm_V"]==1.]
    require(all(r["first_bad_ppm"]>r["reference_ppm"] for r in primary),
            "independent installed ceilings")
    print("125 K coupled drift ceilings ppm",
          {k:min(r["last_clear_ppm"] for r in primary if r["group"]==k) for k in groups})
