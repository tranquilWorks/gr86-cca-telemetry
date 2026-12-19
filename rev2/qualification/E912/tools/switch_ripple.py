"""Check input-switch and digital-converter stress caused by U151 PWM input current.

This linear perturbation model leaves the upstream switch voltage fixed,
retains L121 and both reservoir branches and forces a prescribed current
waveform. Peak voltage, charge and ripple are separate measurements.
No closed-loop or EMI prediction is implied.
"""
from itertools import product
import numpy as np
from split_pair import (complete,layouts,p,nets,work,require,pack,read,table,output,HOME,board)

# Exact piecewise-linear current. Units are ohm, uH, uF, us.
def circuit(key,r,l,profile,pair,other,can_r,can_l,can_c,coil):
    R,L=complete(key,r,l,profile)
    R=R*.001
    L=L*.001
    m=layouts[profile]
    C=np.array([pair/2,pair/2,22*other,10*other,10*other,10*other,.1*m[1],22*m[1],.22*m[1],m[0],2*can_c])
    Rc=R[:11,:11].copy()
    Lc=L[:11,:11].copy()
    Rc[10,10]+=can_r*.5
    Lc[10,10]+=can_l*.0005
    # P,A,B,O,X,G,S,T,Y=U152.9. Z=U154.4 W=U152.1. Zeros at P are intentional.
    Rp=np.vstack((np.zeros(17),R[10:]))
    Lp=np.vstack((np.zeros(17),L[10:]))
    # Each row is a current loop through the upstream winding.
    return C,Rc+.15,Lc+coil,R[:11,13]+.15,L[:11,13]+coil,Rp+.15,Lp+coil

def modes(net):
    C,R,L,b,f,P,Q=net
    eye=np.eye(11)
    A=np.block([[-np.linalg.solve(L,R),-np.linalg.inv(L)],[np.diag(1/C),0*eye]])
    B=-np.vstack((np.linalg.solve(L,np.column_stack((b,f))),np.zeros((11,2))))
    eig,V=np.linalg.eig(A)
    require(max(eig.real)<0 and np.linalg.cond(V)<1.e6,"passive modes")
    # Output is node voltage (including L*di/dt) then all capacitor currents.
    H=np.vstack((-P[:,:11]@V[:11]-Q[:,:11]@(V[:11]*eig),V[:11]))
    J=np.vstack((-np.column_stack((P[:,13],Q[:,13]))-Q[:,:11]@B[:11],np.zeros((11,2))))
    return eig,np.linalg.solve(V,B),H,J

def linear(vi,current,dc,L,f,edge):
    duty=(dc+.191*current)/(vi-.10*current)
    delta=(vi-dc-.291*current)*duty/(L*1e-6*f)
    t=1.e6/f
    on=t*duty
    a=current-delta/2
    b=current+delta/2
    e=edge*.001
    u=duty*current
    spans=[(e,-u,a/e),(on-e,a-u,(b-a)/(on-e)),(e,b-u,-b/e),(t-on-e,-u,0.)]
    require(a>0 and min(t0 for t0,x,s in spans)>0 and
        abs(sum(t0*(x+s*t0/2) for t0,x,s in spans))<1.e-12,"charge")
    return duty,delta,t,spans

def evaluate(model,drive,step=.00125):
    eig,B,H,J=model
    duty,delta,period,intervals=drive
    def portion(x,span,t):
        _,u,s=span
        k=eig[:,None]
        w=np.expm1(k*t)
        base=(B[:,0]*u+B[:,1]*s)[:,None]
        return x[:,None]*(1+w)+base*w/k+B[:,:1]*s*(w-k*t)/(k*k)
    z=np.zeros(22,complex)
    for span in intervals:
        z=portion(z,span,span[0])[:,0]
    x=initial=z/(-np.expm1(eig*period))
    peak=np.full(22,-1.e8)
    low=-peak.copy()
    dc=np.zeros(22)
    power=dc.copy()
    upper=0.
    area=0.
    maximum=0.
    minimum=0.
    # Resolve both limits at each change of slope. No finite FFT can
    # represent an instantaneous change of L*di/dt at that boundary.
    for index,span in enumerate(intervals):
        duration,u,s=span
        t=np.linspace(0.,duration,max(17,int(np.ceil(duration/step))+1))
        y=portion(x,span,t)
        x=y[:,-1]
        out=(H@y).real+J@np.vstack((u+s*t,np.full_like(t,s)))
        dc+=np.trapezoid(out,t,axis=1)
        power+=np.trapezoid(out**2,t,axis=1)
        peak=np.maximum(peak,out.max(axis=1))
        low=np.minimum(low,out.min(axis=1))
        # Bound the AC volt-seconds at X over any contiguous window,
        # including one spanning the phase origin or multiple cycles.
        cumulative=area+np.r_[0.,np.cumsum(out[4,1:]+out[4,:-1])*t[1]*.5]
        maximum=max(maximum,cumulative.max())
        minimum=min(minimum,cumulative.min())
        area=cumulative[-1]
        if index==1:upper=area
    require(max(abs(x-initial))<1.e-7 and max(abs(dc/period))<.001,"steady state")
    return low,peak,np.sqrt(power/period),upper/(duty*period),maximum-minimum

def frequency(net,drive,n=256):
    # Independent solution. Complex KVL of the eleven loops without integrating
    # the state model. The second derivative of the drive is a train of
    # impulses at the four breakpoints, so Fourier coefficients are exact.
    C,R,L,b,f,P,Q=net
    _,_,period,intervals=drive
    s=2j*np.pi*np.arange(1,n+1)/period
    jumps=np.array([span[2]-intervals[i-1][2] for i,span in enumerate(intervals)])
    time=np.cumsum([0.]+[span[0] for span in intervals[:-1]])
    amplitude=(np.exp(-s[:,None]*time)@jumps)/(period*s**2)
    w=s[:,None,None]
    z=R+w*L+np.eye(11)/(w*C)
    flow=np.linalg.solve(z,-b[:,None]-w*f[:,None])
    v=-P[:,13:14]-w*Q[:,13:14]-(P[:,:11]+w*Q[:,:11])@flow
    signal=amplitude[:,None]*np.concatenate((v,flow),axis=1)[:,:,0]
    return np.sqrt(2.*np.sum(abs(signal)**2,axis=0))

def combinations():
    for (k,r,l,pf),(pair,other,leg) in product((("cold",1.,.5,"fast"),("typ",3.,1.,"nom"),
                 ("highL",8.,3.,"dry"),("highQ",1.,.5,"fast"),("hot",5.,2.,"slow"),("highQ",1.,.5,"reactive"),("highL",8.,3.,"quiet")),
                 ((13.2,.35,.04),(39.6,.6,.12),(102.96,1.1,.12))):
        yield (k,r,l,pf,pair,other,leg,15.,100.,4.8)

def screens():
    for args in combinations():
        net=circuit(*args)
        model=modes(net)
        key,_,_,name,pair,other,loss,can_l,can_c,coil=args
        for f,V,edge,dc in product((360000,400000,440000),(4.55,5.10),(2,5,10,20,35,50,100),(3.29329,3.40690)):
            drive=linear(V,.655,dc,4.352,f,edge)
            duty,pp,period,_=drive
            low,high,rms,change,span=evaluate(model,drive)
            compare=frequency(net,drive,256)
            yield dict(key=key,dc=dc,profile=name,C=pair,other=other,R_can=loss,L_can=can_l,C_can=can_c,
                  coil=coil,f=f,V=V,edge=edge,duty=duty,ripple_A=pp,
                  **{p+k:a[i] for i,p in enumerate("PABOXGSTYZW") for k,a in (("min",low),("max",high))},
                  X_avg=change,X_Vus=span,X_over_1us=span/1.,period_us=period,ac_error=max(abs(compare[11:]-rms[11:])),
                  **{p:rms[11+i] for i,p in enumerate(("C127","C128","C1401","C401","C1402","C1408","C161","C151","C152","C162","both_cans"))})

def challenge(rows):
    def refine(row):
        k,f,V,edge,dc=(row[t] for t in ("key","f","V","edge","dc"))
        args,=[a for a in combinations()if a[0]==k and a[4]==row["C"] and a[3]==row["profile"]]
        net=circuit(*args)
        model=modes(net)
        drive=linear(V,.655,dc,4.352,f,edge)
        low,high,rms,delta,span=evaluate(model,drive,.0003125)
        # Include the sharpest edges. A truncated frequency solution
        # understates RMS if its highest harmonics are missing.
        coarse=frequency(net,drive,256)
        fine=frequency(net,drive,8192)
        return dict(key=k,profile=row["profile"],C=row["C"],dc=dc,f=f,V=V,edge=edge,
            low_diff_mV=1000*max(abs(row[z+"min"]-low[i])for i,z in enumerate("PABOXGSTYZW")),
            high_diff_mV=1000*max(abs(row[z+"max"]-high[i])for i,z in enumerate("PABOXGSTYZW")),
            area_diff_nVs=1000*abs(row["X_Vus"]-span),charge_diff_mV=1000*abs(row["X_avg"]-delta),
            old_rms_diff_mA=1000*max(abs(coarse[11:]-rms[11:])),rms_diff_mA=1000*max(abs(fine[11:]-rms[11:])),
            old_rms_diff_mV=1000*max(abs(coarse[:11]-rms[:11])),rms_diff_mV=1000*max(abs(fine[:11]-rms[:11])),
            X_min=low[4],X_max=high[4],Y_min=low[8],Y_max=high[8],Z_min=low[9],Z_max=high[9])
    groups=sorted(set((r["key"],r["profile"]) for r in rows))
    for k,pf in groups:
        q=[r for r in rows if r["key"]==k and r["profile"]==pf]
        seen=set()
        for column in ("Xmin","Xmax","Ymin","Ymax","Zmin","Zmax","Wmin","Wmax","Pmin","Pmax","Gmin","Gmax","X_Vus","C152","ac_error"):
            r=max(q,key=lambda t:abs(t[column]))
            point=(r["C"],r["f"],r["V"],r["edge"],r["dc"])
            if point not in seen:
                yield refine(r)
                seen.add(point)

def bypass():
    # Measure actual pad polygon separations, not component centres.
    import json
    import shapely as sh
    geom=json.loads((board/"evidence/board.json").read_text())
    pads={r["ref"]+"."+r["num"]:sh.Polygon(r["poly"][0]) for r in geom["p"]
          if r["ref"] in ("C151","C152","C161","U151","U152","U154")}
    require(nets["U151"]["7"]=="3V3_VCC_INTERNAL" and
            all(nets["U151"][i]=="3V3_VIN" for i in ("12","13")) and
            all(nets["U151"][i]=="GND" for i in ("15","16")),"pin map")
    result={}
    for start,ends in {"C151.1":"U151.12 U151.13","C152.1":"U151.12 U151.13",
                  "C152.2":"U151.15 U151.16","C161.1":"U154.4 U152.1 U152.2 U152.3",
                  "C161.2":"U152.5 U154.1"}.items():
        for stop in ends.split():
            d=pads[start].distance(pads[stop])
            result[start+" to "+stop]=d
            require(.20<d<(1. if start.startswith("C152") or stop=="U154.4" else 3.4),"bypass placement")
    require(22*.20<4.7<22*.35,"minimum effective input capacitance")
    return result


def links():
    # Stress at both ends of the fitted Kelvin window. The 130 K TCR
    # excursion and *two* separate load-life-sized changes are a screen,
    # not a service-life extrapolation. Extend the upper corner for joints.
    items=[]
    for ref,base,low,high,joint in (("R128",20.,18.,23.,1.15),("R151",150.,142.,159.,1.5)):
        delta=base*(.01+130*75.e-6)+2*(.01*base+.5)
        require(low<=base-delta<base+delta+joint<=high,"link range")
        for ambient,I in product((60,70,85,105,125,150),(.633,.713,.840,.930,.990,1.)):
            power=.25*min(1.,(170-ambient)/100.)
            diss=I*I*high*.001
            ok=power>diss
            if ambient<=105:require(ok,"WSL derating")
            items.append(dict(ref=ref,base_mOhm=base,delta_mOhm=delta,joint_mOhm=joint,
               Kelvin_min_mOhm=low,Kelvin_max_mOhm=high,ambient_C=ambient,I_A=I,
               loss_W=diss,allowance_W=power,valid=ok,max_rms_A=np.sqrt(1000*power/high)))
    require(any(not t["valid"] for t in items if t["ambient_C"]==125),"hot control")
    table("checks/power/links.csv",items)


if __name__=="__main__":
    links()
    clear=bypass()
    rows=list(screens())
    chk=list(challenge(rows))
    table("checks/regulator/PWM.csv",rows)
    table("checks/regulator/harmonics.csv",chk)
    require(len(rows)==1764 and len(chk)>=42 and
        {t["f"] for t in rows}=={360000,400000,440000} and
        len({(t["key"],t["profile"],t["C"],t["dc"],t["V"],t["f"],t["edge"]) for t in rows})==1764,"clock matrix")
    maximum={s:max(t[s] for t in chk)for s in list(chk[0])[7:15]}
    require(set(maximum)=={"low_diff_mV","high_diff_mV","area_diff_nVs","charge_diff_mV",
            "old_rms_diff_mA","rms_diff_mA","old_rms_diff_mV","rms_diff_mV"},"independent readout")
    require(maximum["rms_diff_mV"]<.5 and maximum["rms_diff_mA"]<.01 and
           maximum["low_diff_mV"]<.1 and maximum["high_diff_mV"]<.1 and
           maximum["area_diff_nVs"]<.005 and maximum["charge_diff_mV"]<.005 and
           maximum["old_rms_diff_mV"]>10,"step or harmonic comparison")
    low={k:min(t[k+"min"] for t in rows) for k in "PABOXGSTYZW"}
    high={k:max(t[k+"max"] for t in rows) for k in low}
    rms={s:max(t[s] for t in rows)for s in list(rows[0])[-11:]}
    span=max(t["X_Vus"] for t in rows)
    require(4.55+low["X"]>3.5 and 5.1+high["X"]<36 and
            5.10+max(high[z] for z in "YZW")<5.70 and span<.040,"switch input ripple")
    # Span over an arbitrary integer or non-integer number of periods
    # against an independent 25 us mean. Do not use this as a peak limit.
    require(5.10+span/25.<5.13,"extended converter input sensitivity")
    combined=__import__("json").loads((HOME/"checks/regulator/split-summary.json").read_text())
    req=combined["operating"]
    require(4.53<=req["loZ"] and req["hiW"]<=5.67 and
            req["R151_mW"]<162.5 and req["R128_mW"]<162.5,"terminal and power limits")
    output("checks/regulator/PWM.json",dict(cases=len(rows),refined=len(chk),cap_rms_A=rms,
        maximum_difference=maximum,spacing_mm=clear,perturbation_min_V=low,perturbation_max_V=high,
        X_integral_Vus=span,mean_window_us=25,X_mean_delta_mV=1000*span/25,dc_bias_U151_min_uF=7.7,
        nominal_bypass_nF=220,absolute_rail_source="split-summary.json, synchronous transient model",
        qualification="HOLD for installed impedance, local temperature, pulse life, ringing and loop measurements"))
    print("PWM",len(rows),len(chk),span,maximum)
