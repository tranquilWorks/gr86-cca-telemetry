"""Necessary passive bounds for the inherited pointwise terminal-slew screen.

One isolated commutation moves by one whole finite edge. Difference histories
cancel the supply and all common prehistory. Test the mandatory literal terminal
limits in each member. This is a sensitivity, not a jitter specification.
"""
from math import cos,pi,sin
from pathlib import Path
import sys
from input_check import get
from inlet import write,require

# Kelvin terminal separation after the last possible added branch, using
# the same return hypotheses as the harmonic model. In mOhm and nH.
P={'short':(.5,.03),'middle':(1.,.15),'long':(3.,.60),'resonant':(.5,.60)}


def feasible(r):
    x=lambda k:float(r[k])
    z,L=P[r['profile']]
    peak=x('ILpk_A')
    slope=(x('ILpk_A')-x('ILfloor_A'))/(x('duty')*1000./x('kHz'))
    ns=2.*x('edge_ns')
    delta=slope*ns*.001
    # Delta-i after drifting the cut by ns, integrated against the
    # normalized raised cosine. IL keeps rising in the later history.
    # At u=t/ns from 0 to 1, i = peak f(u) + delta g(u), with
    # f=u-sin(2pi u)/(2pi), g=u²/2+(cos(2pi u)-1)/(4pi²).
    last=peak+.5*delta
    moment=peak*(1./3.+.25/pi**2)+delta*(.125-.125/pi**2)
    # Ignore the extra positive loss due to delta > 0.
    square=peak**2*(1./3.+.625/pi**2)
    require(peak>0 and slope>0 and x('hot')==1.,'turn-off current')
    # If both terminal signals obey -.250 to +.020 V/us at all times,
    # |delta-v| <= .270 V/us * t. Maximum input energy in pJ into a
    # linear, passive difference network. Resistive loss and stored
    # magnetic energy on the compulsory pin segment are lower bounds.
    available=.270*ns**2*moment
    loss=z*ns*square
    magnetic=.5*L*1000*last**2
    perfect=2.*available/last**2
    max_l=2.*(available-loss)/last**2
    required=(loss+magnetic)/(ns**2*moment)
    # The alternative history must have time for the entire extra pulse.
    valid=peak+delta<=1.25 and x('off_ns')-ns>=130. and x('pvin_min_V')>3.50
    return dict(profile=r['profile'],bank=x('bank'),VIN=x('VIN'),kHz=x('kHz'),
          load_A=x('load_A'),edge_ns=x('edge_ns'),delay_ns=ns,remaining_off_ns=x('off_ns')-ns,
          initial_A=peak,continued_peak_A=peak+delta,delta_i_A=last,moment=moment,
          square_floor=square,doubled_window_V_us=.270,shared_mOhm=z,shared_pH=1000*L,
          magnetic_pJ=magnetic,resistive_floor_pJ=loss,allowed_pJ=available,
          zero_R_ceiling_pH=perfect,with_R_ceiling_pH=max_l,required_delta_V_us=required,
          energy_spare_pJ=available-loss-magnetic,supported_timing=valid,
          conflict=valid and magnetic+loss>available)


def quadrature(q):
    # Independent midpoint integration checks the moment and the
    # omitted-positive-terms resistance bound without trigonometric sums.
    n=1024
    for r in q:
        p=r['initial_A']
        d=r['continued_peak_A']-p
        weight=squared=0.
        for i in range(n):
            u=(i+.5)/n
            v=p*(u-sin(2*pi*u)/(2*pi))+d*(u*u/2.+(cos(2*pi*u)-1.)/(4*pi*pi))
            weight+=v*u/n
            squared+=v*v/n
        require(abs(weight-r['moment'])<1.e-7 and squared+1.e-7>=r['square_floor'],'moment')


def run(folder):
    rows=[feasible(r)for r in get('inlet',folder,'watch-')]
    require(len(rows)==720,'terminal edge grid')
    quadrature(rows)
    write(folder/'watch-risefloor-HOLD.csv',rows)
    for width in (3.,10.,30.,80.):
        q=[r for r in rows if r['edge_ns']==width and r['supported_timing']]
        print(width,len(q),sum(r['conflict']for r in q),
              min(r['zero_R_ceiling_pH']for r in q),max(r['zero_R_ceiling_pH']for r in q))


if __name__=='__main__':run(Path(sys.argv[1]))
