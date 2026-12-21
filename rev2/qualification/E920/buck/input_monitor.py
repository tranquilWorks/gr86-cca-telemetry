"""Separate pickup and bandwidth effects from static divider tolerance."""
import sys
from itertools import product
from pathlib import Path
import input_watch as model
from inlet import require,write


def matrix():
    late=model.warning(model.LEGS)[1]
    early=model.warning(model.LEGS,3.46)[2]
    for mid,end in product((0.,.3,.7,1.,1.5,3.,5.), (2.,5.,10.,15.,15.5,16.,16.5,17.,18.,19.,20.,21.,22.,24.,25.,26.,27.,30.)):
        q=list(model.ripple(dense=False,mid=mid,end=end))
        require(len(q)==432,'monitor coverage')
        load=sorted({r['profile']for r in q})
        for tag in load:
            a=[r for r in q if r['profile']==tag]
            x=max((r for r in a if r['VIN']<7.),key=lambda r:r['lag_mV'])
            y=max((r for r in a if r['VIN']==8.),key=lambda r:r['lead_mV'])
            lead,lag=y['lead_mV'],x['lag_mV']
            yield dict(profile=tag,mid_pF=mid,sense_pF=end,
                lag_mV=lag,lead_mV=lead,lag_kHz=x['kHz'],lead_kHz=y['kHz'],
                lag_edge_ns=x['edge_ns'],lead_edge_ns=y['edge_ns'],low_bank=x['bank'],high_bank=y['bank'],
                OD_min_V=late,pickup_V=early,tap_mV=8.,
                spare_8V_mV=(8.-early)*1000.-8.-lead,late_after_V=late-(8.+lag)*.001,
                delay_3_to6_ns=((late-6.)*1000.-8.-lag)*4.-3000.)


if __name__=='__main__':
    model.artwork.toolcheck()
    q=list(matrix())
    write(Path(sys.argv[1])/'watch-monitor-HOLD.csv',q)
    for r in q:
        if r['profile']=='resonant'and r['mid_pF']in(0.,1.):print(r['mid_pF'],r['sense_pF'],r['spare_8V_mV'],r['delay_3_to6_ns'])
