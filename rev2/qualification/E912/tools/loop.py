"""Independent frequency-domain challenge of the U1401 load-step surrogate and turn-on sensitivities.

The PI transfer, delay and minimum ramp times are engineering assumptions.
These are not a vendor macro-model, measured loop response or source-current waiver.
"""
from itertools import product
import json
import math
import os
from concurrent.futures import ThreadPoolExecutor
import excitation
import numpy as np
from results import HOME,require,table,output,read
from excitation import check
check()
folder=HOME/'checks/sensors'
paths=json.loads((folder/'paths.json').read_text())
# Retain the initial grid. Locate the mathematical crossing even for
# deliberately impossible controllers beyond fs. Extrapolations never pass.
hz=np.r_[np.geomspace(1,2.1e6,1801),np.geomspace(2.1e6,2.1e8,601)[1:]]
s=1j*2*math.pi*hz

def load(f,k,ti,rt,p,ext,ef,rb,b):
    def branch(c,r):
        return 1/(r+1/(s*c*1e-6))
    local=branch(47*ti,rt+b['C1404.1'])
    local+=branch(47*ti,rt+b['C1405.1'])
    for ref,c in (('C1406.1',2.2),('C1407.1',4.7)):
        local+=branch(c*f,b[ref])
    local+=branch(.1*f,0)
    if ef:
        port=branch(4.7*k,0)+branch(100*p,rb+b["C507.1"])
        if ext:port+=branch(ext,b["J704.1"])
        ef_out=branch(30.01*k,0)+1/(.0207+b['R507.1']+1/port)
        local+=1/(ef+b["U501.1"]+1/ef_out)
    return local

def at_cross(x,y,threshold):
    locations=np.flatnonzero((x[1:]<=threshold)&(x[:-1]>threshold))
    for i in locations:
        t=float((threshold-x[i])/(x[i+1]-x[i]))
        yield float(y[i]+(y[i+1]-y[i])*t),float(hz[i]*(hz[i+1]/hz[i])**t)

def study(ff_set=(.2,1.,1.47),fixed=False):
    for corner,hot,f,k,t,p,x,ef,ff in product((0,1),(True,False),(.20,1.47),(.20,1.47),(.512,1.716),
                            (.64,1.44),(0,100),(0,.001,.25),ff_set):
        if ef==0 and (k!=.2 or p!=.64 or x):continue
        te,rb=((.020,.012),(.210,.096))[corner]
        b=paths["copper"][str(hot)]
        y=load(f,k,t,te,p,x,ef,rb,b)
        upper=5350/(1+s*5350*ff*1e-6)
        y+=1/(upper+1014.3)
        fb=(5350+1014.3)/(upper+1014.3)
        c=(100.9 if fixed else 6.9*f+94*t)*1e-6
        for f0,damping in product((2500,8000,15000,40000),(.5,1.)):
            w=2*math.pi*f0
            loop=(w*w*c/s+2*damping*w*c)/(1+s/(5*w))*fb/y
            db=20*np.log10(abs(loop))
            phi=np.unwrap(np.angle(loop))*180/math.pi
            # No added delay, then half and one full period at the 2.1 MHz minimum.
            for cycles in (0,.5,1.):
                phase=phi-360*cycles*hz/2.1e6
                zeros=list(at_cross(db,phase,0))
                require(zeros,"no unity crossing")
                pm,xc=min(zeros)
                ph=list(at_cross(phase,db,-180))
                gm=-max(m for m,_ in ph) if ph else None
                margin=180+pm
                yield dict(cold_copper=not hot,reg=f,port=k,TCJ=t,TCJ_esr=te,SVT=p,SVT_esr=rb,ext_uF=x,
                    U501_ohm=ef,fixed_gain=fixed,control_bank_uF=c*1e6,C1409_uF=ff,controller_Hz=f0,zeta=damping,delay_cycles=cycles,
                    out_of_band=xc>1.05e6,descending_crossings=len(zeros),worst_cross_Hz=xc,phase_margin_deg=margin,gain_margin_dB=gm,
                    half_period_test=cycles==.5,meets_45deg_6dB=margin>=45 and (gm is None or gm>=6) and xc<=210000,
                    negative_margin=margin<=0 or (gm is not None and gm<=0))

def transient():
    # If FB tracks a rising command, v_out = v_fb + voltage across the Rtop / Cff parallel network.
    # That voltage is a first-order response to v_fb*Rtop/Rbottom, tau = Rtop*Cff.
    # Integrate the initial ramp analytically. The residual exponential must settle before trim.
    cases=[]
    for fb,cf,tf,ff,us_per_ref,vi,eta,other in product((.792,.808),(.20,1.1*1.15*1.02),(.512,1.716),
              (.20,1.,1.47),(25,50,100,400,850,1600),(4.65,5.1),(.70,.80),(.05,.20,.5)):
        tau=5350*ff*1e-6
        T=us_per_ref*1e-6
        add=5350/1014.3
        final=(1+add)*fb
        rem=fb*add*tau/T*(-math.expm1(-T/tau))
        at=final-rem
        slope=fb/T*(1+add*(-math.expm1(-T/tau)))
        c=(7.*cf+94*tf)*1e-6
        # Just before the end of the reference ramp and afterwards. Peak power can occur mid-exponential.
        v_mid=max(at,final*.5)
        p=max(at*(slope*c+fb/1014.3),v_mid*((final-v_mid)/tau*c+fb/1014.3))
        ib=p/(vi*eta)+.005
        # Slope, reference, demand and efficiency are imposed. Test current
        # clipping on the input side separately. The data sheet quotes a
        # typical limit only and does not promise this feedback trajectory.
        limited=min(ib,1.)
        demand=limited+other+.010
        min_time=c*final**2/(2*vi*eta*max(1e-6,.930-.010-other-.005))
        times=[T+tau*max(0,math.log(rem/q)) for q in (.1,.005,.00025)]
        cases.append(dict(fb=fb,ceramic=cf,TCJ=tf,Cff_uF=ff,ref_us=us_per_ref,rail_V=vi,eta=eta,other_A=other,
              tau_ms=tau*1e3,initial_port_V=at,peak_ramp_A=c*slope,peak_input_A=ib,
              time_100mV_ms=1e3*times[0],time_5mV_ms=1e3*times[1],time_250uV_ms=1e3*times[2],
              projected_load_A=ib+other+.010,accept_load=ib+other+.010<=.930,one_A_limit_guard=.93-1.-other-.010,
              at_typical_clip_A=demand,clip_engaged=ib>1.,allowable_input_A=.930-other-.010,
              energy_floor_ms=1e3*min_time,clip_still_over=demand>.93))
    table(folder/"soft-start.csv",cases)
    require(any(r["accept_load"] for r in cases) and any(not r["accept_load"] for r in cases),"ramp coverage")
    for other in (.05,.20,.50):
        for T in (25,50,100,400,850,1600):
            a=[r for r in cases if r["ref_us"]==T and r["other_A"]==other]
            print("Ramp",other,T,round(max(r["projected_load_A"] for r in a),5),sum(not r["accept_load"] for r in a))
    return cases

def magnetic():
    cases=[]
    for L,vi,vo,load,fs,eta in product((1.05,1.2,1.5,1.8),(4.65,4.9,5.1),(4.90,5.10),(.078,.127,.250,1.),(2.1,2.7),(.70,.8)):
        boost=vi<vo
        duty=1-vi/vo if boost else vo/vi
        ripple=duty*(vi if boost else vi-vo)/(L*fs)
        # Also bracket 50% buck-boost mode alternation. No claim of an exact waveform near unity.
        large=max(ripple,max(vi,vo)*.5/(fs*L))
        avg=max(load*vo/(vi*eta),load)
        peak=avg+large/2
        rms=math.hypot(avg,large/math.sqrt(12))
        rhp=vi**2*eta/(2*math.pi*L*1e-6*vo*load)
        cases.append(dict(L_uH=L,in_V=vi,out_V=vo,A=load,MHz=fs,eff=eta,ideal_A_pp=ripple,
              guard_A_pp=large,peak_A=peak,rms_A=rms,sat10_spare_A=4.1-peak,rms_spare_A=6.7-rms,
              copper_loss_hot_W=.0158*1.40*rms*rms,RHP_zero_Hz=rhp if boost else None,
              above_400k=not boost or rhp>400000))
    table(folder/"magnetic.csv",cases)
    require(all(r["sat10_spare_A"]>0 and r["rms_spare_A"]>0 and r["above_400k"] for r in cases if r['A']<=.127),"L1401 applied")
    return cases

if __name__=="__main__":
    rows=list(study())
    table(folder/"loop.csv",rows)
    summary=[]
    for f,c in product((2500,8000,15000,40000),(0,.5,1.)):
        a=[r for r in rows if r["controller_Hz"]==f and r["delay_cycles"]==c]
        summary.append(dict(controller_Hz=f,delay_cycles=c,cases=len(a),
              min_phase_deg=min(r['phase_margin_deg'] for r in a),
              min_dB=min((r['gain_margin_dB'] for r in a if r['gain_margin_dB'] is not None),default=None),
              max_cross_Hz=max(r['worst_cross_Hz'] for r in a),
              failed_guard=sum(not r["meets_45deg_6dB"] for r in a),nonpositive=sum(r['negative_margin'] for r in a)))
    table(folder/"loop-summary.csv",summary)
    ramps=transient()
    mags=magnetic()
    print("HOLD. Delayed controller sensitivity",len(rows),"below guard",sum(x["failed_guard"] for x in summary),
          "with nonpositive margin",sum(x["nonpositive"] for x in summary))
    print("Turn-on",len(ramps),"over current",sum(not r['accept_load'] for r in ramps),
          "max settle ms",max(r["time_250uV_ms"] for r in ramps),len(mags),"inductor cases")
