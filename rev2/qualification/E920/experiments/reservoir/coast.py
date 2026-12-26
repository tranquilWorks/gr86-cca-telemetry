"""Supplementary enabled-loss and delayed RCB comparison. Volt, ampere, us, uF."""
from itertools import product
import numpy as np
from score import retention,require

N=6
# Capacitor branches on P, X, 3V3_ISO_IN, Y (bulk, direct, R176),
# GPS side (R415), U152 EN. R162 top is X.
IDX=np.array([0,0,0,1,2,3,3,3,4,4,5])
K=len(IDX)

def matrix(caps,r,leg,enabled,h):
    # Exact linear RC map at each interval. A resistor-only network
    # eliminated via Schur complement, including R162 drawing from X.
    rx,ri,rw,rg,rt,rb=leg
    y=np.zeros((N,N))
    for a,b,z in ((0,1,rx),(1,2,ri),(2,3,rw),(3,4,rg),(1,5,rt)):
        if a==2 and not enabled:continue
        t=np.eye(N)[a]-np.eye(N)[b]
        y+=np.outer(t,t)/z
    y[5,5]+=1/rb
    S=np.eye(N)[IDX]
    g=np.diag(1./r)
    z=np.linalg.inv(y+S.T@g@S)
    T=z@S.T@g
    D=np.diag(1./np.sqrt(caps))
    R=g-g@S@T
    w,U=np.linalg.eigh(D@R@D)
    require(w[0]>-1.e-10,'RC eigenvalues')
    v=-w*h
    areas=np.array([h if abs(k)<1e-12 else h*np.expm1(k)/k for k in v])
    free=D@((U*np.exp(v))@U.T)@np.diag(np.sqrt(caps))
    withdraw=D@((U*areas)@U.T)@D@T.T
    require(abs(float((free@np.ones(K)).max())-1.)<.005,'free/passive')
    return T,z,free,withdraw

def solve(variant,base,esr,leak,cer,style='typ',dt=1.,cap175=None):
    # Simultaneous slow X/EN and SNS thresholds are deliberate stresses.
    if style=='typ':
        p=(13.2,128.,28.,6.65,.035)
        rx,ri,rw,rg=.04534,.168,.045,3.
    elif style=='large':
        p=(102.96,288.,68.64,14.,.156)
        rx,ri,rw,rg=.04534,.168,.045,3.70
    elif style=='fast':
        p=(13.2,128.,28.,6.65,.035)
        rx,ri,rw,rg=.029,.133,.008,3.
    else:raise ValueError(style)
    sns=(3.165359,3.55,3.950133)
    schedule=list(product(sns,(.56,.64),(.44,3.432),(.0,.10,.100001),
             ('abort','held','filled'),(.100,.050,.015),(0.,.010)))
    rows=[]
    grid=retention.grid()
    shift=np.searchsorted(grid[1],np.arange(0.,4200.,dt),side='right')
    gate=grid[3][shift]
    load_gain=1/(1+.004420*1.0125*grid[4][shift])
    for ct in (.44,3.432):
        these=[q for q in schedule if q[2]==ct]
        n=len(these)
        sn,ve,_,back,charge,ix,extra=(np.array(q) for q in zip(*these))
        rt,rb=4990.,1000.
        caps=np.array([*p,base,cer+.077,cer,cer,cer,ct])
        if cap175 is not None:
            caps[7]=cap175
        r=np.array([.014,.049,.010,.110,.03,esr+.014336,.01,.065,.12,.18,1.e-4])
        legs=rx,ri,rw,rg,rt,rb
        mats=[matrix(caps,r,legs,k,dt) for k in (False,True)]
        # Sudden removal at the latest 4.125 V delay corner. X was
        # supporting 730 mA on Y and 199 mA direct X consumption.
        yi=.730
        xi=.199
        x0=4.125+ri*yi
        y0=4.125-rw*yi
        p0=x0+rx*(yi+xi+x0/(rt+rb))
        g0=y0-.024106*rg
        init=np.array([p0,x0,4.125,y0,g0,x0*rb/(rt+rb)])[IDX]
        vc=np.broadcast_to(init,(n,K)).copy()
        until=np.full(n,np.inf)
        why=np.full(n,'none',dtype='<U8')
        off=np.full(n,np.inf)
        lowX=np.full(n,np.inf)
        lastY=np.full(n,5.)
        tail=np.full(n,5.)
        initialDisable=lastY.copy()
        firstY=lastY.copy()
        worst=lastY.copy()
        floor=lastY.copy()
        floorNoGain=lastY.copy()
        irev=np.zeros(n);irev_us=np.zeros(n)
        dose=np.zeros(n);qearly=np.zeros(n);qlate=np.zeros(n)
        max_neg=np.zeros(n)
        rearm=np.zeros(n)
        drift=np.zeros(n)
        loads=np.zeros((n,N))
        ready=np.full(n,False)
        for k,t in enumerate(np.arange(0.,4280.,dt)):
            # Optional reverse sink is located at P. Loads taper below
            # 2.5 V while upstream can no longer supply its nominal loads.
            ixlev=np.minimum(1.,np.maximum(0.,lowX)/2.5)
            loads[:,0]=np.where(back>.1,.1*np.clip((17.273-t)/dt,0.,1.),back)*ixlev
            loads[:,1]=(xi if t<100. else ix)*ixlev
            # 80 us U151 cutoff guard. A further 1.5 mA is booked
            # throughout charger activation. Pessimistically assign both
            # a new empty C409 charge and continued standing current.
            if t<80.:
                loads[:,3]=yi-.024106
                loads[:,4]=.024106
            else:
                loads[:,3]=leak+.0001+.00001+.000707+.00003+.0001+.000113+extra
                if t<150.:loads[:,3]+=.00117
                if t<600.:loads[:,3]+=.000159
                loads[:,4]=np.where(charge=='abort',.000010,.024106)
                amount=np.maximum(0.,np.minimum(.525-.024106,(27.72-(t-80.)*(.525-.024106))/dt))
                loads[:,4]+=np.where(charge=='filled',amount,0.)
            disabled=t>=off
            T,z,F,B=mats[True]
            volt=vc@T.T-loads@z.T
            following=vc@F.T-loads@B.T
            if np.any(disabled):
                T,z,F,B=mats[False]
                volt[disabled]=vc[disabled]@T.T-loads[disabled]@z.T
                following[disabled]=vc[disabled]@F.T-loads[disabled]@B.T
            up=volt[:,1];vin=volt[:,2];yy=volt[:,3];en=volt[:,5]
            lowX=up
            hit=(en<=ve)|(yy<=sn)|(vin<2.5)
            change=(until==np.inf)&hit
            why[change]=np.where((en<=ve)[change],'EN',np.where((yy<=sn)[change],'SNS','VBIAS'))
            until=np.where(change,t,until)
            until=np.where((~hit)&(t<until+5.),np.inf,until)
            # Fall deglitch and worst sampled interval before RCB.
            off=np.minimum(off,np.where((t>=until+5.),until+17.273,np.inf))
            mark=(t>=off)&(~ready)
            initialDisable[mark]=yy[mark]
            ready|=mark
            rearm=np.maximum(rearm,np.where((t>=until+2005.)&(why=='SNS')&(vin>=2.5),en,0.))
            if t==4200.:
                endpoint=yy.copy()
            if t>=4200.:
                tail=np.minimum(tail,yy)
                vc=following
                continue
            lastY=yy
            floor=np.minimum(floor,yy)
            if t<=80.:firstY=np.minimum(firstY,yy)
            floorNoGain=np.minimum(floorNoGain,yy-gate[k])
            worst=np.minimum(worst,(yy-gate[k])*load_gain[k])
            # Exact integrated switch charge over this timestep, paying
            # both Y and GPS currents and capacitor displacements.
            transfer=(following[:,5:10]-vc[:,5:10])@caps[5:10]+(loads[:,3]+loads[:,4])*dt
            # The total current of a disconnected downstream subnet is zero.
            drift=np.maximum(drift,np.where(disabled,abs(transfer),0.))
            neg=np.where(disabled,0.,np.maximum(0.,-transfer))
            irev=np.maximum(irev,neg/dt)
            irev_us+=np.where(neg>1.e-8,dt,0.)
            dose+=neg
            qearly+=np.where(t<=until,neg,0.)
            qlate+=np.where(t>until,neg,0.)
            max_neg=np.minimum(max_neg,np.where(disabled,0.,(vin-yy)/rw))
            vc=following
        require(np.max(drift)<2e-6,'disconnected KCL')
        if cap175 is not None:
            # Explicit left-limit voltage at the end of the last interval.
            readings=[vc@mats[mode][0].T-loads@mats[mode][1].T for mode in (False,True)]
            final=np.where(disabled,readings[0][:,3],readings[1][:,3])
        for i,row in enumerate(these):
            def clock(v):return v if np.isfinite(v) and v<=4200 else ''
            rows.append(dict(variant=variant,network=style,dt_us=dt,cap_uF=base,esr_mOhm=1e3*esr,
                leakage_mA=1e3*leak,local_uF=cer,SNS_V=sn[i],EN_V=ve[i],C168_uF=ct,
                reverse_sink_mA=1e3*min(.1,back[i]),P_sink_window_us=(17.273 if back[i]>.1 else 4280. if back[i]>0 else 0.),GPS=charge[i],X_mA=1e3*ix[i],extra_mA=1e3*extra[i],
                Y0_V=y0,trigger=why[i],trip_us=clock(until[i]),opening_us=clock(off[i]),
                Yoff_V=initialDisable[i] if ready[i] else '',Y80min_V=firstY[i],Ymin_V=floor[i],Y4200_V=lastY[i],Ytail4280_V=tail[i],
                room_mV=1000.*(floor[i]-2.738),gate_room_mV=1000.*worst[i],
                peak_reverse_A=-max_neg[i],avg_reverse_A=irev[i],reverse_us=irev_us[i],dose_uC=dose[i],
                pre_deglitch_uC=qearly[i],post_deglitch_uC=qlate[i],KCL_pC=drift[i]*1e6,
                possible_new_EN_V=rearm[i],ambiguous=bool(rearm[i]>=.650),hold='HOLD'))
            if cap175 is not None:
                rows[-1].update(C175_uF=cap175,Y4200_exact_V=endpoint[i],
                                Y4280_left_V=final[i],floor_incl4200_V=min(floor[i],endpoint[i]),
                                floor_incl4280_V=min(floor[i],tail[i],final[i]))
    return rows

def held_age():
    # Three and four substitutions. Preserve the single-site C175 model
    # at the three-site point. Carry short and persistent sink controls.
    from paired import endpoints
    for mode,old,new in endpoints():
        if mode not in ('life','loss'):continue
        for bits in (7,15):
            c175=new if bits==15 else old
            for esr in (.04,.08):
                yield from solve(mode+'_'+str(bits),210.56,esr,.0047,new,'fast',1.,c175)

def tests():
    for name,base,r,l,cer in [
        ('initial',376.,.08,.00047,7.70),('qualified',210.56,.08,.00047,7.70),
        ('hot',210.56,.04,.0047,7.70),('cool',210.56,.04,.0047,9.87),
        ('10u',210.56,.04,.0047,12.71),('aged',210.56,.2,.0094,7.70),
        ('dual',421.12,.025,.0094,7.70),('dual-upper',1466.4,.025,.0094,7.70),
        ('mixed',421.12,.025,.0188,12.71)]:
        yield from solve(name,base,r,l,cer)
        if name in ('qualified','hot','cool','10u','dual'):
            for net in ('large','fast'):
                yield from solve(name,base,r,l,cer,net)
        if name in ('qualified','hot','dual'):
            yield from solve(name,base,r,l,cer,dt=.25)


def fine_age():
    # Resolve the near-2.738 V result without assuming the sampled
    # isolation instant with 1 us steps is conservative.
    from paired import endpoints
    mode,old,new=next(endpoints())
    require(mode=='life','age point')
    for bits in (7,15):
        c175=new if bits==15 else old
        yield from solve(mode+'_'+str(bits),210.56,.040,.0047,new,'fast',.25,c175)
