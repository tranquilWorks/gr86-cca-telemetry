"""Endpoint screens. All rows are unbuilt electrical hypotheses."""
from itertools import product
from math import exp,log,log1p,expm1
from circuit import sense,diff,delay,load,F1,MODELS
from run import PREV
from simulate_reverse import require,read,write

# X to supervisor RESET, RESET to EN, EN to GND.
OUT={
 'fixture':((10000.,.005),(0.,0.),(2870.,.005)),
 'strong':((2490.,.005),(0.,0.),(1050.,.0125)),
 'spare':((4530.,.0125),(100000.,.0125),(33200.,.0125)),
 'light':((4530.,.0125),(33200.,.0125),(12000.,.0125)),
 'tight':((4530.,.0125),(53600.,.0125),(16000.,.005)),
 'lower12':((4530.,.0125),(53600.,.0125),(12700.,.005)),
 'tightWide':((4530.,.025),(53600.,.025),(16000.,.010)),
 'tightWet':((4530.,.035),(53600.,.035),(16000.,.0125)),
 'chosen':((4530.,.0125),(53600.,.0125),(19600.,.0125)),
 'wide':((4530.,.025),(53600.,.025),(19600.,.025)),
 'wet':((4530.,.035),(53600.,.035),(19600.,.035)),
}

def output(label,noise=.020,c=50.,leak=.40e-6):
    cfg=OUT[label]
    points=[]
    for i,j,k in product((-1.,1.),repeat=3):
        a,b,d=[r*(1.+pol*v)for (r,v),pol in zip(cfg,(i,j,k))]
        # Bound the OD node at its low endpoint. Charge across both
        # branches is signed. Test min at 1.7 V and upper at 2V from below.
        v=.25+noise
        lower=(1.7-noise-v)/a-v/(b+d)-leak
        upper=(2.+noise-(.25-noise))/a-(.25-noise)/(b+d)+leak
        # Direct path uses TI's terminal delay only. For a split path,
        # first give RESET the entire loaded delay, then settle EN.
        g=1./(a+b)+1./d
        g0=1./b+1./d if b else 0.
        tau=c*1e-6/g
        loadHi=(4.65-noise)/(a+b)
        hi=(loadHi-leak)/g
        worst=(5.10+noise)/(a+b)
        v0=(worst+leak)/g
        v1=(v/b+leak)/g0 if b else v
        td=(c*1e-6/g0*log((v0-v1)/(.56-noise-v1))) if b else 0.
        tplus=-tau*log1p(-(.75+noise)/hi) if hi>.75+noise else 1.e9
        v17=((1.70+noise)/(a+b)+leak)/g
        # EN is initially low in the no-residual assumption only.
        points.append(dict(
          min_X_VIH=(.65-noise)*(1.+(a+b)/d)-leak*(a+b)-noise,
          min_X_VIL=(.56-noise)*(1.+(a+b)/d)-leak*(a+b)-noise,
          max_low_V=v1+noise,min_high_V=hi-noise,max_high_V=v0+noise,
          max_floating_before_1V7_V=v17+noise,
          EN_low_us=td,EN_up_us=tplus,slow_EN_tau_us=tau,
          min_sink_uA=lower*1.e6,max_sink_uA=upper*1.e6,
          max_clamp_input_uA=1.e6*((5.10+noise)/a+leak),
          max_steady_input_uA=1.e6*((5.10+noise)/(a+b+d)+leak),
          min_low_head_mV=1.e3*(.56-noise-v1),min_high_head_mV=1.e3*(hi-.75-noise),
          min_floating_head_mV=1.e3*(.56-noise-v17),
          min_current_head_uA=lower*1e6-300.,min_1V7_limit_head_uA=400.-upper*1e6))
    z={k:(min if k.startswith('min')else max)(p[k] for p in points) for k in points[0]}
    # Include both sense and supply, without displacement credit.
    fixed=sense('E4080_120',1)['steady_uA']+7.
    z['steady_X_uA']=fixed+z['max_steady_input_uA']
    z['short_X_uA']=fixed+z['max_clamp_input_uA']
    return z

def sense_sweep(out):
    cells=[]
    for m,noise,line,b,od in product(MODELS,(.001,.005,.020),(.020,.040),(1.,2.),(0.,.05,.10)):
        current=b*MODELS[m][5]
        a=sense(m,-1,od,line,noise,current)
        h=sense(m,1,od,line,noise,current)
        cells.append(dict(model=m,pickup_mV=noise*1e3,X_mV=line*1e3,Ibias_uA=current,OD=od,
            trip_min_V=a['trip_V'],trip_max_V=h['trip_V'],fall_min_V=a['low_V'],
            fall_max_V=h['low_V'],rise_min_V=a['rise_V'],rise_max_V=h['rise_V'],
            pickup_spare_mV=(4.65-h['rise_V'])*1000.,
            settle_us=h['settle_us']if h['rise_V']<4.65 else '',
            tau_max_us=max(r[0]/(1+r[0]/r[1])*.00155 for r in (
             (sum(x*(1+y) for x,y in MODELS[m][3]),sum(x*(1+y)for x,y in MODELS[m][4])),)),
            early_against_3V99_mV=(a['trip_V']-3.99)*1000.))
    write(out/'threshold-HOLD.csv',cells)
    return cells

def panel(out):
    points=[dict(label=name,pf=c,shift_mV=1e3*shift,leak_uA=leak,**output(name,shift,c,leak*1e-6))
         for name,c,shift,leak in product(OUT,(10.,50.,100.),(.020,.040),(.40,1.,5.))]
    write(out/'loads-HOLD.csv',points)
    return points

def delay_grid(out):
    cells=[]
    # Bound the time constant independently with both resistors high.
    high=sense('E4080_120',1)
    a,b=MODELS['E4080_120'][3:5]
    tau=.00155/sum(1/sum(r*(1.+e) for r,e in pack) for pack in (a,b))
    up=high['settle_us']*tau/high['tauSense_us']
    ramp=output('tight')['EN_up_us']
    for cap,cs,leak,start,tpor in product((.15,.27,.33,.47,1.5,2.2,3.3),(0.,.020,.050),(0.,25.,100.),
                                        (0.,.10,.85,1.10),(300.,600.)):
        lo,hi=delay(cap,cs,leak,start)
        full=F1+(tpor+hi+up+ramp+5.)*.001
        cells.append(dict(nominal_nF=cap,min_effective_pF=cap*.98*1000.,
           max_effective_pF=(cap*1.02+cs)*1000.,stray_pF=cs*1e3,leak_nA=leak,
           assumed_CT_start_V=start,tPOR_us=tpor,formula_range=cap*.98>=.25,
           min_est_us=lo,max_est_us=hi,nominal_initial_allowed=start==0. and cap*.98>=.25,
           X_settle_us=up,late_extra_us=5.,EN_rise_us=ramp,prior_ms=F1,full_ms=full,
           remaining_ms=930.-full,por_30us_spare_us=lo-30.))
    write(out/'time-HOLD.csv',cells)
    return cells

def lag(x,y,rate,tau,initial):
    # An open, linearly falling X is filtered from a prior bounded state.
    # Return first time that x-rate*t + filter lag reaches y.
    if initial<=y:return 0.
    def u(t):return x-rate*t+rate*tau+(initial-x-rate*tau)*exp(-t/tau)
    left=0.
    right=max(0.,(x-y)/rate)+50.*tau+1.
    require(u(right)<=y,'sense bracket')
    for _ in range(64):
        m=(left+right)*.5
        if u(m)>y:left=m
        else:right=m
    return right

def separated(out):
    base=[r for r in read(PREV/'slow-HOLD.csv') if float(r['target_V'])==4.2]
    cfg=[('E4080_120',.05,.005,.020,30.),('E4080_120',.05,.005,.020,100.),
         ('E4080_120W',.05,.005,.020,100.),('E4080_120',.10,.005,.020,100.),
         ('E4080_120',.05,.020,.040,100.),('E4080_100',.05,.005,.020,100.),
         ('E4080',.05,.005,.020,30.),('E4080',.05,.005,.020,100.),
         ('E4080_wide',.05,.005,.020,100.),('E4080',.10,.005,.020,100.),
         ('E4080',.05,.020,.040,100.),('E4080_1050',.05,.005,.020,100.),
         ('E4080_2200',.05,.005,.020,100.),('EG01',.05,.005,.020,50.),
         ('EG01',.05,.005,.020,100.)]
    cells=[]
    for m,od,pick,gnd,t in cfg:
        s=sense(m,-1,od,gnd,pick)
        k=s['trip_V']
        # Upper bound from opposing divider extremes, high tolerance on both.
        def high(n):return sum(x*(1.+y)for x,y in MODELS[m][n])
        tau=.00155/(1./high(3)+1./high(4))
        drop=max(output(n)['EN_low_us'] for n in ('chosen','tight','lower12')) if m!='EG01' else 0.
        for ix,q in enumerate(base):
            get=lambda p:float(q[p])
            x=get('X_initial_V');y=get('Y_initial_V');a=get('X_load_mA')*.001/get('storage_X_uF')
            b=get('Y_load_mA')*.001/get('storage_Y_uF');w=get('wait_us')
            xs=x-a*w;ys=y-b*w;d=ys-xs
            require(abs(d-get('Y_minus_X_V'))<1e-7,'rail reconstruction')
            wait=lag(x,k,a,tau,5.10)
            # Reserve two outer ticks, 5us EN deglitch and 50us for
            # the unverified opening. No prior RESET assertion credited.
            ready=wait+t+drop+2./.44+5.+50.
            risk=xs>=2.5 and d>0.
            cells.append(dict(model=m,OD=od,sense_mV=pick*1e3,X_mV=gnd*1e3,tPD_us=t,ref=ix,
               Ystart_V=y,capX_uF=get('storage_X_uF'),capY_uF=get('storage_Y_uF'),
               loadX_mA=get('X_load_mA'),loadY_mA=get('Y_load_mA'),wait_us=w,
               X_V=xs,Y_V=ys,diff_mV=d*1e3,X_trigger_V=k,tau_us=tau,
               crossing_us=wait,off_us=ready,head_us=w-ready,active_risk=risk,
               missed=risk and w<ready,prospective_211_A=max(0.,d)/.211245768,
               prospective_141_A=max(0.,d)/.141))
    require(len(base)==240,'source rows')
    write(out/'lag-HOLD.csv',cells)
    return cells

def comparator(out):
    cells=[]
    for r10,r33 in ((.00235,.003125),(.005,.005),(.01,.01)):
        for x,travel,head,pickup,bias in product((2.5,3.72825513,3.99,4.65,5.10),(.0,.01,.02,.1),
                (.005,.020,.040),(.005,.010),(25.,100.)):
            a,b=diff(-1,0.,head,pickup,bias,r10,r33)
            g,h=diff(1,travel,head,pickup,bias,r10,r33)
            trip=g*x+h
            ydraw=(5.1+head)/(10499*(1.-r10)+33200*(1.-r33))+bias*1e-9
            xdraw=(5.1+head)/(10000*(1.-r10)+33200*(1.-r33))+bias*1e-9
            cells.append(dict(R10=r10,R33=r33,X_V=x,overdrive_mV=travel*1e3,rail_mV=head*1e3,
                 pickup_mV=pickup*1e3,leak_nA=bias,early_mV=1.e3*(a*x+b),
                 late_mV=trip*1e3,head_vs_199mV=199.288275-1.e3*trip,
                 Y_uA=ydraw*1.e6,X_uA=xdraw*1.e6,
                 loss_mV=ydraw*4200./233.66*1.e3,
                 active_IQ_with_MR100k_uA=(xdraw+35e-6+5.1/100000.)*1.e6,
                 MR_45k_uA=(xdraw+35e-6+5.1/45000.)*1.e6))
    write(out/'diff-HOLD.csv',cells)
    return cells

def high_shelf(out):
    """Independent kinematic control with prior high Y. Not a time history."""
    cells=[]
    for x,y,c,i,t in product((4.48,4.65,4.85,5.10),(4.466,4.65,4.90,5.10),
                             (251.462575,695.117),(7.04,14.70,100.),(.1,500.,1500.,3000.)):
        left=y-.001*i*t/c
        enabled=left-x
        early=sense('E4080_120',-1)['rise_V']
        latest=sense('E4080_120',1)['rise_V']
        latest_assert=sense('E4080_120',1,0.)['trip_V']
        def sufficient(mv):
            g,b=diff(+1,mv*.001)
            return enabled>=g*x+b
        cells.append(dict(X_V=x,Y0_V=y,C_uF=c,I_mA=i,prior_us=t,
                 remaining_V=left,prebias_mV=enabled*1000.,can_release=x>=early,
                 all_eligible=x>=latest,clean_above_trip=x>latest_assert,
                 loss211_A=max(0.,enabled)/.211245768,loss141_A=max(0.,enabled)/.141,
                 must_hold=enabled>0. and x>=early,MR10=sufficient(10.),MR100=sufficient(100.)))
    write(out/'residual-HOLD.csv',cells)
    return cells

def start(out):
    cells=[]
    for typ,c,leak,extra,twake,ramp in product(('chosen','tight','lower12'),
             (.270,.470),(0.,25.),(.020,.050),(300.,600.,2000.),(.000375,.00075,.002,.01)):
        d=output(typ)
        h=delay(c,stray=extra,leak_nA=leak)[1]+twake
        free=max(0.,d['min_X_VIH']-1.72)
        low=max(0.,d['min_X_VIL']-1.72)
        cells.append(dict(trial=typ,cap_nF=c,leak_nA=leak,stray_pF=extra*1e3,por_us=twake,
            slope_V_per_ms=ramp*1000.,total_us=h,min_X_VIH=d['min_X_VIH'],min_X_VIL=d['min_X_VIL'],
            rise_spare_us=free/ramp-h,low_spare_us=low/ramp-h,
            rise_V_per_ms=1000.*free/h,low_V_per_ms=1000.*low/h))
    write(out/'por-HOLD.csv',cells)
    return cells

def screen(out):
    a=sense_sweep(out);b=panel(out);c=delay_grid(out);d=separated(out)
    e=comparator(out);f=high_shelf(out);g=start(out)
    require(output('tight')['min_floating_head_mV']>0 and
            output('tight')['min_current_head_uA']>0 and
            output('tight')['min_1V7_limit_head_uA']>0,'split load')
    require(output('fixture')['min_current_head_uA']<0 and
            output('strong')['min_1V7_limit_head_uA']<0,'pressure loads')
    require(max(x['rise_max_V'] for x in a if x['model']=='E4080_120H')>4.65,'part control')
    require(any(r['all_eligible'] and not r['MR100'] and r['prebias_mV']>190 for r in f),'high shelf')
    require(any(x['missed'] for x in d if x['model']=='EG01'),'timing alternative')
    return tuple(map(len,(a,b,c,d,e,f,g)))

