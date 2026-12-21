"""Steady pass requirements at a hypothetical post-D103 integrated limiter."""
from math import sqrt
from itertools import product
from inlet import HERE,require
from input_check import read

# TPS2662x p7, TPS2663x pp6..8. 1 V IN-OUT bins. Unknown setting
# intervals use an explicitly declared sensitivity, with no vendor credit.
# Name, kohm, lo, hi, cold/hot path R, IQ, nominal fast trip.
STAGES={
 'A0':('TPS2662x',13.30,.470,.520,.25,.80,.000482,1.60),
 'A1':('TPS2662x',8.25,.757,.827,.25,.80,.000482,1.60),
 'A2':('TPS2662x',7.50,.830,.910,.25,.80,.000482,1.60),
 'B0':('TPS26630',30.00,.540,.660,.019,.053,.00170,1.08),
 'A3':('TPS2662x',10.00,.66*.94,.66*1.06,.25,.80,.000482,1.60),
 'B1':('TPS26630',27.40,18./27.4*.90,18./27.4*1.10,.019,.053,.00170,2*18./27.4*.90)
}
LEAD={0.:0.,22.:.08,100.:.16,470.:.30}


def limits(tag,r=.0052):
    model,k,lo,hi,cold,hot,iq,fast=STAGES[tag]
    return lo/(1+r),hi/(1-r),iq


def current():
    data=read(HERE.parent/'thermal/additional-HOLD.csv')
    base=[r for r in data if float(r['stress'])==1.65 and float(r['eta'])==.8 and
         float(r['drop_V'])==.72 and float(r['F1_V'])==12.]
    require(len(base)==36 and len(data)==1296,'inlet estimate')
    for tag,tolerance,lead,r in product(STAGES,(.0052,.0125),LEAD,base):
        model,k,_,_,cold,hot,iq,fast=STAGES[tag]
        x=lambda n:float(r[n])
        low,high,_=limits(tag,tolerance)
        path=hot+LEAD[lead]
        local=x('peak_loaded_VIN_V')-.8*path
        power=x('load_A')*5.10/x('eta')+x('extra_power_W')
        burden=x('total_aux_A')+power/local
        rms=sqrt(((burden+iq)**2+x('ripple_RMS_A')**2)*(1.-x('peak_duty'))+.8**2*x('peak_duty'))
        # Fixture counted once in burden. Give no display credit for
        # turn-off, or steady current credit for peak duty reduction.
        hi_margin=.79-.0004-iq-high
        lo_margin=low-burden
        yield dict(tag=tag,model=model,kohm=k,accuracy=tolerance,
            limit_curve='sensitivity'if tag in ('A3','B1')else '1V bin',
            setting_in_range=(k*(1.-tolerance)>=7.50 if model=='TPS2662x'else k*(1.+tolerance)<=30.),
            cold_R=cold,hot_R=hot,lead_uH=lead,total_R=path,IQ_A=iq,trip_reference_A=fast,
            threshold_low_A=low,threshold_high_A=high,method=r['method'],load_A=x('load_A'),
            ripple_A=x('ripple_RMS_A'),peak_duty=x('peak_duty'),local_V=local,
            before_rms_mA=x('reserve_on_floor_mA'),reserve_mA=1000.*(.60-rms),
            request_A=burden,DC_spare_mA=1.e3*lo_margin,peak_spare_mA=1.e3*hi_margin,
            display_steady_A=low-.75,display_upper_A=.89-.001084-iq-high,
            optimistic_pass=min(local-10.,.60-rms,lo_margin,hi_margin)>=0.,
            watts_800mA=.64*path+16.*iq,decision='HOLD')
