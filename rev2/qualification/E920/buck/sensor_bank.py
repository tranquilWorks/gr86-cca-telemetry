"""C501/C533 differential charge and intervention screen for the oil port.

Each capacitance is in microfarads and each rate is fractional per decade.
Reference humidity, field, AC amplitude and temperature are independent
inputs. The models cannot identify a capacitor from its marking alone.
"""
from itertools import product
from math import log10, ceil
from inlet import require
from sensor_port import consume, LIMITS

MAIN='C0805C106J8RACAUTO'
SAM='CS2012X7R475K250NRE'
KEM='C0805C475J3RACAUTO'
BANK={
    MAIN:(10.,.05,48.,.03,10.),
    SAM:(4.7,.10,24.,.03,10.6),
    KEM:(4.7,.05,48.,.03,21.3),
}
# The Samwha initial test follows heat treatment and a 24 h wait.
# No Samwha 3% limit was identified. Include zero and 5% separately.
HOURS=(1.,4.,12.,22.,24.,26.,48.,72.,168.,336.,720.,1000.,2000.,
       4383.,8766.,43830.,87660.,131490.)
TOP=5.15/23.75
EDGE=.220


def transfer(hours,evaluation,reference,rate):
    # Normalize either directly at the referee point or against a
    # 1-hour capacitance. Power-law extrapolation is a third control.
    if evaluation=='reference':
        return 1-rate*log10(hours/reference)
    if evaluation=='hour':
        return (1-rate*log10(hours))/(1-rate*log10(reference))
    if evaluation=='compound':
        return (1-rate)**log10(hours/reference)
    raise ValueError(evaluation)


def coefficients(part,hours,evaluation,rate,signed):
    nom,tol,ref,k,_=BANK[part]
    ageing=transfer(hours,evaluation,ref,rate if part==SAM else k)
    initial=nom*(1.+signed*tol)
    return initial,ageing,initial*ageing


def coefficient_band(first,second,thermal=1.):
    lo=.85*thermal*(first[0]+second[0])
    hi=1.15*(first[1]+second[1])
    return lo,hi


def envelope():
    for second in (SAM,KEM):
        for age,scheme,rate in product(HOURS,('reference','hour','compound'),
                                      (0.,.03,.05)if second==SAM else (.03,)):
            a,b=[coefficients(MAIN,age,scheme,.03,s)for s in (-1,1)]
            x,y=[coefficients(second,age,scheme,rate,s)for s in (-1,1)]
            lo,hi=coefficient_band((a[2],b[2]),(x[2],y[2]))
            # A common transfer factor is *required* if both parts
            # respond identically. It is not a predicted DC-bias curve.
            fr,li,up=(LIMITS['fresh']/lo,LIMITS['life']/lo,LIMITS['upper']/hi)
            yield dict(first=MAIN,second=second,hours=age,scheme=scheme,second_loss=rate,
                    first_ref_h=BANK[MAIN][2],second_ref_h=BANK[second][2],
                    first_min_uF=a[0],second_min_uF=x[0],first_max_uF=b[0],second_max_uF=y[0],
                    first_age=a[1],second_age=x[1],
                    lower_at_25C_uF=a[2]+x[2],upper_at_25C_uF=b[2]+y[2],
                    low_85pct_uF=lo,high_115pct_uF=hi,
                    required_factor_fresh=fr,required_factor_life=li,maximum_factor=up,
                    fresh_factor_span=up-fr,life_factor_span=up-li,
                    DC_only_fresh=lo>=11.20 and hi<=18.40,
                    DC_only_life=lo>=9.40 and hi<=18.40)


def profiles():
    # AC amplitude versus referee, then maximum differential loss at
    # +220 mV. Independently bias C501 and C533. The profile is a test
    # stimulus. Q is the integral of C, not C at the far endpoint times V.
    hypotheses=(
       ('flat',1.,1.,0.,0.),
       ('light',1.,1.,.02,.01),
       ('positive',1.02,1.02,0.,0.),
       ('asymmetric',.95,.8,.04,.01),
       ('low_AC',.8,.8,.02,.02),
       ('high_sensitivity',.7,.75,.05,.05),
       ('only_first',.8,1.,.02,.01),
       ('only_second',1.,.8,.02,.01),
       ('mixed',.90,.95,.02,.01))
    for second in (SAM,KEM):
        for h,(name,s1,s2,dc1,dc2),rate in product(
              (1.,24.,48.,168.,336.,4383.,8766.,87660.),
              hypotheses,(0.,.03,.05)if second==SAM else (.03,)):
            a,b=(coefficients(MAIN,h,'reference',.03,s)[2]for s in (-1.,1.))
            x,y=(coefficients(second,h,'reference',rate,s)[2]for s in (-1.,1.))
            lo0=.85*(a*s1+x*s2)
            hi0=1.15*(b*s1+y*s2)
            loft=.85*(a*s1*dc1+x*s2*dc2)
            hift=1.15*(b*s1*dc1+y*s2*dc2)
            bottom=lo0-loft
            lower=lo0-loft*(TOP/EDGE)**2/3.
            upper=hi0-hift*(TOP/EDGE)**2/3.
            vpk=hi0-hift*(TOP/EDGE)**2
            # Slowest complete ramp. Retain typical TI delays times
            # 1.2 with the *largest* value, even when C declines at Vpk.
            ready=930.+1.2*(1.125+34.5*hi0)+1000.*TOP*upper/3.75
            port=247.5037*25.5*5.55/(1000.*bottom)+75.85
            life=(18.71*1.1*1.15*1.02+144.+100.)*25.5*5.55/(1000.*bottom)+75.85
            require(bottom<=lower+1.e-9<=lo0+2.e-9 and vpk<=upper+1.e-9<=hi0+2.e-9,
                    'charge integral')
            yield dict(first=MAIN,second=second,hours=h,second_rate=rate,scenario=name,
               first_ratio=s1,second_ratio=s2,first_loss_at_220mV=dc1,second_loss_at_220mV=dc2,
               low_zero_uF=lo0,low_220mV_uF=bottom,high_zero_uF=hi0,high_full_uF=vpk,
               minimum_Q_uC=TOP*lower,maximum_Q_uC=TOP*upper,upper_Q_uF=upper,
               fresh_margin_uF=bottom-11.2,life_margin_uF=bottom-9.4,
               upper_margin_uF=18.4-hi0,guard_79_mA=79.-port,guard_80_life_mA=80.-life,
               guard_2757_ms=2757.082-ready,guard_3s_ms=3000.-180.-max(2000.,ready),
               fresh=bottom>=11.2 and hi0<=18.4,life=bottom>=9.4 and hi0<=18.4)


def phase():
    # Stagger thermal exposures to check partial as well as joint
    # de-ageing. Model the result by convex interpolation in C rather
    # than a fictitious reset clock. Exposure time is since mounting.
    for second,elapsed,first,other in product((SAM,KEM),(8766.,87660.),
                                (0.,.5,1.),(0.,.5,1.)):
        for recent in (1.,24.,48.,168.):
            def bank(part,weight,s):
                args=('reference',.03,s)
                return ((1.-weight)*coefficients(part,elapsed,*args)[2]+
                        weight*coefficients(part,recent,*args)[2])
            lo,hi=coefficient_band(tuple(bank(MAIN,first,s)for s in (-1,1)),
                    tuple(bank(second,other,s)for s in (-1,1)))
            yield dict(second=second,mounted_h=elapsed,post_hot_h=recent,
                       first_renewal=first,second_renewal=other,
                       low_uF=lo,high_uF=hi,life_factor=9.40/lo,upper_factor=18.40/hi,
                       valid_reference=lo>=9.40 and hi<=18.4)


def metrology():
    # Differential charge at the fastest and slowest installed current.
    # A finite voltage interval is a necessary test, but one cannot
    # recover a pointwise bound from its mean without a shape bound.
    for m,frac,dv,dt,pin in product((.01,.025,.05,EDGE),(.005,.01,.02),
                                   (.0001,.0005),(.000010,.000100),(.005,.05)):
        for label,c,rate in (('fresh',11.20,5.55),('life',9.40,5.55),('high',18.40,3.75)):
            t=c*m/rate
            span=min(t-dt,t)
            lower=(rate*(1.-frac)-pin)*span/(m+dv)
            upper=(rate*(1.+frac)+pin)*(t+dt)/(m-dv)
            yield dict(bound=label,limit_uF=c,test_dV=m,current_uA=rate,delta_s=t,
                scale=frac,edge_V=dv,time_s=dt,pin_uncert_uA=pin,
                low_uF=lower,high_uF=upper,
                fraction_low=(c-lower)/c,fraction_high=(upper-c)/c,
                required_indication_uF=(rate/m)*(
                    c*(m-dv)/(rate*(1.+frac)+pin)-dt if label=='high'
                    else c*(m+dv)/(rate*(1.-frac)-pin)+dt))


def options():
    # Preserve same-bias and same-time service limits for any alternative.
    # A capacitor qualified only as a fraction of its marked capacitance
    # cannot cover both this earliest window and the inherited sweep.
    for lo,hi in ((.35,1.47),(.20,1.56),(.90*.85,1.10*1.15),
                  (.95*.85,1.05*1.15),(.95*.85*.80,1.05*1.15),
                  (.95*.85*.8,1.05*1.15*.8),(.95*.98,1.05*1.02)):
        first,last=11.2/lo,18.4/hi
        yield dict(assumed_lower=lo,assumed_upper=hi,
                   minimum_nominal_uF=first,maximum_nominal_uF=last,
                   viable=first<=last,increments_220nF=ceil(first/.220))


def evaluate(update=False):
    bands=list(envelope())
    slopes=list(profiles())
    hot=list(phase())
    probes=list(metrology())
    variants=list(options())
    require(tuple(map(len,(bands,slopes,hot,probes,variants)))==(216,288,144,288,7),
            'charge window coverage')
    check=[r for r in bands if r['hours']==48 and r['second_loss']==.03 and
           r['second']==SAM and r['scheme']=='reference']
    require(len(check)==1 and 11.6<check[0]['low_85pct_uF']<11.7 and
            17.9<check[0]['high_115pct_uF']<18.1,'fitted component limits')
    for rows in (bands,hot):
        for name in (SAM,KEM):
            group=[q for q in rows if q['second']==name]
            key='DC_only_life' if rows is bands else 'valid_reference'
            require(any(q[key]for q in group) and any(not q[key]for q in group),
                    'thermal and age pressure')
    for name in (SAM,KEM):
        for key in ('fresh','life'):
            t=[q for q in slopes if q['second']==name]
            require(any(q[key]for q in t) and any(not q[key]for q in t),
                    'amplitude pressure')
    require(variants[0]['viable']is False and variants[-1]['increments_220nF']>=55,
            'replacement calculation')
    for key,rows in zip(('window','profile','deage','resolution','ratio'),
                  (bands,slopes,hot,probes,variants),strict=True):
        consume('oil-'+key,rows,update)
    print('Timing bank. Charge, order, temperature, metrology and adverse ramps retained.')


if __name__=='__main__':
    import sys
    require(sys.argv[1:]in ([],['--write']),'command')
    evaluate(bool(sys.argv[1:]))
