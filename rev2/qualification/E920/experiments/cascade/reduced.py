"""Lower current first stage, with low storage behind a separately metered regulator."""
from itertools import product
import switch as sw
import channels as c
from energy import STEADY

RT=78.7
R=22.
A=4.70
CSS=33.
L0=220.
LF=L0*.8*.70
DCR=.864
DROP=.230
RHI=DCR*(1+.00393*105)+DROP
IQUIET=.00088
TIMING=.175


def size():
    peak=next(c.depower())['source_peak_mA']
    # Switching off backup never relies on this DC calculation.
    # Allow the tighter 9.27 mA if the loaded REF supply is verified.
    assert 9.26<peak<9.27
    for anchor,tol,pc,misc in product((1130,1150,1160,1180),(.006,.0125),(.1,.15,.175,.20),(9.27,10.00)):
        i0=125000*(1-pc)/(anchor*(1+tol))
        i1=125000*(1+pc)/(anchor*(1-tol))
        im=i1+13+.102+i1/400+misc+.40
        before=3.9/(i0-c.EARLY)
        t=before+(c.HI-3.90)/(i0-c.RUN) if i0>c.RUN else None
        for num,mn,mx in (('1x10',6.,15.6+.47*1.56),('2x10',12.,31.2+.47*1.56),
                          ('+47',12+47*.512,31.2+.47*1.56+47*1.716),
                          ('issued',49.508,172.802)):
            ready=t*mx+1 if t is not None else None
            yield dict(R_ISET=anchor,part_pct=100*tol,transfer_pct=100*pc,
                regulator_mA=misc,option=num,min_uF=mn,max_uF=mx,
                lo_mA=i0,hi_mA=i1,Istage_mA=im,spare_mA=150-im,
                port_spare_mA=i0-c.RUN,possible_max_C_uF=9/t if t is not None else '',
                required_min_C_uF=.400*(i1+misc)/c.LO,
                fastest_ms=mn*c.LO/(i1+misc),
                fastest_from_prewarm_ms=mn*(c.LO-.35)/(i1+misc),
                latest_ms=ready if ready else '',
                spare_10_ms=10.-ready if ready else '',
                spare_entry_ms=930.-919.646141-ready if ready else '',
                deadline_oil_spare_ms=3000.-2927.08193-ready if ready else '',
                charged_max_uC=mx*c.HI,
                cold_85_always_ms=1+mx*c.HI/(i0-c.RUN) if i0>c.RUN else '',
                ideal90mA_start_ms=1+mx*(3.9/(90.-c.EARLY)+1.195/5.))


def ramp():
    for css,qlo,qhi in ((CSS,8.,12.),(39,8.,12.),(CSS,7.,13.),(CSS,6.,14.)):
        for cap,st in product((20.,46.8,62.4),(5.,8.)):
            mn=css*.94*1.205/qhi
            mx=css*1.06*1.241/qlo
            I=7.65*cap/mn+10.4
            yield dict(Css_nF=css,low_uA=qlo,high_uA=qhi,Cmid_uF=cap,
              ref_ms=st,early_ms=mn,late_ms=mx,reserve_ms=12.-1.-st-mx,
              I_mA=I,spare_mA=150.-I,t_hvline_1ms_trigger_ms=12.-mx-st)


def scan(v,i,name='base',full=False,ra=R,aid=A):
    rt=RT if name!='slow' else 115.
    dt,err=(.0125,.10) if name=='wide' else (.01,.05)
    for L,pm,sign,k,s,b in product((LF,1.2*L0),(-err,err),(-1,1),(1,2),(-1,1),(-1,1)):
        top=40.0*(1+sign*dt)
        bot=10.*(1-sign*dt)
        fb=1.205 if sign==-1 else 1.241
        d=sw.closed(v,i,L,k,DCR if k==1 else RHI,rt,pm,top,bot,fb,sign*.1,
             ra*(1+s*c.D),aid*(1+s*.05),1+b*.05,full,(2.,1.),TIMING)
        yield d


def primary():
    a=next(d for d in size() if d['R_ISET']==1150 and d['part_pct']==1.25 and d['transfer_pct']==15
           and d['regulator_mA']==9.27 and d['option']=='2x10')
    ss=next(r for r in ramp() if r['Css_nF']==33 and r['low_uA']==8 and r['Cmid_uF']==46.8 and r['ref_ms']==5)
    assert 149.66<a['Istage_mA']<149.68 and 8.50<a['latest_ms']<8.51
    return [('precharge low',.00040),('service low',.003),('service max',STEADY),
            ('LT start',a['Istage_mA']*.001),('Cmid fast SS',ss['I_mA']*.001)]


def demand(full):
    # FB ripple is AC-coupled, not the TI resistive example. As above,
    # require positive and negative slopes and independent physical stability.
    for vi in (6.73210998,8.,8.8,10.,12.,16.,24.,45.2317718,65.):
        for label,load in primary():
            for name in ('base','wide','slow'):
                raw=list(scan(vi,load,name,full=full))
                qq=[d for d in raw if d]
                def lo(k):return min((d[k] for d in qq),default='')
                def hi(k):return max((d[k] for d in qq),default='')
                yield dict(VIN=vi,load=label,mid_mA=load*1000,circuit='primary' if name=='base' else name,
                    tests=len(raw),unregulated=len(raw)-len(qq),DEM=sum(d['mode']=='DEM' for d in qq),
                    Vmid_low=lo('Vmid'),Vmid_high=hi('Vmid'),
                    minMHz=lo('MHz'),maxMHz=hi('MHz'),on180_spare_ns=lo('on_ns')-180 if qq else '',
                    Toff_min_ns=lo('off_ns'),minpp_mV=lo('fb_pp_mV'),maxpp_mV=hi('fb_pp_mV'),
                    slope_down=hi('fb_fall'),slope_up=lo('fb_rise'),
                    peak_A=hi('high_A'),p220_spare_mA=220-1000*hi('high_A') if qq else '',
                    p470_spare_mA=470-1000*hi('high_A') if qq else '',
                    primary_cycle_max_mA=hi('cycle_mA'),primary_micro_max_mA=hi('micro_mA'),
                    cycle_spare_mA=lo('cycle_spare_mA'),micro_spare_mA=lo('micro_spare_mA'),
                    point_spare_mA=lo('peak_reserve_mA'))


def peak():
    # First-turn-on and comparator-delay hypotheses from the direct study.
    # The 180 ns control in a live packet adds post-blanking propagation.
    # It is not a maximum warranted blanking time.
    for v,delay,blind in product((8.8,10.,12.,16.,24.,45.2317718,65.),
                                  (.1,.2,.4),(.0,.18,.36)):
        peak=max(.180*v/LF,.264+v*(delay+blind)/LF)
        yield dict(VIN=v,delay_ns=delay*1e3,blank_ns=blind*1e3,
                   peak_A=peak,peak_input_mA=1.e3*(peak+IQUIET),
                   worst_480_mA=1000*(.480-IQUIET-peak),Isat_room_mA=1000*(.470-peak),
                   max_total_for_480_ns=1000*(.48-.264-IQUIET)*LF/v)


def charge():
    # Cmid worst dropout and LT reserve through a missed buck response.
    lt=dict(primary())['LT start']
    for cap,dt in product((7.,12.,15.,20.,46.8),(5.,15.,20.,25.,50.)):
        low=c.MID0-lt*(dt/cap+.03)
        reserve=cap*((c.MID0-5.60)/lt-.03)
        yield dict(Cmid_uF=cap,response_us=dt,minimum_V=low,
             spare_LT_mV=1e3*(low-(c.HI+.350)),
             spare_REF_mV=1e3*(low-5.60),max_interruption_us=reserve,
             spare_after_SD_us=reserve-2.2,
             reserve_after_100us=reserve-100)
    # This second rail has no guaranteed synchronous response through crank.
