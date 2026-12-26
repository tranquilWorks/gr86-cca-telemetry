"""Shunt discharge and Q152 drive, constrained by the paired Y floor."""
from math import sqrt
from itertools import product
from keeper import CHECK,h
import bleed
import hold
import catalog


def distributed(paths):
    bad=[x['via'] for x in paths if x['plus10_spare_mOhm']<0.]
    # Keep the bypass leg separate and debit the full 200 mΩ path on
    # C812. Keep the over-allocation witness in the route list as well.
    extracted=bleed.limits_from(paths)
    main=bleed.limits_from(x for x in paths if x['via']!='C812.1')
    CHECK(extracted[2]<200.,'socket spur pressure')
    CHECK(set(bad)<={'C812.1'},'additional copper limit')
    for overhead,card in product((0.,1.608),(31.668,34.788,54.632)):
        a,b=catalog.UPPER[:2]
        b=b-1.608+overhead
        prior=hold.shunt(a,b,card)
        bases=(('allocation',(122.,44.,20.),0.),('all extracted',extracted,0.),
               ('split extracted',main,.156),('split fixed',(122.,44.,20.),.156),
               ('all 200m',(122.,44.,200.),0.))
        for group,limits,spur in bases:
            for socket,scale in (('connected',1.),('opens',sqrt(2.))):
                def test(resistance):
                    return bleed.envelope(a,b,card,limits,extra=resistance,scale=scale,spur=spur)
                lo,hi=-1000.,2000.
                CHECK(test(lo)['spare_at100_mV']>0. and test(hi)['spare_at100_mV']<0.,'shunt bracket')
                for _ in range(48):
                    mid=(lo+hi)*.5
                    if test(mid)['spare_at100_mV']>0.:
                        lo=mid
                    else:
                        hi=mid
                for series in (0.,20.,50.,100.,200.):
                    yield dict(base=group,state=socket,local_uF=a,remote_uF=b,card_uF=card,
                               overhead_uF=overhead,additional_mOhm=series,limit_mOhm=lo,
                               prior_256_bound_mV=prior['at4200_mV'])|test(series)


def retention(rows):
    ma=sum(float(r['allowance_mA'])for r in hold.table('residual-demand')
           if r['component']not in ('R164_gate150us_mA','R164_MR600us_mA','C409_one_fill'))+1.5
    CHECK(35.<ma<36.,'released static demand')
    modes=hold.support()
    for case in rows:
        if case['state']!='opens' or case['additional_mOhm'] not in (0.,200.):
            continue
        extra=max(0.,case['by100_us']-4200.)
        for label,entries,gate,source in modes:
            peak=min(y-ma*1.e-3*extra/c for y,c in entries)
            old=min(y for y,c in entries)
            debit=1e3*(old-peak)+.003
            yield dict(base=case['base'],card_uF=case['card_uF'],overhead_uF=case['overhead_uF'],
                    additional_mOhm=case['additional_mOhm'],after80us=label,
                    histories=len(entries),by100_us=case['by100_us'],
                    overrun_us=extra,post_mA=ma,Y_min_V=peak,
                    Y_margin_mV=(peak-2.738)*1e3,gate_spare_mV=gate-debit,
                    source_spare_mV=source-debit)


def compare(write=False):
    raw=bleed.read('bleed-matrix')
    bleed.validate_original([x|dict(mOhm=float(x['mOhm']))for x in raw])
    paths=list(bleed.summarize(raw))
    h.emit('bleed-paths',paths,write)
    evaluation=list(distributed(paths))
    h.emit('bleed-logic',evaluation,write)
    h.emit('bleed-support',retention(evaluation),write)

