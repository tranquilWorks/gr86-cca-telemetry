"""Bound both recognized starts and the asynchronous SENSOR_GOOD interlock."""
from itertools import product
from math import log,sqrt,exp
from pathlib import Path
import sys
from inlet import write,require
import input_mr

WIDTH=.0125
# Use more than either EN or RESET's individual leakage specification.
I_EN=.5e-6
I_GOOD=1.35e-6
TOL=.030
UP=12000.
TOP=180000.
LOW=90900.
MIN2=2.4*.99


def point(supply,up,hi,lo,ig,ie):
    # SENSOR_GOOD has no assured pull-up at U202.MR.
    en=(supply-up*ig-(hi+up)*ie)*lo/(hi+lo+up)
    good=(supply-up*ig+up/hi*en)/(1+up/hi)
    e=abs((good-en)/hi-en/lo-ie)+abs((supply-good)/up-ig-(good-en)/hi)
    require(e<1e-15,'DC imbalance')
    return good,en


def launch(v,g,e,cg,ce,up,hi,lo):
    # Exact two-pole step from zero on both capacitors. Units pF, V,
    # seconds, ohms. Both signed external sinks remain enabled.
    a=(1./up+1./hi)/(cg*1e-12)
    b=(1./hi+1./lo)/(ce*1e-12)
    delta=sqrt((a-b)**2+4./(hi*hi*cg*ce*1.e-24))
    slow=.5*(a+b-delta)
    fast=slow+delta
    def cross(x,rate,limit):
        if x<=limit:return -1.
        r=(rate-fast*x)/delta
        def step(t):return x+r*exp(-slow*t)-(x+r)*exp(-fast*t)
        l=0.
        h=1.e-3
        require(slow>0 and step(h)>limit,'step did not settle')
        for _ in range(47):
            t=(l+h)*.5
            if step(t)>limit:h=t
            else:l=t
        return h*1e6
    return cross(g,((v-TOL)/up-I_GOOD)/(cg*1.e-12),.70*(v+TOL)+.080),\
           cross(e,-I_EN/(ce*1.e-12),.83+TOL)


def levels():
    # Include high power and active logic corners. During valid operation,
    # require two opposed 30 mV EN offsets and 80 mV differential
    # sensitivity at U202.MR. No credit from MR pullup for release.
    for v,w,cg,ce in product((3.,3.11605,3.25,3.46),(WIDTH,.035),
                              (5.,20.,50.,80.,150.),(5.,25.,47.,50.,100.)):
        up=UP*(1+WIDTH)
        hi=TOP*(1+w)
        lo=LOW*(1-WIDTH)
        g,e=point(v-TOL,up,hi,lo,I_GOOD,I_EN)
        riseG,riseE=launch(v,g,e,cg,ce,up,hi,lo)
        # With the full illustrated sink clamp, 30 mV supply offset,
        # 30 mV EN receiver offset, and positive reverse leakage.
        rt=TOP*(1-w)
        rb=LOW*(1+WIDTH)
        eLow=((.4+TOL)+I_EN*rt)*rb/(rt+rb)
        m=TOP*(1+w)
        decay=m*rb/(m+rb)*ce*1.e-6*log((3.46-eLow)/(.67-TOL-eLow))
        # The upper bound uses no parallel-divider relief.
        sink=(v+TOL)/(UP*(1-WIDTH))+I_GOOD+I_EN
        highLoad=(v+TOL)/(UP*(1-WIDTH)+rt+lo)+I_GOOD+I_EN
        mrLow=.25*MIN2-.4-.080
        mrHigh=g-.7*(v+TOL)-.080
        flags=(e-TOL-.83,mrLow,mrHigh,.67-eLow-TOL,.001-sink,9.-decay)
        yield dict(V=v,R1405_error=w,Cgood_pF=cg,Cen_pF=ce,
                good_V=g,EN_V=e-TOL,EN_low=eLow+TOL,
                en_high_mV=1e3*(e-TOL-.83),en_low_mV=1e3*(.67-eLow-TOL),
                mr_low_mV=1e3*mrLow,mr_high_mV=1e3*mrHigh,good_rise_us=riseG,
                sensor_rise_us=riseE,sensor_fall_us=decay,
                held_uA=sink*1e6,active_uA=highLoad*1e6,
                mr_pulldown_resist_limit_k=(v+TOL)/(.001-sink)*.001,
                design=(w==WIDTH and cg<=50. and ce<=50.),within=min(flags)>0. and
                riseG>0. and riseE>0.)


def partial():
    # v<1.70 V earns NO clamp credit regardless of VPOR. Retaining 1.70
    # on both sides tests the boundary. SENSOR_GOOD may sit up to 80mV
    # above U202 ground. EN is +30mV above its own computed potential.
    for v,w,d,inj,ig in product((0.,.30,.67,.85,.99,1.,1.20,1.49,1.5,1.69,1.70,2.,2.376,3.46),
                                (WIDTH,.035),(LOW,88700.,180000.),
                                (.2e-6,I_EN,1e-6,1.5e-6,5e-6),(I_GOOD,5.e-6)):
        top=TOP*(1-w)
        bottom=d*(1+WIDTH)
        up=UP*(1+WIDTH)
        # Upper bound without relief, including unpowered injection by U1401.
        high=v+TOL+up*(ig+inj)
        raw=(high+inj*top)*bottom/(top+bottom)+TOL
        # A short to local ground also bounds electrical undershoot.
        g,e=point(v-TOL,up,TOP*(1+w),bottom,ig,inj)
        gp,ep=point(v+TOL,up,top,bottom,-ig,-inj)
        use=(v>=1.7)
        held=(.4+TOL+inj*top)*bottom/(top+bottom)+TOL
        upper=held if use else raw
        yield dict(VDD=v,R1406_ohm=d,R1405_error=w,Ien_uA=inj*1e6,Igood_uA=ig*1e6,
                uncontrolled_good=gp,uncontrolled_en=ep+TOL,upper=upper,
                uncontrolled_bound=raw,clamp=use,off_room_mV=(.67-upper)*1e3,
                no_sink_mV=(.67-raw)*1e3,MR_negative_V=g-.080+.3,
                EN_negative_V=e-TOL+.3,MR_positive_V=7.-gp-.080,EN_positive_V=20.-ep-TOL,
                rail_return_uA=1.e6*max(0.,(gp-v-TOL)/up),
                design=d==LOW and w==WIDTH and inj<=I_EN and ig<=I_GOOD,
                safe=upper<.67 and g-.080>-.3 and e-TOL>-.3 and gp+.08<7 and ep+TOL<20.)


def charge():
    # TI TPS3890-Q1 SBVS303B pp5,11 CT comparator, current and transfer.
    # Three independent 82 nF elements. Out-of-window CT heads and
    # the earlier TPS3808E fixed-delay circuit remain visible.
    for n,span,i,v,leak,td,err in product((2,3,4),(.02,.06),(.90,1.35),(1.17,1.29),
                    (-.100,-.025,.025,.100),(12.,28.),(-1,1)):
        c=82.*n*(1+span*err)
        # Opposed signed leakage. A source raises charge rate.
        # Include an independent 1 mV VCT residue at full discharge.
        start=.001 if err<0 else 0.
        run=c*(v-start)/(i+leak)
        # Charge alone lower-bounds MR delay. Add the nominal 25 us
        # independently. A 1 ms closure budget includes both uncertainty
        # brackets, VDD startups, line crossing and control propagation.
        stamp=run+.025
        lo=run-1.
        end=stamp+td+1.
        active=n==3 and span==.02 and abs(leak)<=.025
        yield dict(count=n,tol=span,C_nF=c,drive_uA=i,leakage_uA=leak,
                   threshold_V=v,start_V=start,U1402_delay_ms=td,pin_nominal_ms=stamp,
                   sense_ms=td+stamp,MR_min_ms=lo,sense_max_ms=end,
                   fast_spare_ms=lo-180.,slow_spare_ms=420.-end,
                   design=active,within=lo>=180. and end<=420.)


def residual():
    # RCT=200 ohm typical only. Include a stable high-CT residue and
    # continuing signed leakage during a short, incomplete discharge.
    for c,r,off,leak in product((241.08,250.92),(100.,200.,800.,4000.,8000.,40000.),
                    (.05,1.,5.,20.,50.,100.,250.,500.,12000.,28000.),(0.,.025)):
        tau=c*r*.001
        floor=leak*1.e-6*r
        v=floor+(1.29-floor)*exp(-off/tau)
        td=c*max(0.,1.17-v)/(1.35+leak)
        req=1.17-181.*(1.35+leak)/c
        need=tau*log((1.29-floor)/(req-floor))
        yield dict(C_nF=c,RCT_ohm=r,MR_us=off,injection_uA=leak,tau_us=tau,
              residue_V=v,recharge_floor_ms=td,required_us=need,
              design=off>=12000. and r<=4000.,within=v<=.001 and td>=181.)


def command():
    # Historical direct-feed controls without U1404. The replacement
    # has its own separate input, output and actual handoff trials.
    # RUN high belongs to the Y source. Observe the raw U1402 line even
    # when U202 backup sense alone has authority below 2.376 V.
    for v,raw,imp,wire,gd,io,c,edge in product((0.,.1,.8,1.,1.69,1.7,2.376,3.,3.46),
            (.30,3.001,5.10),(30000.,45000.,90000.,180000.,1.e12),
            (975.,987.5,1012.5,1025.,3300.,4473.375,4586.625,4855.),(-.08,.08),(-.2e-6,.2e-6),
            (15.,30.,60.),(0,1)):
        r=imp*wire/(imp+wire)
        # A 90k internal MR pull is typical only. Include a halved
        # resistance and negligible pull. Challenge opposing offset.
        to=((raw+gd)/wire+v/imp+io)*r
        ih=(raw+gd-to)/wire
        floor=.30*v
        ceil=.70*v
        high=(raw>1.)
        spare=to-ceil if high else floor-to
        tau=c*r*1.e-6
        level=ceil if high else floor
        series=(((.3 if high else 5.10)+gd)/wire+v/imp+io)*r
        delay=-1.
        if spare>0:delay=tau*max(0.,log(abs((series-to)/(level-to))))
        # The edge=1 case steps across the full rail with a 1.7-V
        # powered decision and high line charge retained from the
        # opposite temperature endpoint.
        if edge and spare>0:
            series=0. if high else 5.18
            delay=tau*max(0.,log(abs((series-to)/(level-to))))
        required=(v>=1.70 and imp>=45000. and 987.4<=wire<=1012.6 and c<=30.)
        yield dict(VDD=v,source=raw,up_ohm=imp,line_ohm=wire,offset=gd,iq_uA=io*1.e6,
                input_pF=c,strong=edge,high=high,target_V=to,margin_mV=spare*1000,
                slew_us=delay,source_uA=ih*1.e6,off_injection_uA=1.e6*(to-v)/imp,
                design=required,within=spare>0. and -.30<to<6.50 and 0<=delay<1.2)


def response(e0,m0,v,rp,rs,ce,cm,ie,im):
    # E = ESP_EN; M = SUP_RESET_RAW. Units kOhm, mA, nF, us.
    a=(1/rp+1/rs)/ce
    b=1/(rs*cm)
    delta=sqrt((a-b)**2+4*b/(rs*ce))
    l=2*b/(rp*ce)/(a+b+delta)
    h=l+delta
    ef=v+(ie+im)*rp
    mf=ef+im*rs
    def mode(value,final,slope):
        slow=(slope+h*(value-final))/delta
        fast=value-final-slow
        return lambda t:final+slow*exp(-l*t)+fast*exp(-h*t)
    e=mode(e0,ef,((v-e0)/rp+(m0-e0)/rs+ie)/ce)
    m=mode(m0,mf,((e0-m0)/rs+im)/cm)
    return e,m,ef,mf


def cross(fn,level,high):
    a=0.
    b=100.
    if (fn(0.)>=level)==high:return 0.
    if (fn(b)>=level)!=high:return -1.
    for _ in range(44):
        t=(a+b)/2.
        if (fn(t)>=level)==high:b=t
        else:a=t
    return b


def reset():
    for v,opp,group,bias,cap,drop in product((1.50,1.70,1.8,2.376,2.699,2.7,3.,3.11605,3.46),
            (-1.,1.),((10.,.005,.005),(10.,.0125,.0125),(10.,.033,.033),
                       (12.,.0125,.005),(12.,.025,.0125),(12.,.033,.033)),
            ((.5,0.),(5.,0.),(13.,2.5),(15.5,0.),(15.5,2.5),(15.5,3.25),(18.,0.),(18.75,0.),(25.,5.)),
            ((40.,40.),(50.,30.),(50.,40.),(75.,60.),(150.,150.)),(-.03,.03)):
        base,w201,w=group
        r201=base*(1.-w201*opp)
        r203=1.+w*opp
        ie,im=(i*.001 for i in bias)
        # Put both receivers' currents on the high-impedance side in
        # one control and split them exactly in another. Include the
        # full 1 uA leakage on release.
        e0,m0=cap
        ce=e0*.001
        cm=m0*.001
        e,m,eh,mh=response(0.,0.,v-.03,r201,r203,ce,cm,-ie,-im-.001)
        t_high=cross(e,.75*(v+.03),True)
        t_rel=cross(m,1.8,True)
        force=2. if v>=2.7 else .40
        hold=.25+drop
        e,m,ef,mf=response(v+.03,v+.03,v+.03,r201,r203,ce,cm,ie,im-force)
        limit=cross(m,hold,False)
        mr=cross(m,.4,False)
        steady=((v+.03)/r201+hold/r203+ie)/(1./r201+1./r203)
        load=(steady-hold)/r203+im
        rate=(1./r201+1./r203)/ce
        edge=e(limit)if limit>=0. else 0.
        def held(t):
            return e(t)if t<=limit else steady+(edge-steady)*exp(-rate*(t-limit))
        tl=cross(held,.25*(v-.03),False)if limit>0 else -1.
        t60=cross(held,.60,False)if limit>0 else -1.
        # Strictly preserve .60 V with the same opposing die-ground
        # controls. The uncertain propagation time is checked separately.
        active=(v>=1.7 and sum(bias)<=18.75 and group==(12.,.0125,.005)
                and e0<=50. and m0<=40.)
        # Below 3 V the CPU may not boot. Only the level and sink
        # requirements for assertion apply. Keep every rising result
        # including thresholds the node cannot reach below 1.8 V.
        fall=load<force and steady<min(.60,.25*(v-.03)) and (
              0.<t60<1. and 0.<tl<1. and 0.<mr<1. and .0<limit<1.)
        rise=eh>.75*(v+.03) and 0<t_high<4. and 0<t_rel<2.
        yield dict(VDD=v,R201=r201*1000,R203=r203*1000,pull_k=base,pull_error=w201,drift=w,Iext_uA=ie*1000,
                Iraw_uA=im*1000,offset=drop,C_pF=e0,Craw_pF=m0,high_V=eh,low_V=steady,
                raw_hi_V=mh,high_mV=(eh-.75*(v+.03))*1e3,low_mV=(.25*(v-.03)-steady)*1e3,
                pad_mV=(.60-steady)*1.e3,rise_us=t_high,fall_us=tl,
                fall60_us=t60,raw_rise_us=t_rel,raw_fall_us=mr,clamp_us=limit,
                max_sink_mA=force,static_sink_mA=load,
                stuck_host_mA=3.63/r203,absolute_425_mV=(.425-steady)*1000.,
                design=active,fall_ok=fall,rise_ok=rise,
                within=fall and (v<3. or rise) and 3.63/r203<5.)


def gate():
    # Q1401 turns on to disable the Q1402 bleed. Below 0.8V the buffer
    # output may be arbitrary. A nonzero gate current remains admissible
    # only during the startup interval with the sensor inhibited.
    for phase,x,i_q,i_g,rr,v in product(('early','held','valid'),
                  (0.,3.,4.65,5.10),(0.,.03,.04,.05,.10),(0.,.010),
                  (-.035,.035),(0.,.79,.8,1.65,1.70,2.376,3.11605,3.46)):
        r=47.*(1.+rr)
        # ±10 uA includes DMG gate and PCB leakage. Credit no hot BSS
        # conduction at 0.11 V alone without independent qualification.
        hi=x-r*(i_q+i_g)
        tau=(1.5*1.06+.65+.006)*r
        time=tau*log(hi/(hi-2.5))if hi>2.5 else -1.
        allowance=(x-2.5)/r-i_g
        rn=(x-.15)/r+i_g
        maxron=.15/max(.00001,rn)*1000.
        # Powered release after a genuine low-VDD interval begins with
        # a full 12 ms timer. Keep a chattering low-battery trajectory
        # below the release decision and exploit no assumed hold-up.
        authorized=phase=='held' and v>=3.11605 and x>=4.65 and i_q<=.03
        above_vpor=(phase=='held' and v>=1.70)
        buffered=above_vpor and v>=.8
        guaranteed=v>=3.11605 and phase=='valid'
        vgate=v-.03-.11-.03
        if guaranteed:
            upper=0.11+.03
        elif buffered:upper=.14
        else:upper=v+.03
        yield dict(phase=phase,VDD=v,X=x,BSS_leak_uA=i_q*1.e3,Q2_leak_uA=i_g*1.e3,
                R1408_k=r,pull_uA=x/r*1.e3,V_high=hi,time_us=time,
                Q2_high_margin_mV=(hi-2.5)*1.e3,max_BSS_uA=allowance*1.e3,
                RC_us=tau,max_Q1_ON_ohm=maxron,qualified_G1_min_V=vgate,
                logic_credit=bool(buffered or guaranteed),low_or_unknown_gate_max=upper,
                design=authorized,within=hi>2.5 and 0<=time<750.)


def charger():
    # U406 implements (B when C else A), A=0, B=RESET_RAW, C=CORE.
    # Apply worst +125 C limits from 74AUP1G97 rev 14. Scaling the
    # 3 V thresholds away from the test point is an installed condition.
    for v,shift,local,pgLeak,rawLeak,cap,a,b in product(
            (3.,3.11605,3.46),(.020,.040),(.010,.030),
            (19.6,25.,40.),(3.25,5.),(20.,50.,100.),(False,True),(False,True)):
        r=4.70*1.033
        z=22.6*.9875
        hi=v+shift
        lo=v-shift
        pg=(lo/r-pgLeak*.001)/(1/r+1/z)-local
        raw=lo-.001*((15.5+rawLeak+1.)*12.15+(rawLeak+1.)*1.005)-local
        trip=2.32*hi/3.
        reset=.88*lo/3.
        selected=a and b
        input_spare=min(pg-trip if a else reset-(.40+local),
                        raw-trip if b else reset-(.25+local))
        # VOL .11 at 20 uA, VOH 2.40 at 2.7 mA. The output has a
        # pulldown, no appreciable pull-up other than the EN bias.
        # Use the weaker .36 V low plateau too. CL settling rates are
        # conditional current bounds plus a conservative 20 ns allowance.
        bound=2.4-local if selected else .36+local
        out=bound-2. if selected else .4-bound
        outRail=.4-(.11+local)
        source=hi/108.625+.0015
        slew=(2.*cap/(2.70-source) if selected else
              (hi-.36)*cap/(2.70-.0015))+20.
        fallback=(hi-.11)*cap/(.020-.0015)+20.
        design=(shift==.020 and local==.010 and pgLeak==19.6 and rawLeak==3.25 and cap<=50.)
        yield dict(VDD=v,rail_V=shift,ground_V=local,PG_uA=pgLeak,raw_uA=rawLeak,
               C_EN_pF=cap,CORE=a,RESET_RAW=b,GPS_EN=selected,
               high_PG_V=pg,high_raw_V=raw,VTplus_V=trip,VTminus_V=reset,
               input_spare_mV=input_spare*1000.,gate_V=bound,gate_mV=out*1000.,
               VOL20_mV=outRail*1000.,source_uA=source*1000.,transition_ns=slew,
               inhibit_20uA_us=fallback*.001,design=design,
               within=min(input_spare,out,outRail)>0. and source<2.7 and slew<100. and fallback<10000.)


def gps_off():
    # The live EN source is only typical. Reserve 1 uA and 0.5 uA
    # surface leakage plus both unpowered 0.75 uA allowances.
    for vd,amps,extra,surface,ohm,off in product((0.,.20,.40,.65,.79,.80,1.5,3.46),
            (.3,1.,2.,5.),(1.5,3.,5.),(.5,1.),(98.75,101.25,108.625,111.375),(0.,.03)):
        current=amps+extra+surface
        # At VDD below 0.8 but above 0.2 V the AUP output behavior is
        # unspecified. Do not assume high-Z or award a clean inhibit.
        level=current*ohm*.001+off
        mode='unpowered' if vd<=.20 else 'gap' if vd<.8 else 'low'
        if mode=='gap':level=max(level,vd+off)
        if mode=='low':level=(.11 if current<=20. else 1.)+off
        design=ohm>108. and mode!='gap' and amps<=1. and extra==1.5 and surface==.5
        yield dict(VDD=vd,mode=mode,pull_k=ohm,U405_uA=amps,chip_uA=extra,
               PCB_uA=surface,offset_V=off,EN_V=level,off_mV=1000.*(.4-level),
               source_uA_limit=(.4-off)*1.e3/ohm,design=design,within=level<=.4)

def run(where):
    for tag,gen in [('supervised',levels),('partial',partial),('timing',charge),
                    ('retire',residual),('runmr',command),('runinput',input_mr.divider),
                    ('runoutput',input_mr.buffer),('enablecpu',reset),('highgate',gate),('charger',charger),('gpsoff',gps_off)]:
        rows=list(gen())
        write(where/('watch-'+tag+'-HOLD.csv'),rows)
        def fail(r):return not r.get('safe',r.get('within',False))
        m=[r for r in rows if r['design']and fail(r)]
        print(tag,len(rows),sum(r['design']for r in rows),len(m),sum(map(fail,rows)))
        require(not m, (tag,m[:1]))


if __name__=='__main__':run(Path(sys.argv[1]))

