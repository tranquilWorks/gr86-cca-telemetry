"""Independent early- and late-warning comparison, without firmware timing credit."""
from contextlib import contextmanager
from itertools import product
from math import sqrt
from pathlib import Path
import sys
import numpy as np
from inlet import HERE,require,write
import input_edges as edge
from input_board import artwork
from input_pair import KOA,RNCF

# Each element contains the nominal value followed by the absolute
# fractional allowance before the separately swept ageing terms.
LEGACY=((182000.,.004125),(10000.,.00035),(36500.,.004125),(4700.,.00035))
LEGS=((110000.,RNCF),(10014.3,RNCF),(43200.,KOA),(10000.,RNCF))


def warning(legs,v=3.11605,age=.002,offset=.005,overdrive=.010):
    def limits(pair):
        u,r=pair
        error=u*(r+(.006 if r==.004125 else age))+.05
        if legs==LEGS and u in (110000.,43200.):
            residual=.05 if not age else .10 if age<=.001 else .15 if age<=.002 else .25 if age<=.0035 else .30
            error=(u-10000.)*(r+age)+residual+10000.*(RNCF+min(age,.002))+.05
        elif legs==LEGS and u==10014.3:
            error=10000.*(r+min(age,.002))+.05+14.3*.0125+.05
        elif legs==LEGS and age>.002:
            error=u*(r+.002)+.05
        return u-error,u+error
    def ratio(p,q):
        lo,hi=limits(p)
        x,y=limits(q)
        return 1.+lo/y,1.+hi/x
    a,b,c,d=legs
    x,y=ratio(a,b)
    lo,hi=ratio(c,d)
    return (v/hi-offset)*x,(v/hi-offset-overdrive)*x,(v/lo+offset)*y


def levels():
    for name,legs in [('prior',LEGACY),('candidate',LEGS)]:
        for age,offset,v in product((0.,.001,.0015,.002,.003,.0035,.0045,.005),
                     (.002,.005,.010),(3.,3.07,3.11605,3.16,3.28,3.46)):
            raw,late,early=warning(legs,v,age,offset)
            a,b,c,d=(f[0]for f in legs)
            yield dict(network=name,R812=a,R813=b,R814=c,R815=d,
                age_ppm=age*1.e6,offset_mV=offset*1000.,logic_V=v,raw_low_V=raw,
                OD_low_V=late,high_V=early,early_room_mV=(8.-early)*1000.,
                actual_16V_uA=16.e6/(a+b),delta_16V_uA=16.e6*(1/(a+b)-1/192000.),
                net_reference_change_uA=v*1.e6*(1/(c+d)-1/41200.))


@contextmanager
def alarm(legs,mid=1.,end=None,return_pF=1.5,resistors=None):
    # Change only the two terminal elements. Preserve every historic
    # hypothesis, including transfer impedance and the harness.
    original=edge.network
    def study(profile,bank,sections=8):
        links,shunts=original(profile,bank,sections)
        require(('tap','sense',182.e3,0.)in links and ('sense',1.e4,0.,0.)in shunts,
                'installed terminal anchors')
        links[links.index(('tap','sense',182.e3,0.))]=('tap','sense',legs[0][0],0.)
        shunts[shunts.index(('sense',1.e4,0.,0.))]=('sense',legs[1][0],0.,0.)
        if legs==LEGS:
            a,b,c,d=resistors or (100000.,10000.,10000.,14.3)
            links[links.index(('tap','sense',110000.,0.))]=('tap','im_mid',a,0.)
            links.append(('im_mid','sense',b,0.))
            shunts.remove(('sense',10014.3,0.,0.))
            links.append(('sense','mon_return',c,0.))
            shunts.append(('mon_return',d,0.,0.))
            if return_pF:shunts.append(('mon_return',0.,0.,return_pF*1.e-12))
            if mid:
                shunts.append(('im_mid',0.,0.,mid*1.e-12))
            if end is not None:
                index=shunts.index(('sense',0.,0.,edge.PATHS[profile].monitor_pF*1.e-12))
                shunts[index]=('sense',0.,0.,end*1.e-12)
            shunts[shunts.index(('uvdiv',180e3,0.,1e-9))]=('uvdiv',43200.,0.,5.1e-9)
        return links,shunts
    edge.responses.cache_clear()
    try:
        edge.network=study
        yield
    finally:
        edge.network=original
        edge.responses.cache_clear()


def ripple(legs=LEGS,dense=True,mid=1.,end=None):
    ratio=1+legs[0][0]/legs[1][0]
    with alarm(legs,mid,end):
        for profile,bank,k in product(edge.SWEEPS,(.35,1.,1.56),edge.FREQ):
            n=16384
            s,h=edge.responses(profile,bank,k,n,8)
            for vin,current,rise in product((6.,6.55,6.69,6.77575,6.81,7.,7.5,8.)if dense else
                    (6.69,6.81,8.),(.38,.869025775,.870695775,.93)if dense else(.93,),edge.EDGE):
                duty,ramp=edge.points(vin,current,k,True)
                hs=edge.coefficients(duty,ramp,current,s.imag/(2*np.pi),rise)
                u=edge.time_domain(-hs*h['sense']*ratio,n)
                p=edge.time_domain(-hs*h['pvin'],n)
                yield dict(profile=profile,bank=bank,kHz=k,VIN=vin,load_A=current,edge_ns=rise,
                     R812=legs[0][0],R813=legs[1][0],sense_pF=edge.PATHS[profile].monitor_pF if end is None else end,
                     mid_pF=mid,
                     sense_ratio=ratio,lag_mV=np.max(u)*1000.,lead_mV=-np.min(u)*1000.,
                     local_dip_mV=-1000.*np.min(p),local_peak_mV=1000.*np.max(p),
                     raw_6V_mV=1000.*(vin+np.min(p)-6.))


if __name__=='__main__':
    artwork.toolcheck()
    dest=Path(sys.argv[1])
    write(dest/'watch-levels-HOLD.csv',list(levels()))
    write(dest/'watch-ripple-HOLD.csv',list(ripple()))
