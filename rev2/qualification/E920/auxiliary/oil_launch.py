"""Continuous U1401 input-power envelope at cold and prebiased launch.

Use V, A, µs, µF and ohms. The model requires feedback tracking and no
instantaneous correction when a prebiased output acquires regulation.
Use the separate off and warm-intersection tests for that acquisition.
"""
import csv
from itertools import product
from math import exp,expm1
from report import HERE,require

REFERENCE=.808
BIAS=150.e-9
RESHIGH=4990.
RLOW=1000.
TRIM=14.3
VIN=4.65
QIN=.005
FF_MIN=.2068
FF_MAX=.2332
STEP=2.
PORT=.085
# 390 µA U501 VIN, 280 µA UV/OV, 200 µA SHDN,
# 1.20 mA reservoir leakage. Retain all four after turn-on.
LOCAL=.00207


def network(n,low,trim=TRIM,span=125.):
    # The positive path is 0 to 50 milliohm beyond the solder allowance.
    # Mirror its entire contribution for the independent pressure run.
    top=RESHIGH+360.
    delta=RESHIGH*(.0001+span*2.e-6+.0005)+360.*(.001+span*10.e-6+.001)+.01
    tol=(.0005+span*10.e-6 if trim==TRIM else .001+span*25.e-6)
    spread=trim*tol+n*(.005*trim+.05)+.05+.05
    return 1./(1./(top-delta)+1./40.e6),top+delta,RLOW+trim-low-spread


def history(emit):
    rows=[]
    for trim,span,n,leg in product((14.,TRIM),(65.,125.),(1,2,3,6),(.85,2.)):
        h,H,m=network(n,leg,trim,span)
        upper=2.*(RLOW+trim)-m
        lower=m+.05
        mn=.792*(1.+h/upper)-BIAS*h
        mx=.808*(1.+H/lower)+BIAS*H
        rows.append(dict(trim_ohm=trim,TCR_K=span,rt_tests=n,R1403_delta=leg,
            top_min=h,top_max=H,R1404_min=lower-RLOW+leg,R1404_max=upper-RLOW-leg,
            bottom_low=lower,bottom_high=upper,opposed_copper_low=m,
            dc_lower_V=mn,dc_upper_V=mx,
            opposing_upper_V=.808*(1.+H/m)+BIAS*H))
    emit('oil-network',rows)
    pair=[r for r in rows if r['trim_ohm']==TRIM and r['TCR_K']==125.
          and r['R1403_delta']==.85 and r['rt_tests'] in (2,3)]
    for r,(a,b) in zip(pair,((13.981975,14.668025),(13.860475,14.789525)),strict=True):
        require(abs(r["R1404_min"]-a)<1.e-9 and abs(r["R1404_max"]-b)<1.e-9
                and 4.9<r["dc_lower_V"]<r["dc_upper_V"]<5.1,"installed RT history")


def branch(H,L,c,C,ref,bias,begin,T,port):
    """Independent attainable end-of-ramp reference point for a clamped start."""
    a=-expm1(-T/(H*c))
    w=begin*(1.-a)+H*ref/L*(1.-H*c/T*a)+H*bias*a
    v=ref+w
    rate=ref/T+(ref/L+bias-w/H)/c
    return v,v*(C*rate+ref/L+bias+LOCAL+(PORT if v>=port else 0.))


def bound(n,low,begin,trip,C,eta,trim=TRIM):
    h,H,L=network(n,low,trim)
    short=h*FF_MIN
    long=H*FF_MAX
    k=H/L
    final=REFERENCE*(1.+k)+H*BIAS
    fixed=LOCAL+REFERENCE/L+BIAS
    # While tracking f(t), KCL at FB gives
    # dV/dt = df/dt + ((1+Rtop/Rbot)f + Rtop*Ib − V)/tau.
    # The capacitor voltage V−f cannot exceed k*REFERENCE+H*BIAS.
    # The bound remains valid when Ib changes sign during the ramp.
    def power(slope,end):
        def quad(a,b,load):
            if a>b:return (-1.,0.)
            apex=.5*(final+short*(slope+(fixed+load)/C))
            v=min(b,max(a,apex))
            return v*(fixed+load+C*(slope+(final-v)/short)),v
        return max(quad(0.,min(trip,end),0.),quad(trip,end,PORT))
    # For 400…1600 µs the comparison solution from V0 is increasing
    # even at t=0. Starting tracking later at or below V0 is bounded.
    # In each bin oppose the earliest slope and latest forced ramp
    # endpoint. Decay the residual only to the earliest bin boundary
    # and use the largest tau there. 1−(1−exp(−x))/x increases for x>0.
    require(begin/short<REFERENCE/1600.,"initial voltage comparison")
    def window(a,b):
        limit=(REFERENCE*(1.+k*(1.+short/b*expm1(-b/short)))
               +H*BIAS+begin*exp(-a/long))
        watts,v=power(REFERENCE/a,min(limit,final))
        return watts,v,a,b,limit
    peak=max(window(400.+STEP*j,400.+STEP*(j+1)) for j in range(600))
    # For slower ramps no voltage-endpoint estimate is needed. The
    # unrestricted voltage interval and fastest slope left suffice.
    later=power(REFERENCE/1600.,final)[0]
    settled=power(0.,final)[0]
    def conv(w):return QIN+w/(VIN*eta)
    upper=max(peak[0],later,settled)
    # Check attainable points at all 4 combinations of Rtop and C1409
    # and at the global endpoints plus both edges of the limiting bin.
    seen=[]
    for top,c,t in product((h,H),(FF_MIN,FF_MAX),(400.,850.,1600.,peak[2],peak[3])):
        v,p=branch(top,L,c,C,REFERENCE,BIAS,begin,t,trip)
        require(p<=window(t,t)[0]+1.e-10 and p<=upper+1.e-10,
                "feedback endpoint envelope")
        seen.append(p)
    out=conv(upper)
    return dict(rt_tests=n,R1403_delta=low,initial_max_V=begin,port_on_V=trip,
               C_uF=C,eta=eta,Iextra_A=LOCAL,Rhi_min=h,Rhi_max=H,Rlo_min=L,
               min_tau_us=short,max_tau_us=long,max_steady_V=final,
               bin_low_us=peak[2],bin_high_us=peak[3],V_bound=peak[4],peak_V=peak[1],
               fast_A=conv(peak[0]),slow_A=conv(later),settled_A=conv(settled),
               point_A=conv(max(seen)),upper_A=out,spare_mA=(.48-out)*1000.,
               required=n<=2 and begin<=.35 and (begin==0. or trip>=3.9)
                      and C<=173. and eta>=.70)


def acquisition(emit,worst):
    # A negative initial feedback pin is a separate correction problem.
    # Convert all the associated rail charge at the larger terminal
    # voltage. This is a sliding-window charge diagnostic only.
    records=[]
    def add(group,n,q,v,cap):
        drop=max(0.,q-v)
        need=cap*drop
        window=need*max(q,v)/(.70*VIN)
        records.append(dict(group=group,row=n,cap_uF=cap,terminal_V=v,
              feedback_cap_V=q,FB_V=v-q,correction_uC=need,extra_per_1us_A=window,
              interval_480_us=window/(.48-worst),
              opposed_1us_mA=1000.*(.48-worst-window)))
        return window
    for group,expected in (("stroke",1440),("warm",2304)):
        with (HERE.parent/"buck"/("watch-"+group+"-HOLD.csv")).open() as stream:
            rows=list(csv.DictReader(stream))
        chosen=[]
        for i,r in enumerate(rows):
            if r["design"]!="True":
                continue
            if group=="stroke":
                q,v,c=(float(r[k]) for k in ("Vff","Vout","co_uF"))
            else:
                v=float(r["before_V"])
                q,c=v-float(r["before_fb"]),float(r["cap_uF"])
                require(float(r["ref_us"])>=400. and 0.<=float(r["terminal_V"])<=.35,
                        "feedback handoff")
            require(c<=173. and 0.<=q<=.35 and 0.<=v<=.35 and r["within"]=="True",
                    ("warm startup",group,i))
            delta=add(group,i,q,v,c)
            if group=="warm":
                require(abs(delta*.70/float(r["eta"])-float(r["initial_peak_A"]))<1.e-12,
                        ("FB correction energy",i))
            chosen.append(delta)
        require(len(chosen)==expected and 0.<max(chosen)<.000001,
                ("reacquisition problem or missing control",group))
    for i,low in enumerate((0.,.0001,.0002,.00025,.0005,.001,.010)):
        add("opposed",i,.35,.35-low,173.)
    require(any(r["opposed_1us_mA"]<0. for r in records),"no correction pressure")
    emit("oil-catch",records)
    print("Maximum assumed U1401 reacquisition above envelope, per 1 us A",
          max(r["extra_per_1us_A"] for r in records if r["group"]!="opposed"))


def piecewise(emit,bounds):
    # Independent solution across changes in the sign of feedback current.
    # Work in voltage across C1409, not the output-voltage envelope.
    records=[]
    for n,delta,initial,trip in product((1,2),(.85,2.),(0.,.35),(0.,3.9)):
        if initial and not trip:
            continue
        envelope=next(r['upper_A'] for r in bounds if r['required'] and
              (r['rt_tests'],r['R1403_delta'],r['initial_max_V'],r['port_on_V'])==
              (n,delta,initial,trip))
        h,H,L=network(n,delta)
        worst=-1.
        count=0
        for R,B,C,T,ref,sign,delay in product((h,H),(L,2.*(RLOW+TRIM)-L),(FF_MIN,FF_MAX),
                (400.,487.5,850.,1079.75,1599.9,1600.,1600.001,6000.,20000.),
                (.792,.808),(-1,1),(0.,.5,1.) if initial else (0.,)):
            tau=R*C
            catch=delay*initial*T/ref
            a=catch
            w=initial-a*ref/T
            # The command catches prebias at a. Alternate the current at
            # internal boundaries, including immediately after the knee.
            for t in (catch+.20*(T-catch),catch+.70*(T-catch),T,T+500.,T+5.*tau):
                slope=ref/T if t<=T else 0.
                f=ref*min(1.,a/T)
                end=ref*min(1.,t/T)
                bias=sign*BIAS
                base=R*((f-slope*tau)/B+bias)
                w=base+R/B*slope*(t-a)+(w-base)*exp(-(t-a)/tau)
                v=end+w
                for pin in (bias,-bias):
                    local=end/B+pin
                    dv=slope+(local-w/R)/C
                    load=LOCAL+local+(PORT if v>=trip else 0.)
                    amps=QIN+max(0.,v*(load+173.*dv))/(VIN*.70)
                    count+=1
                    if amps>worst:
                        worst=amps
                        at=dict(top=R,bottom=B,C1409_uF=C,T_us=T,endpoint=ref,
                                catch_us=catch,t_us=t,curr_nA=pin*1.e9,V=v,
                                dVdt_mV_us=1.e3*dv,point_A=amps)
                a=t
                sign=-sign
        records.append(dict(rt_tests=n,R1403_delta=delta,initial_V=initial,trip_V=trip,
                   samples=count,**at,bound_A=envelope,separation_mA=1000.*(envelope-worst)))
    emit("oil-continuity",records)
    require(len(records)==12 and min(r["separation_mA"] for r in records)>0.,
            "piecewise trajectory leaves envelope")
    print("U1401 signed samples",sum(r["samples"] for r in records),
          "minimum enclosure margin mA",min(r["separation_mA"] for r in records))


def verify(emit):
    history(emit)
    cases=list(product((1,2,3,6),(.85,2.),(0.,.05,.10,.30,.35,.40),
                  (0.,3.9,4.10,4.292),(173.,200.),(.65,.70)))
    rows=[bound(*x) for x in cases]
    prior=[bound(*x,trim=14.) for x in cases]
    emit("oil-launch-255",prior)
    require(len(prior)==len(rows) and all(a["upper_A"]<b["upper_A"]
            for a,b in zip(rows,prior,strict=True) if a["required"]),"prior launch reference")
    emit("oil-launch",rows)
    selected=[x for x in rows if x['required']]
    cold=[x for x in selected if x['initial_max_V']==0.]
    warm=[x for x in selected if x['initial_max_V']>0.]
    pressure=[x for x in rows if x['initial_max_V']==.35 and
             x['port_on_V']==0. and x['eta']==.7 and x['C_uF']==173.]
    require(len(selected)==64 and min(r['spare_mA'] for r in selected)>0.
            and min(r['point_A'] for r in pressure)>.48,
            "U1401 continuous ramp and early load pressure")
    acquisition(emit,max(x["upper_A"] for x in selected))
    piecewise(emit,rows)
    print("U1401 continuous-time cold / prebiased upper and warm immediate point, A",
          max(x['upper_A'] for x in cold),max(x['upper_A'] for x in warm),
          min(x['point_A'] for x in pressure))
