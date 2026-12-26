"""Independent loss slopes and reference-times at the rated temperature floor."""
from itertools import product
from math import log10

from keeper import CHECK,h
import catalog as c

TEN_YEARS=87660.
RATES=(.025,.03,.032,.035,.040)


def decade(hours):
    return log10(TEN_YEARS/hours)


def independent(data):
    ten,face,trim,far=(c.prior.independent(data,p,1.,1.-c.band(p),True)for p in c.SITES)
    CHECK(face==trim,'C185 and C801 population')
    recipe=(1.,48.,100.,330.,331.,1000.)
    for h10,h47,h22 in product((1.,48.),recipe,recipe):
        for r10,other in product(RATES,RATES):
            p=ten*(1.-r10*decade(h10))
            q=face*(1.-other*decade(h47))
            z=far*(1.-other*decade(h22))
            loc,rem,sd=c.aggregate(p,q,q,z,.85)
            small=c.aggregate(0.,0.,0.,0.,.85)
            # Holding all other storage fixed, how much additional
            # degradation could be tolerated in this type of capacitor?
            margin=tuple(a-b for a,b in zip((loc,rem,sd),c.BAND))
            need_10=max(0.,p-min(margin[0]/8.,margin[1]/5.,margin[2]/2.))
            need_47=max(0.,q-min(margin[:2]))
            need_22=max(0.,z-margin[1])
            aged_min=max((53.-small[0]-8.*p)/face,(38.-small[1]-5.*p)/(face+far))
            ref_h=TEN_YEARS*10.**(-(1.-aged_min)/other)
            max_rate=min((8.*ten+face+small[0]-53.)/(8.*ten*decade(h10)+face*decade(h47)),
                (5.*ten+face+far+small[1]-38.)/(5.*ten*decade(h10)+face*decade(h47)+far*decade(h22)),
                (2.*ten+small[2]-12.)/(2.*ten*decade(h10)))
            if r10==other:
                CHECK((min(margin)>=0.)==(r10<=max_rate),'common rate')
            if h47==h22:
                CHECK((min(margin[:2])>=0.)==(h47>=ref_h),'common reference')
            yield dict(hours10=h10,hours47=h47,hours22=h22,
                loss10_percent=100.*r10,loss_trim_percent=100.*other,
                C10_uF=p,C47_uF=q,C22_uF=z,local_uF=loc,host_uF=rem,card_uF=sd,
                local_spare_uF=margin[0],host_spare_uF=margin[1],card_spare_uF=margin[2],
                common_slope_limit_percent=100.*max_rate,required10_uF=need_10,
                required47_uF=need_47,required22_uF=need_22,host_local_min_trim_ratio=aged_min,
                host_local_min_trim_hours=ref_h,all_minimum=min(margin)>=0.)


def replay(data,write=False):
    rows=list(independent(data))
    CHECK(len(rows)==1800,'age raster')
    h.emit('age',rows,write)
    baseline,=[x for x in rows if x['loss10_percent']==x['loss_trim_percent']==3.
               and x['hours10']==48. and x['hours47']==x['hours22']==1000.]
    CHECK(baseline['all_minimum'] and 330.<baseline['host_local_min_trim_hours']<331.,
          'reference threshold')
    print('Three percent control requires equal trim reference hours ≥',
          baseline['host_local_min_trim_hours'])

