"""Unbuilt 256 branch. Units are V, ohms, mA, ms and uF unless named otherwise."""
from itertools import product
from math import exp, log

LO, HI = 4.905, 5.095
OLD, EARLY, RUN = 172.802, 2.07, 85.0
BANK=OLD+1.56*(10-6.90)
MID0, MID1 = 5.825, 6.60
PEAK_MID = 7.65
V3 = 3.11605
D = .0125
Z = (-1, 1)


def range_r(r, tol=D):
    return (r*(1-tol),r*(1+tol))


def charge(r):
    # Port current includes the remote 75 mA, 550+300 uA and charge.
    design=[d for d in r if d['design']=='True']
    worst={k:max(float(d['port_A'])*1000 for d in design if d['life']==k)
           for k in ('fresh','life')}
    assert abs(worst['fresh']-78.977497)<.00001 and abs(worst['life']-79.887099)<.00001
    reserve=.390+.280+.120+1.200+.00555
    assert abs(reserve-1.99555)<1e-9
    for tol in (500,2000,4500):
        # ADR5044 A-grade 100 ppm/K box, 3+8 mV current spread.
        dv=.008192+4.096*(100*165+tol)*1e-6+.003+.008
        floor,ceiling=4.096-dv,4.096+dv
        for rb in (0,619,130):
            if rb:
                # If at or above 60 uA the shunt would need >3.90 V, before
                # even counting I*R. Below 60 uA nothing is assumed at the knee.
                assert floor>3.90 and HI/range_r(rb)[0]*1e3<50
                before=.060
                lo=(LO-ceiling)/range_r(rb)[1]*1e3
                hi=(HI-floor)/range_r(rb)[0]*1e3
                assert .06<lo<hi<15
            else:
                # Passive 4.53k bleeder, cheapest apparent cure for the LT minimum.
                before=3.9/range_r(4530)[0]*1000
                lo=LO/range_r(4530)[1]*1000
                hi=HI/range_r(4530)[0]*1000
            need=5. if rb==130 else 1.
            yield dict(bleed='ADR5044+R' if rb else 'resistor',ohm=rb or 4530,
                drift_ppm=tol,min_shunt_V=floor if rb else '',min_regulated_mA=lo,
                required_mA=need,low_spare_mA=lo-need,max_regulated_mA=hi,
                early_standing_mA=reserve+before,early_spare_uA=(EARLY-reserve-before)*1000,
                fresh_total_mA=worst['fresh']+reserve+hi,life_total_mA=worst['life']+reserve+hi,
                life_spare_mA=RUN-worst['life']-reserve-hi,
                absolute80_spare_mA=RUN-80.-reserve-hi,
                simultaneous_minimum_mA=80+reserve+need)


def window(steps):
    sel=[r for r in steps if r['design']=='True']
    # Two nominal source corners are independent from the borrowed port costs.
    assert len(sel)==216
    lo=max(float(r['DC_V'])-float(r['low_V']) for r in sel)
    hi=max(float(r['high_V'])-float(r['DC_V']) for r in sel)
    assert abs(lo-.05317313)<1e-7 and abs(hi-.010479)<1e-7,(lo,hi)
    return lo,hi


def regulator(drift, ground, series=1100., bottom=68100., shunt=1210., err=D, ron_max=2.25, rated_load=4.75):
    # REF3450 worst-case initial, box-method TC, line at 7.65 V, bidirectional
    # load regulation at planned static load and an unguaranteed age allowance.
    ref_err=(500+6*165+15*(PEAK_MID-5)+140*rated_load+drift)*1e-6
    for s,ron,a,b,rp,ii,bias,os,plane in product(Z,(0,ron_max),range_r(series,err),
            range_r(bottom,err),range_r(shunt,err),(.098,.102),(-.0005,.0005),Z,Z):
        ref=5*(1+s*ref_err)
        top=a+ron*rp/(ron+rp)
        vth=ref*rp/(rp+ron)
        vset=(vth+top*(ii+bias)*.001)/(1+top/b)
        vd=vset+a*(vset/b-(ii+bias)*.001)
        iref=(vd/rp + vset/b)*1e3-ii-bias
        assert abs(ref-ron*iref*.001-vd)<1e-12
        assert abs(vd/rp + vset/b - (ii+bias+iref)*.001)<1e-12
        yield vset+.002*os+.001*plane*ground,ref,iref,vd


def voltage(steps):
    cost_lo,cost_hi=window(steps)
    def row(name,lo,hi,drift=0,gnd=0.,service='',imax='',ron=''):
        return dict(path=name,age_ppm=drift,plane_mV=gnd,cases=service,
            source_min_V=lo,source_max_V=hi,low_spare_mV=(lo-cost_lo-LO)*1000,
            high_spare_mV=(HI-cost_hi-hi)*1000,steady_ref_mA=imax,above_supply_uV=ron)
    for drift,ground in product((500,2000,4500,10000),(0,5,30)):
        for name,ron,rb in [('dual 1511',2.25,1210.),('single 1511',4.50,1210.),
                            ('open D pressure',2.25,1e12)]:
            data=list(regulator(drift,ground,shunt=rb,ron_max=ron))
            lo,hi=min(data)[0],max(data)[0]
            over=max(vd-ref for _,ref,_,vd in data)
            maxload=max(abs(i) for _,_,i,_ in data)+.30
            assert maxload<4.75 and ((over<=1e-12)==(rb<1e9))
            yield row(name,lo,hi,drift,ground,len(data),maxload,over*1e6)
        # Original cheaper SPDT extends beyond its own supply in partial power.
        old=list(regulator(drift,ground,619.,75000.,20000.,ron_max=6,rated_load=.35))
        yield row('1219 control',min(old)[0],max(old)[0],drift,ground,len(old),max(abs(x[2]) for x in old))
        e=(500+990+15*2.65+140*.35+drift)*1e-6
        for lead,extra in [('unity TPS7B4253',0),('unity + TPS2553 switch',.085*.135)]:
            yield row(lead,5*(1-e)-.004-.001*ground-extra,
                      5*(1+e)+.004+.001*ground,drift,ground)
    # Ideal ratios on purpose. Use independent errors, not a nominal-only trim.
    vopt=(LO+cost_lo+HI-cost_hi)/2
    for name,t in [('TPS7A52 industrial ideal divider',.0075),('TPS7A90 ideal divider',.01),
                   ('LT3042 SET resistor ±2% no reference',.02)]:
        yield row(name,vopt*(1-t),vopt*(1+t))
    yield row('TPS7A52-Q1 nominal 5 V ceiling',5*.99,5*1.01)


def launch(bank=BANK):
    # ILIM accuracy hypotheses are separately swept. TI figures do not
    # establish programmable-current transfer for an ADI LDO, or vice versa.
    for name,n,r,eps,iq,cap,screen in [
        ('LT3042',125,750,.15,13,200,'target'),
        ('LT3042',125,750,.10,13,200,'datasheet endpoints'),
        ('LT3042',125,750,.20,13,200,'beyond'),
        ('LT3042',125,787,.10,13,200,'extrapolated'),
        ('LT3042',125,787,.20,13,200,'wider transfer'),
        ('LT3042',125,715,.10,13,200,'faster'),
        ('LT3045',150,750,.10,25,500,'faster'),
        ('LT3045',150,953,.10,25,500,'cooler'),
        ('TPS7B4253',0,0,0,.4,300,'short limit only')]:
        lo=n*(1-eps)/range_r(r)[1]*1000 if r else 301
        hi=n*(1+eps)/range_r(r)[0]*1000 if r else 520
        # SET external reference and TMUX support on the same intermediate node.
        # For LT parts GND excludes the ILIM monitor and SET (ADI Note 6).
        allowance=10. if r==750 else 9.
        driver=(.102+hi/(400 if name=='LT3042' else 500)+allowance) if r else .5
        # REF3450 IQ, EN, LM FB, leakage and board allowances detailed in notes.
        top=hi+iq+driver+.40
        for start,early in ((0,EARLY),(.35,EARLY),(.35,RUN),(0,RUN)):
            # No credit for SET clamp charge or lower Vout maximum.
            before=bank*(3.90-start)/(lo-early)
            after=bank*(HI-3.90)/(lo-RUN)
            needed=before+after
            total=needed+1.
            yield dict(LDO=name,case=screen,bank_uF=bank,Rlim=r,span_percent=100*eps,
                start_V=start,ref_mA=allowance if r else .5,before_mA=early,lower_mA=lo,upper_mA=hi,
                nameplate_spare_mA=cap-hi,gnd_mA=iq,mid_peak_mA=top,
                buck300_spare_mA=300-top,buck150_spare_mA=150-top,
                pre3V9_ms=before,post3V9_ms=after,allowance_ms=1.,launch_ms=total,
                spare_10_ms=10.-total,entry_ms=919.646141+total,entry_spare_ms=930.-919.646141-total,
                FLT_spare_ms=2757.082-2747.08193-total,oil_spare_ms=3000.-2927.08193-total,
                upper_bank_fast_ms=bank*LO/(hi+allowance),
                lower_model_uF=94*.512+4.7,
                prewarm_fast_ms=(94*.512+4.7)*(LO-.35)/(hi+allowance),
                prewarm_time_spare_ms=(94*.512+4.7)*(LO-.35)/(hi+allowance)-.4,
                stage_hold_12ms_85mA_uC=RUN*12.)


def linear_start():
    for name,charge,cap in [('TPS7A52',4.,43.),('TPS7A90',4.,43.),('TPS7A52 larger',4.,47.)]:
        for spread in (.02,.1):
            tlo=cap*(1-spread)*.794/9.
            thi=cap*(1+spread)*.806/charge
            current=BANK*HI/tlo+RUN+5
            yield dict(part=name,nF=cap,installed_percent=spread*100,fast_ms=tlo,slow_ms=thi,
                input_mA=current,buck300_spare_mA=300-current,
                start_spare_after_1ms_allowance_ms=9.-thi,minimum_load_spare_mA=RUN-80.-1.99555-5)


def monitor():
    # Under a set-ground short the external reference must sit within ±10 mA.
    # Falling clamp current is reported separately from the off-state wait.
    for f in (619.,470.,249.):
        for c in (.5,1.,10.):
            high,low=5.1,0.
            source=(high/range_r(f)[0]+high/range_r(20000)[0])*1000
            r=range_r(f)[1]+6
            # C nF * ohm = ns. Do not extrapolate when OUTS tracks an
            # already charged output through the internal SET clamp.
            stop=r*c*.001*log(high/.67)
            sink=high/range_r(f)[0]*1000
            yield dict(series_ohm=f,CSET_nF=c,source_mA=source,ref_10mA_spare=10-source,
                grounded_clamp_mA=sink,SET_20mA_spare=20-sink,
                unclamped_decay_us=stop,return_limit_us=4.10-1.40-stop,
                off_dump_11ms_V=HI*exp(-11000/(22.5*(BANK+c*.001)))+
                    .0001*22.5*(1-exp(-11000/(22.5*(BANK+c*.001)))),
                pump_2mA_extra_V=2e-3/(1/f+1/75000.))



def depower():
    # Supplied SPST signal limit min(2 VDD,5.5V) drops to 3 V at VDD=1.5 V.
    # When supply<1.5 V, signal must stay <=3.6 V, not merely below abs max 6.
    # Bound a charged SET pin at up to 5.30 V plus 4 uA unpowered D leakage
    # while the switch has actually opened.
    for mode,series,rdown in [('1511',1100.,1210.),('1219',619.,20000.),
                             ('1511 lighter load',1100.,2200.)]:
        for high in (5.30,5.55):
            r=range_r(series)[0]
            g=range_r(rdown)[1]
            idle=high*g/(r+g)+r*g/(r+g)*4e-6
            tau_ns=25e-3*(r*g)/(r+g)
            end=3. if '1511' in mode else 0.
            lo=3.60 if '1511' in mode else 0.
            time=tau_ns*log((high-idle)/(end-idle)) if idle<end else ''
            # Parallel switch leak is included, plus the comparator,
            # control pull, logic and a reserve inside the 0.30mA line.
            ref=(5.1/r+5.1/range_r(rdown)[0])*1000+.30
            off=(.102+.0005)*(range_r(series)[1]+range_r(rdown)[1])*.001
            yield dict(version=mode,SET_V=high,series_ohm=series,R_D=rdown,
                source_peak_mA=ref,margin_to_10=10.-ref,
                margin_to_SET20_mA=20.-high/r*1e3,disabled_D_V=idle,
                off_signal_spare_mV=1000*(lo-idle),transition_spare_mV=1000*(end-idle),
                pole_ns=tau_ns,below_partial_after_ns=time,open_SET_still_ON_bound_V=off)

def output_bank():
    # Replace the 2.2 + 4.7 uF ceramic pair downstream of the buck-boost.
    # The old 172.802 uF also includes bulk, .47 uF and a rounding guard.
    # C1409 is NOT added again. Preserve old and even larger adverse controls.
    assert abs(BANK-177.638)<1e-9 and 94*1.20*1.10*1.30+7.37*1.56<OLD
    for form,nominal,raw in [
        ('original 2.2+4.7',6.90,2.20*.2+4.7*.2),
        ('replace pair by 10',10.,4.70),
        ('replace pair by 10, DC stress',10.,3.50),
        ('replace 4.7 only',12.20,4.70),
        ('retain and add 10',16.90,4.70),
        ('235 stress',None,4.70)]:
        cap=OLD+1.56*(nominal-6.90) if nominal else 235.
        d=list(launch(cap))
        for k,leak in product((0,1,2),(.10,1.00)):
            l=d[k]
            # 5.10 V, 22.50 ohm shunt; leakage in mA back into SENSOR_REG.
            assert l['case']=='target'
            tail=exp(-11000/(22.5*cap))
            end=5.10*tail+leak*.001*22.5*(1-tail)
            yield dict(form=form,ceramic_floor_uF=raw,LT4p7_spare_uF=raw-4.70,
               total_max_uF=cap,dump_mA=leak,residual_V=end,residual_spare_mV=(.35-end)*1000,
               extract_mJ=.5*cap*5.10**2*.001,charge_uC=(HI-l['start_V'])*cap,
               start_V=l['start_V'],early_mA=l['before_mA'],time_ms=l['launch_ms'],
               spare_to_10ms_us=l['spare_10_ms']*1000,
               max_C10_uF=cap*9./(l['launch_ms']-1.))


def release():
    # 470+100 nF nominal on SET. Include both low and high
    # mounted values, and the low-capacitance control.
    # No credit for recovery sink or internal output clamp.
    for n,extra,setting in product((5.,10.,20.,31.2,350.,425.,889.2,1466.4),(.0005,.004),(.0,.35)):
        r1=range_r(1100)[1]
        r2=range_r(1210)[1]
        rb=range_r(68100)[1]
        r=1./(1./(r1+r2)+1./rb)
        # LT3042 remains fully ON in this particular SET-clear stress.
        off=.001*(.102+extra)*r
        fall=r*n*.001*log((5.10-off)/(.35-off))
        # 1 mV relative to asymptote on rise, from the worst polarization.
        on=1./(1./(r1+2.25)+1./rb)
        rise=n*on*.001*log((5.10-setting)/.001)
        # D offset at SET=5.10V with opposing shunt/signal leakage.
        on_pk=5.1*1000/range_r(1100)[0]+5.1*1000/range_r(1210)[0]+.30
        drive=5.1*1000/range_r(1100)[0]+.102+extra
        yield dict(SET_nF=n,I_extra_uA=1000*extra,prebias_V=setting,
             against10_nF=n-10.,source_cap_uC=n*(5.10-setting)*.001,
             REF_spare_mA=10-on_pk,SET_pin_spare_mA=20.-drive,
             apparent_rise_1mV_us=rise,settle_serial_1ms_spare_us=1000.-rise,
             SET_off_V=off,SET_to_035_us=fall,off_in_11ms_margin_us=11000.-fall)


def aux():
    # All quiescent loads are separate from the charge/sink currents.
    command=5100./(.9875*33.2)+2*2+1.
    for n in (.300,.400,.500):
        for cmp_uA in (5.,25.,75.):
            at=70.+command+cmp_uA
            # Allow 95uA REF IQ and full Vmid through the FB pair. Use
            # 40k for the conservative of 40k and 40k7. Include 1 uA FB.
            idi=95.+(7650./(.9875*50.))+1.
            yield dict(allocation_mA=n,assumed_TLV_uA=cmp_uA,command_uA=command,REF_board_uA=at,
                 REF300_spare_uA=300.-at,direct_uA=idi,direct_spare_uA=n*1000-idi,
                 REF_duty_support_uA=70.+cmp_uA,
                 delta_if_hypotheses_exceeded_uA=max(0.,at-300.)+max(0.,idi-n*1000))


def command_ramp():
    """Scaled slew, overlap of charge limit and exponential SET tracking.

    This is an intentionally idealized command-following envelope. The charge
    and RC permissions must both hold. It assumes no clamp intervention or
    additional response time beyond the stated 1 ms external allowance.
    """
    voltages=[a for a,_,_,_ in regulator(4500.,5)]
    low,high=min(voltages),max(voltages)
    drive=(1./(1100*1.0125+2.25)+1./(68100*1.0125))**-1
    for form,lim,misc,lower,upper in [
         ('5168',750.,10.,94*.512+4.7,BANK),
         ('5168 less C1405',750.,10.,47*.512+4.7,BANK-47*1.716),
         ('5165',1150.,9.27,12.,31.9332),
         ('5165 1160',1160.,10.,12.,31.9332)]:
        minimum=125000*.85/(lim*1.0125)
        maximum=125000*1.15/(lim*.9875)
        for c,prev,settle in product((10.,31.2,350.,425.,889.2,1466.4),
                                      (-.35,0.,.35),(.001,.005)):
            # 5.1 bounds REF before the series switch loss. Include +0.50 uA
            # bias and the small extra current from a negative starting SET.
            peak=(5.10-prev)/(1100*.9875)*1.e3
            available=peak+5.10/(1210*.9875)*1.e3+.30
            slew=(peak+.1025-prev/(68.1*.9875))*1000/c
            # V/ms. Refer the 0.792 to 0.808 V full excursion to actual Vset.
            eqtime=low/slew
            eqslew=.808/eqtime
            cap_slew=(maximum+misc)/lower
            # The earliest command can lead the output if prev>0 and OUT=0.
            # A catch-up at the current limit must be checked independently.
            rc_ms=c*drive*1.e-6
            tn=rc_ms*log((low-prev)/(low-3.90))
            tc=rc_ms*log((high-prev)/settle)
            first=upper*3.90/(minimum-EARLY)
            last=upper*(HI-3.90)/(minimum-RUN)
            total=1.+max(tc,max(tn,first)+last)
            serial=1.+tc+first+last
            # Only 20 mA DC drive and 22 uF transient-fault guidance given.
            # Two internal 25 ohm resistors, zero knee, direct short pressure.
            yield dict(form=form,cset_nF=c,start_SET_V=prev,settle_mV=1000*settle,
                  series_peak_mA=peak,REF_peak_mA=available,
                  REF_spare_mA=misc-available,DC20_spare_mA=20.-peak,
                  short_50ohm_mA=5.1/.05,short_tau_us=c*.05,
                  slew_V_per_ms=slew,normalized_mV_us=eqslew,
                  slope_spare_mV_us=2.020-eqslew,full_spare_us=1000*(eqtime-.4),
                  output_equiv_mV_us=.808*cap_slew/low,
                  output_spare_mV_us=2.020-.808*cap_slew/low,
                  charge_to_3V9_ms=first,SET_to_3V9_ms=tn,charge_post_ms=last,
                  SET_settle_ms=tc,parallel_ms=total,parallel_spare_ms=10.-total,
                  serial_ms=serial,serial_spare_ms=10.-serial,
                  worst_3V9_overlap_ms=10.-1.-tc-last)
