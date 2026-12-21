"""Installed storage assumptions and time-dependent stress cases."""
from itertools import product
from math import log10
from report import require

def inventory(emit):
    records=[]
    # The 10 uF KEMET sheet states 3% per decade-hour. Treat 1 hour
    # as a sensitivity origin, never as a production measurement time.
    # The 22 uF, small ceramics and potential C409 duplicate are independent.
    for years,reference,age22,k22,k801,small in product(
            (.5,1.,5.,10.),(1.,100.),(.70,.85,.90,1.),(.75,.90,.95,1.),
            (.4,.8,1.),(.60,.95)):
        age801=1.-.03*log10(years*365.25*24/reference)
        one=22.*.90*.85*age22*k22
        bypass=.8*.85*age22*small
        local=4*one+.1*bypass
        remote=2*one+6.4*bypass
        at801=10.*.95*.85*age801*k801
        records.append(dict(years=years,reference_h=reference,age_factor_C801=age801,
                age_factor_others=age22,bias22=k22,bias801=k801,bias_small=small,
                local_uF=local,C801_uF=at801,remote_uF=remote+at801,
                substituted_1p5u_uF=remote+1.5,SD_board_uF=one+.1*bypass,
                local_margin_uF=local-53.,remote_margin_uF=remote+at801-38.,
                SD_board_margin_uF=one+.1*bypass-12.,
                min_bias22_local=(53.-.1*bypass)/(88.*.90*.85*age22),
                min_bias22_remote=(38.-6.4*bypass-at801)/(44.*.90*.85*age22)))
    emit("bank-life",records)
    require(any(d["local_margin_uF"]<0 and d["remote_margin_uF"]<0 for d in records) and
            any(d["local_margin_uF"]>0 and d["remote_margin_uF"]>0 and
                d["years"]==10 for d in records),"bias/aging controls")
