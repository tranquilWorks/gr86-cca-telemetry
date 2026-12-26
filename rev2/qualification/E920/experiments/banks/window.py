"""Conditional electrical windows. No inference of an unmeasured replacement characteristic."""
from itertools import product
import model as m
from profiles import TEMPS
from ramp import F1_BASE
from burden import rise

LOW_TIMES=(.9,.85,.70)
SAMPLES=((.90,.80),(.85,.40),(.70,.40))


def fractions():
    for t,f,v in product(TEMPS,m.FREQUENCIES[:6],(3.,3.46)):
        yield t,f,v


def signs(age,k,small=.6):
    small*=.8*.85*age
    return (.1*small,6.4*small+m.C801_BASE*k,.1*small)


def demand(data):
    # Known 22 µF legs keep their own initial tolerance. Solve the
    # remaining linear inequality for a new part's required TV point.
    for (age,k),tol in product(SAMPLES,(.90,.95)):
        lo,far,card=signs(age,k)
        for temp,f,v in fractions():
            q=data[m.M22,temp,v,f][1]
            old=q*.90*age
            per_new=age*tol
            L=lambda n:(53.-lo-(4-n)*old)/(n*per_new)
            R=lambda n:(38.-far-(2-n)*old)/(n*per_new)
            yield dict(temp_C=temp,Hz=f,rail_V=v,aging=age,new_initial=tol,
                       C801_factor=k,small_factor=.60,old_nominal_uF=q,old_low_uF=old,
                       local1_uF=L(1),local2_uF=L(2),local3_uF=L(3),local4_uF=L(4),
                       remote1_uF=R(1),remote2_uF=R(2),card1_uF=(12.-card)/per_new,
                       one33_L_fraction=L(1)/33.,one33_R_fraction=R(1)/33.,
                       four22_L_fraction=L(4)/22.,two22_R_fraction=R(2)/22.,
                       one22_card_fraction=(12.-card)/(22.*per_new))


def ceiling():
    # The 1.50ms fast ramp is kept even when the new population meets
    # a longer, independently qualified rise. Capacitor scaling only
    # asks how far a measured ramp MIGHT move if SS controls its slope.
    overhead=14.78-10.6*1.11622
    for local,far,card,key in ((88.,44.,22.,'same'),(99.,44.,22.,'one33L'),
            (88.,55.,22.,'one33R'),(99.,55.,22.,'two33'),(110.,55.,22.,'three33'),
            (113.,44.,22.,'one47L'),(88.,69.,22.,'one47R'),(113.,69.,22.,'two47'),
            (90.,50.,20.,'nine-five-two'),(90.,60.,20.,'nine-six-two'),(92.,60.,20.,'mixed'),(99.,55.,33.,'33-card')):
        change=local+far-132.
        socket=card*1.56+.468
        for added,current in product((0.,1.608),(.253,.2543)):
            cap=233.392+1.56*change+added
            max_cap=(.8295*.8*4.55/3.46-current)*1.50/.00346
            t_min=1.50*cap/max_cap
            min_ss=9.4*t_min/1.50
            max_ss=(930.-F1_BASE-overhead)/1.11622
            for low,high in ((9.4,10.6),(9.5,10.5),(9.8,10.2),(11.28,12.72),(14.1,15.9)):
                scaled=1.50*low/9.40
                yield dict(layout=key,logic_marked_uF=local+far,card_marked_uF=card,
                           C153_low_nF=low,C153_high_nF=high,installed_band=low>=9.4 and high<=10.6,
                           load_A=current,extra_uF=added,logic_uF=cap,card_uF=socket,
                           card_spare_uF=round(34.788-socket,9),ceiling_uF=max_cap,
                           admissible_marked_increase_uF=(max_cap-added-233.392)/1.56,
                           fixed_1p5_spare_mA=1000*(.930-rise(current,cap,1.5)),
                           physical_rise_min_ms=t_min,hypothetical_scaled_rise_ms=scaled,
                           scaled_spare_mA=1000*(.930-rise(current,cap,scaled)),
                           scaled_C153_min_nF=min_ss,time_only_C153_max_nF=max_ss,
                           allowed_low_nF=max(9.4,min_ss),allowed_high_nF=min(10.6,max_ss),
                           F1_keep_overhead_spare_ms=930.-F1_BASE-overhead-1.11622*high,
                           logic_no_overhead_spare_ms=14.78-1.11622*high)


def k10_floor():
    z=10.*.85*.95*.90215*.98*.92*.95
    for a,k,b,n,r,q in product(LOW_TIMES,(.4,.8,1.),(.6,.95),(8,9),(5,6),(6.2,z,6.,5.5)):
        lo,far,sd=signs(a,k,b)
        y=.8*.85*a*b
        yield dict(age_others=a,C801_factor=k,small_bias=b,nlocal=n,nremote=r,ncard=2,
                  unit_uF=q,local_uF=q*n+lo,remote_uF=q*r+far,switched_uF=q*2+sd,
                  local_spare_uF=q*n+lo-53.,remote_spare_uF=q*r+far-38.,socket_spare_uF=q*2+sd-12.,
                  need_each_uF=max((53-lo)/n,(38-far)/r,(12-sd)/2),
                  need_C801_uF=max(0.,38.-r*q-6.4*y),need_C801_factor=max(0.,38.-r*q-6.4*y)/m.C801_BASE)

