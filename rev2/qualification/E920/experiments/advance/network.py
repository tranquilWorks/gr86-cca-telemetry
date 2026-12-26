"""Bound the independent release monitor before using switched records."""
from itertools import product
from math import exp,log,inf
from controller import HERE,require,write,divider
from input_threshold import devices,invert
from protection import dc
G=(-1,1)
# Upper, lower nominal, relative and contact/absolute allowance.
# Each count is one independent 0.50% + 50mΩ added on the RT leg.
def splits():
    yield 'issued',0.,19100.,0.,.007,0.,0.,0.
    yield 'tap',16000.,3090.,.00235,.0125,.05,.05,.05
    for series in (22600,53600):
        yield 'series'+str(series),16000.,3090.,.00235,.0125,.05,.05,.075
    for n,t,a in ((1,.00235,.05),(2,.00235,.05),(2,.00385,.25),(3,.00485,.3)):
        yield 'life%d_%d'%(n,round(t*1e6)),16000.,3090.,t,.004125+.005*n,a,.05+.05*n,.05
    for i in (.10,1.,5.):
        yield 'injection%g'%i,16000.,3090.,.00235,.0125,.05,.05,i
    yield 'hv',0.,19100.,0.,.007,0.,0.,.15

def release():
    result=[]
    corners=list(devices(19100.,'selected43',43200.))
    for tag,t,b,tu,bu,tc,bc,iu in splits():
        for top,bot in product((G if t else (1,)),G):
            rt=t*(1+top*tu)+tc*top
            rb=b*(1+bot*bu)+bc*bot
            ratio=rb/(rt+rb)
            req=ratio*rt
            for sign in G:
                current=sign*iu*1.e-6
                # Simultaneous adverse sign for both leaks. The extra 50 nA
                # pin component crosses all of R142, even if it were the
                # only leakage present. Across resistive endpoints the two
                # opposed signs give the highest and lowest loaded SENSE.
                series=int(tag[6:]) if tag.startswith('series')else 0.
                tip=sign*50.e-9*series*1.0125
                pin_drop=current*req+tip
                # In the split case the input draws its current from the
                # midpoint. Only the Thevenin fraction reaches RELEASE.
                burden=ratio*current
                values=[]
                for j,(parts,e) in enumerate(corners):
                    if parts[4]>19100.:continue  # both R125 states are replaced
                    part=list(parts)
                    part[4]=rt+rb
                    bias=list(e)
                    bias[2]+=burden
                    r1,r2,r3,r4,r5,r6,r7=part
                    def pick(vth,vlo):
                        return vth+r1*(vth/r2+(vth-vlo)/r3+bias[0])
                    a0,a1=pick(.400,.25),pick(.413,0.)
                    _,a,y,_=dc(6.,30.,part,bias)
                    vd,x,z,_=dc(8.,30.,part,bias)
                    ma=(x-a)*.5
                    mb=(z-y)*.5
                    lo,hi=(6.+(v-y)/mb for v in (.397,.403))
                    ref=dict(intercept=a,gradient=ma,R126=r6,EN_nA=bias[1]*1e9)
                    _,high,_,_=dc(60.,30.,part,bias)
                    u=7.
                    release=a+(u-6.)*ma
                    guard=6.73210997951
                    vv=a+(guard-6.)*ma
                    # Signal referred to ground. Additional acquisition errors
                    # are applied only once, when comparing to VIT.
                    gain=(.8 if tag=='hv' else .4)
                    rise=.8*1.01*1.035*1.20 if tag=='hv' else .414
                    fall=.808 if tag=='hv' else .400
                    late=.8*.99*.8 if tag=='hv' else .377
                    dv=0.04 if tag=='hv' else .025
                    # Conservative .25 V pre-release floor at U123 clamp,
                    # and driven-high loading in the hot drain case.
                    tmax=.25*ratio-pin_drop
                    smin=(a+(a0-6.)*ma)*ratio-pin_drop
                    slo=(a+(lo-6.)*ma)*ratio-pin_drop
                    turn=6.+(((rise+dv+pin_drop)/ratio)-a)/ma
                    gate=invert(ref,1.10,2.4,0.,.03)
                    on=invert(ref,1.25,2.4,0.,.03)
                    values.append(dict(corner=j,pickup_lo_V=a0,pickup_hi_V=a1,drop_lo_V=lo,drop_hi_V=hi,
                        as_EN_lo_V=gate,as_EN_hi_V=on,allow7_V=7.-max(on,a1,turn),
                        active_spare_mV=1000.*(guard-max(hi,gate)),
                        at3V_spare_mV=1000.*(6.472934657162-max(hi,gate)),
                        release_V=release,V7_mV=1000.*(release*ratio-pin_drop-rise-dv),
                        rising_mV=1e3*(smin-rise-dv),steady_mV=1000.*(slo-fall-dv),
                        guard_mV=1000.*(vv*ratio-pin_drop-fall-dv),
                        low_spare_mV=1.e3*(late-dv-tmax),
                        SENSE_60V=high*ratio-pin_drop,OUTA_60V=high,
                        top_mW=1000.*rt*((high/(rt+rb))+burden)**2,
                        lower_mW=1000.*rb*((high/(rt+rb))-current*(1-ratio))**2,
                        max_UV_R139_mW=(60.-22.8)**2/r7*1000.))
                d=dict(kind=tag,RA=rt,RB=rb,Ohm=rt+rb,
                       signed_upper_pct=top*tu*100.,signed_lower_pct=bot*bu*100.,
                       SENSE_nA=current*1.e9,U123_nA=burden*1.e9,ratio=ratio,source_ohm=req,series_ohm=series,series_offset_mV=tip*1.e3,
                       lowfreq_pF=25.*ratio**2,nominal_V=gain/ratio,
                       low_R125_spare=rt+rb-18966.3,high_R125_spare=19233.7-rt-rb)
                for key in values[0]:
                    if key=='corner':continue
                    high=key.endswith(('_hi_V','_mW','_60V'))or key=='as_EN_lo_V'
                    extremum=(max if high else min)(values,key=lambda q:q[key])
                    d[key]=extremum[key]
                    d[key+'_source']=extremum['corner']
                result.append(d)
    return result

def raw():
    rows=[]
    for kind,err,origin in product(('38k','6k49','100k'),(.005,.010),(.020,.080)):
        for ts,ls,current in product(G,G,G):
            a=divider(kind,ts)[0];b=divider(kind,-ls)[1]
            for od in (.0,.01,.05):
                ratio=b/(a+b)
                t=a*ratio
                # Rectangular thresholds, not a simultaneous hysteresis fit.
                ref=lambda x:x/ratio+current*50.e-9*a
                lo=ref(.387-od-err)-origin
                hi=ref(.404+od+err)+origin
                cut=ref(.400+err)+origin
                rows.append(dict(kind=kind,RA=a,RB=b,pickup_mV=err*1e3,offset_mV=origin*1e3,
                   sense_nA=current*50.,OD_mV=1e3*od,early_cut_V=cut,fall_V=lo,rise_V=hi,
                   low_guard_V=6.73210997951-cut,rise_spare_V=7.-hi,stall630_V=lo-6.3,
                   high_V=(60.+origin)*ratio-current*50.e-9*t,highest_ohmic_mW=(60.+origin)**2/a*1000.,
                   divider_mA=1000.*(7.+origin)/(a+b),tau_us=t*.000178))
    return rows

def manual():
    # Resistance and output offsets do not have to move in the same direction.
    # X includes the power supply at the TPS3703E pins. Signs on the auxiliary
    # chip refer its sink and bias to that ground.
    rows=[]
    for kind,ra,rs,rd in [('tap',0.,0.,0.),('hv',1130.,1000.,1050.),('hv2',1500.,2000.,2000.)]:
        for t,x,delta,pf,iu in product((45.,100.,200.),(.8,1.,1.3,1.7,1.8,2.7,3.,4.036,4.65,5.10,5.18,5.50),
                                         (.020,.060),(50.,60.,100.),(.40,.70,1.50)):
            v=[]
            for offset,w,sign in product(G,G,G):
                for turn in (product(G,repeat=3)if ra else [(0,0,0)]):
                    up,step,bottom=(r*(1+.0125*s)for r,s in zip((ra,rs,rd),turn))
                    bias=x+w*delta
                    floor=max(0.,(.30 if ra else .25)+offset*delta)
                    leak=sign*iu*1.e-6
                    g=1.e-3/t
                    nor=(1./bottom if bottom else 0.)
                    load=(1./(up+step) if up else 0.)
                    normal=(x*g+load*bias-leak)/(g+load+nor)
                    rth=1./(g+load+nor)
                    low=floor if not up else (g*x+floor/step-leak)/(g+nor+1./step)
                    def total(vol):
                        if not up:return max(0.,g*(x-vol)-leak)
                        vmr=(g*x+vol/step-leak)/(g+nor+1./step)
                        return max(0.,(bias-vol)/up+(vmr-vol)/step)
                    demand=total(floor)
                    initial=max(0.,(bias-floor)/up+(normal-floor)/step)if up else demand
                    lowtime=(0. if not up else
                         pf*1e-6/(g+nor+1./step)*log((normal-low)/(.30-low))
                         if low<.30<normal else -1.)
                    tau=rth*pf*1e-6
                    rise=(tau*log(normal/(normal-1.40)) if normal>1.40 else -1.)
                    # A discharged MR capacitor is more demanding on release.
                    v.append(dict(mr_lo_V=low,mr_hi_V=normal,load_uA=demand*1.e6,zero_sink_uA=total(0.)*1e6,
                                  initial_uA=initial*1.e6,normal_uA=((x-normal)*g+load*(bias-normal))*1.e6,
                                  low_settle_us=lowtime,high_settle_us=rise,tau_us=tau,
                                  injected_uA=max(0.,normal-x)*g*1.e6))
            mn=lambda key:min(row[key] for row in v)
            mx=lambda key:max(row[key] for row in v)
            d=dict(kind=kind,RMR_k=t,Rpull=ra,Rseries=rs,Rreturn=rd,VDD=x,gND_mV=delta*1.e3,
                   MR_pF=pf,leak_uA=iu)
            for key in v[0]:
                d[key]=(mn if key=='mr_hi_V' else mx)(key)
            # Rating at VOL. Below 1.3 V a documented TPS3710-Q1 low
            # assumes <=15uA at 0.2V and the specified supply rise.
            limit=(5000. if x>=2.7 else 15. if x>=1.4 else 0.)if ra else (
                 5000. if x>=5 else 3000. if x>=1.8 else 400. if x>=1.3 else 15.)
            if x<(2.7 if ra else 1.3):
                rating='POR'
                demand=(d['load_uA']if ra else (x-.20+delta)*1e3/t+iu)
            else:
                rating='operating'if x>=(2.7 if ra else 1.8)else 'sink'
                demand=d['load_uA']
            d.update(section=rating,VOL_limit_uA=limit,boundary_uA=demand,
                     sink_spare_uA=limit-demand,initial_spare_uA=limit-d['initial_uA'],
                     low_spare_mV=1000.*(.30-d['mr_lo_V']),high_spare_mV=1000.*(d['mr_hi_V']-1.40),
                     hi_missed=mn('high_settle_us')<0.,lo_missed=d['mr_lo_V']>=.30)
            rows.append(d)
    return rows

def energy():
    rows=[]
    from circuit import F1,delay
    lo,hi=delay(.270,.020,25.)
    for kind,r_on,rf,rb in [('tap',0.,0.,0.),('either',0.,0.,0.),('hv',1130.,1000.,1050.),('hv2',1500.,2000.,2000.)]:
        for x,cap,ct,top,run,vdelta in product((1.7,2.5,4.65,5.1),(.035,.156),(300.,600.,1800.),
                                           (12700.,16000.),(0,1),(.020,.080)):
            # Peak resistive demand into each receiver state. The separate
            # 1.25% pull network and 0.50% divider bounds use low R.
            leg=x/(4530*.9875+(53600*.9875+top*.995 if run else 0.))
            sense=x/12054.+1.5e-6
            first=(7.+1.0)*1e-6
            count=2 if kind=='either' else 1
            second=((2.6 if rf else 13.)+1.0)*1e-6*count
            sec=0. if not rf else max(0.,x+vdelta)/(.9875*(r_on+rf+rb if run else r_on))
            primary=(x+vdelta)/45000. if not run or rf else (.70 if count==2 else .40)*1e-6
            base=leg+sense+first
            extra=second+sec+primary
            # Upper bound at each selected X. Keep a full power-on delay
            # for both ICs in series although their supplies rise together.
            startup=150. if not rf else 2000.
            release=150. if not rf else 40.
            tau=200.e3*100.e-6
            qualify=ct+hi+startup+release+50.+tau*log(1.7/.30)
            rows.append(dict(kind=kind,EN_bottom=top,VDD=x,Vdiff_mV=vdelta*1e3,
                    uF_each=cap,request='released'if run else 'asserted',POR_us=ct,
                    U1_SENSE_uA=sense*1e6,EN_uA=leg*1e6,IQ_both_uA=(first+second)*1e6,
                    MR_budget_uA=1e6*primary,external_pull_uA=1e6*sec,
                    U1_uA=base*1e6,increment_uA=extra*1e6,
                    total_both_uA=1e6*(base+extra),C_X_uF=(1+count)*cap+.00155,
                    add_X_uC=count*cap*x,full_X_bypass_uC=((1+count)*cap+.00155)*x,
                    extra_at_700us_mA=count*cap*x/.7,extra_at_100us_mA=count*cap*x/.100,
                    extra_at_15us_per_V_mA=count*cap*1000./15.,CT_min_us=lo,CT_max_us=hi,
                    added_delay_us=qualify,F1_ms=F1+qualify/1000.,reserve_ms=930.-F1-qualify/1000.))
    return rows

def off_clamp():
    # The IC input is replaced by a stiff voltage sink to challenge partial
    # power, beyond the specified operating bias. A forward-only path stops
    # conducting whenever the unforced circuit is lower.
    corners=[(j,p,e) for j,(p,e) in enumerate(devices(19100.,'selected43',43200.))if p[4]<19100.]
    rows=[]
    for series in (0.,10000.,22600.,53600.):
        for stop in (-.020,0.,.10,.20,.30):
            by=[]
            r=series*(1-(.005 if series==10000 else .0125))
            for a,b in product(G,G):
                ra=16000.*(1+.00235*a)+.05*a
                rb=3090.*(1+.0125*b)+.05*b
                eff=r*rb/(r+rb)
                shift=stop*rb/(r+rb)
                total=ra+eff
                for j,p,e in corners:
                    q=list(p);q[4]=total
                    k=list(e);k[2]-=shift/total
                    def value(v):
                        _,v0,_,_=dc(v,30.,q,k)
                        ic=((v0-shift)/total-stop/rb)*rb/(rb+r)
                        return v0,max(0.,ic)
                    A,i=value(6.)
                    B,j7=value(7.)
                    C,j8=value(8.)
                    v16,j16=value(16.)
                    v60,j60=value(60.)
                    ratio=(C-A)/2.
                    # A held short is also a check on the follower worst
                    # pressure, referred to the previous U123 command voltage.
                    pick=6.+(3.68-A)/ratio
                    off=6.+(3.53-A)/ratio
                    # No hypothetical additional reverse shunt. Only the three
                    # always-connected paths at X, with the highest R values.
                    pull=(1./(10000.*1.005+2000.*1.005+120.*1.05)
                           +1./((4530.+53600.)*1.0125+16000.*1.005))
                    by.append(dict(top=a,bottom=b,native=j,pick_V=pick,off_V=off,
                        V7=B,forced_floor_mV=(B-3.68)*1e3,off_guard_mV=(6.73210997951-off)*1.e3,
                        charge7_uA=j7*1e6,charge8_uA=j8*1e6,charge16_uA=j16*1e6,
                        charge60_uA=j60*1e6,prebias16_V=j16/pull,prebias60_V=j60/pull,
                        mW60=1.e3*r*j60*j60))
            entry=dict(series=series,Rmin=r,forced_V=stop,corners=len(by))
            for k in by[0]:
                if k in ('top','bottom','native'):continue
                v=(min if k in ('V7','forced_floor_mV','off_guard_mV')else max)(by,key=lambda q:q[k])
                entry[k]=v[k]
                entry[k+'_witness']=str((v['top'],v['bottom'],v['native']))
            rows.append(entry)
    return rows

