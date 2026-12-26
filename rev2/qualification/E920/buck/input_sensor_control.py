"""E912 regulator surrogate, adapted for the issued U1401 physical network.

The selectable PI gain, damping, delay and proportional bandwidth are
engineering assumptions. Neither the IC poles nor the current-limit
behavior are specified by this exercise. See the adjacent replay notes.
"""
from itertools import product
import math,os,re,subprocess,tempfile
from pathlib import Path
import numpy as np
from inlet import require

hz=np.r_[np.geomspace(1,2.1e6,1801),np.geomspace(2.1e6,2.1e8,601)[1:]]
s=1j*2*math.pi*hz

def load(f,k,ti,rt,p,ext,ef,rb,b,pads=False):
    def branch(c,r):
        return 1/(r+1/(s*c*1e-6))
    local=branch(47*ti,rt+b['C1404.1'])
    local+=branch(47*ti,rt+b['C1405.1'])
    for ref,c in (('C1406.1',2.2),('C1407.1',4.7)):
        local+=branch(c*f,b[ref])
    local+=branch(.47*f,0)
    if ef:
        port=branch(4.7*k,0)+branch(100*p,rb+b["C507.1"])
        if pads:port+=sum(branch(k,b[ref+".1"]+.003) for ref in ("C534","C535","C536","C537"))
        if ext:port+=branch(ext,b["J704.1"])
        ef_out=branch(10.01*k,0)+1/(.0207+b['R507.1']+1/port)
        local+=1/(ef+b["U501.1"]+1/ef_out)
    return local


def at_cross(x,y,threshold):
    locations=np.flatnonzero((x[1:]<=threshold)&(x[:-1]>threshold))
    for i in locations:
        t=float((threshold-x[i])/(x[i+1]-x[i]))
        yield float(y[i]+(y[i+1]-y[i])*t),float(hz[i]*(hz[i+1]/hz[i])**t)


def study(paths,ff_set,fixed=False,pads=False,bottom=1014.3):
    for corner,hot,f,k,t,p,x,ef,ff in product((0,1),(True,False),(.20,1.47),(.20,1.47),(.512,1.716),
                            (.64,1.44),(0,100),(0,.001,.25),ff_set):
        if ef==0 and (k!=.2 or p!=.64 or x):continue
        te,rb=((.020,.012),(.210,.096))[corner]
        b=paths[hot]
        y=load(f,k,t,te,p,x,ef,rb,b,pads)
        upper=5350/(1+s*5350*ff*1e-6)
        y+=1/(upper+bottom)
        fb=(5350+bottom)/(upper+bottom)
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


def fb(signs,ppm,dK,age=True,pcb_nA=0,IR_Mohm=None,trim_R=14.3,
       ntests=1,extra=0.,trace_R=0.,upper_ppm=2,initial=.001):
    a,b,c,d,e,l=signs
    # Track both PTFR absolute terms. RT drift is a separate installed bound.
    top=4990*(1+a*(.0001+upper_ppm*1.e-6*dK+.0005*age))
    series=360*(1+b*(.001+10e-6*dK+age*(.001+.01/360)))
    bottom=1000*(1+c*(.0001+2e-6*dK+age*.0005))
    trim=trim_R*(1+d*(initial+ppm*1e-6*dK+age*ntests*(.005+.05/trim_R)))+d*extra+trace_R
    vf=.8*(1+.01*e)
    leak=(100+pcb_nA)*1e-9*l
    i=vf/(bottom+trim)+leak
    # Parallel IR of C1409 is one-sided. Sweep clean, post-stress and
    # leakage controls. Use 40 Mohm below 50 ohm-F / 1.1 uF.
    rt=1/(1/(top+series)+(1.e-6/IR_Mohm if IR_Mohm else 0))
    v=vf+rt*i
    return dict(R1401=top,R1402=series,R1403=bottom,R1404=trim,FB_V=vf,bias_nA=leak*1e9,reg_V=v,
       top_mW=top*i*i*1000,series_mW=series*i*i*1000,bot_mW=bottom*(i-leak)**2*1000,
       trim_mW=trim*(i-leak)**2*1000,C1409_IR_Mohm=IR_Mohm,IR_loss_mV=(top+series-rt)*i*1e3,
       C1409_zero_Hz=1/(2*math.pi*rt*1e-6),
       C1409_pole_Hz=(1/(bottom+trim)+1/rt)/(2*math.pi*1e-6))


def stage(args,trim=14.3,internal=.00055,wiring=None):
    require(len(args) in (17,19),"stage inputs")
    f,k,p,ext,efuse,freq,zeta,rb,step,sign,hot,slew,feed,tf,te,res,limits=args[:17]
    v=limits[0 if sign<0 else 1]
    b=res[hot]
    # Include R521/R522 and R1218 even at no connector load. 0.55 mA
    # retains the older 0.38 + 0.053 mA bound on a fitted 20 k / 499 Ω divider.
    # See the launch study for the 0 and 300 µA lighter cases.
    # Repeat with the rated C507 leakage in addition and 2 mA on
    # SENSOR_REG for U501, UVLO/OVP/SHDN dividers and local leakage.
    supply=.002 if internal>.00055 else 0.
    before,after=(internal,.075+internal) if sign<0 else (.075+internal,internal)
    w=2*math.pi*freq
    tf2,te2=(args[17:19] if len(args)==19 else (tf,te))
    cap=(6.9*f+47*(tf+tf2))*1e-6
    rf=efuse+b['U501.1']
    rs=.020*1.035+b['R507.1']
    u=v-before*rf
    o=u-before*rs
    # Follow the actual R1401..4 node. A no-feed replay remains as the older control.
    feedback="Emeas meas 0 reg 0 1"
    start=before+supply
    if feed:
        sr=1+.0015*sign
        sh=1-.0011*sign
        rt=5350*sr
        ir=40e6 if sign<0 else math.inf
        top=1/(1/rt+1/ir)
        bottom=(1000.+trim)*sh
        beta=bottom/(top+bottom)
        start+=v/(top+bottom)
        feedback=f"""Rtop reg fb {top}
Rbottom fb 0 {bottom}
C1409 reg fb {max(feed,1e-6)*1e-9} IC={v*(1-beta)}
Emeas meas 0 fb 0 {1/beta}"""
    # Re-derive E6 port.py, adding independent bank fractions, new C507, divider load,
    # resistive cable-free port and 100 uF external input. Regulator and eFuse are surrogates.
    deck=f"""E920 finite bandwidth excitation step
Vset set 0 {v}
{feedback}
Gint 0 state set meas {w*w*cap}
Cint state 0 1 IC={start}
Bcmd cmd 0 V=v(state)+{2*zeta*w*cap}*(v(set)-v(meas))
Rdrive cmd sense 1
Cdrive sense 0 {1/(5*w)} IC={start}
Bdrive 0 reg I=v(sense)
Iaux reg 0 {supply}
R7 reg c7 {b['C1407.1']}
C7 c7 0 {4.7*1e-6*f} IC={v}
C502 reg 0 {470e-9*f} IC={v}
Rfeed reg ef {rf}
Cef ef 0 {10.01*1e-6*k} IC={u}
Rs ef rail {rs}
Crail rail 0 {4.7*1e-6*k} IC={o}
Rbulk rail bank {rb+b['C507.1']}
Cbulk bank 0 {100e-6*p} IC={o}
Rport rail port {b['J704.1']}
Cext port 0 {max(1e-13,ext*1e-6)} IC={o-before*b['J704.1']}
Iload port 0 PWL(0 {before} 5u {before} {5+slew}u {after})
"""
    if wiring is not None:
        # Split the inlet from U501, include the terminal reservoir with
        # finite lead impedance, and give each hot branch its own diagonal
        # loss. No use of an unmeasured outlet bypass at zero harness C.
        port,layout,path,bulk,esr= wiring
        rlead=b['U501.1']
        rj=b[port]
        harness=max(1e-13,ext*1e-6)
        ix=min(supply,.00085)
        wire=max(1.e-12,layout*1.e-9)
        ll=path['sensor']*wire
        lc=path['common']*wire
        lj=path['harness']*wire
        l3=path['c503']*wire
        l7=path['c507']*wire
        vin=v-(before+ix)*rlead
        u=vin-before*efuse
        o=u-before*rs
        # Regulator steady current already includes "supply".
        deck=deck[:deck.index('C502 reg')] .replace('Iaux reg 0 '+str(supply),
                'Iaux reg 0 '+str(supply-ix))+f"""
Rin reg xi {rlead}
Lin xi device {ll} IC={before+ix}
Iaux2 device 0 {ix}
R502 device cn {esr}
C502 cn 0 {bulk*1e-6} IC={vin}
Rfet device ef {efuse}
R504 ef oe {esr}
Cef oe 0 {10.01*1e-6*k} IC={u}
Rs ef xs {rs}
Ls xs rail {lc} IC={before}
R503 rail x3 {b.get('C503.1',.017)+esr}
L503 x3 c3 {l3} IC=0
Crail c3 0 {4.7*1e-6*k} IC={o}
Rbulk rail x7 {rb+b['C507.1']}
Lbulk x7 bank {l7} IC=0
Cbulk bank 0 {100e-6*p} IC={o}
Rport rail xj {rj}
Lport xj port {lj} IC={before}
Cext port 0 {harness} IC={o-before*rj}
Iload port 0 PWL(0 {before} 5u {before} {5+slew}u {after})
"""
    if wiring is not None and 'network' in path:
        # Replace the lumped rail by measured copper couplings.
        deck=deck[:deck.index('R503 rail')]+path['network'](
                    path,port,wire,o,before,after,slew,harness,k,p,rb,esr)
    for t in range(4,7):
        cv=(2.2 if t==6 else 22)*f
        resistor=b['C140'+str(t)+'.1']
        if t==4:
            cv=47*tf
            resistor+=te
        if t==5:
            cv=47*tf2
            resistor+=te2
        deck+=f"R{t} reg c{t} {resistor}\nC{t} c{t} 0 {cv*1e-6} IC={v}\n"
    deck+=f""".options method=gear maxord=2 reltol=1e-6
.tran {step}u 1m 0 {step}u uic
.meas tran low min V(port) from=4u to=1m
.meas tran high max V(port) from=4u to=1m
.meas tran finish FIND V(port) at=999u
.meas tran fast max v(reg) from=4u to=1m
.meas tran slow min v(reg) from=4u to=1m
.meas tran peak max v(sense) from=4u to=1m
.meas tran sink min v(sense) from=4u to=1m
.end
"""
    if wiring is not None:
        deck=deck.replace('.end',""".meas tran peak_in MAX v(device) from=4u to=1m
.meas tran min_in MIN v(device) from=4u to=1m
.meas tran u501_peak MAX par('(v(device)-v(ef))/%g') from=4u to=1m
.meas tran reverse MAX par('v(ef)-v(device)') from=4u to=1m
.end"""%efuse)
    with tempfile.TemporaryDirectory() as d:
        file=Path(d,"excitation.cir")
        file.write_text(deck)
        result=subprocess.run([os.environ["NGSPICE"],"-b",file],check=True,capture_output=True,text=True,timeout=240 if wiring else 35)
        m={k:float(v) for k,v in re.findall(r'^(low|high|finish|fast|slow|peak|sink|peak_in|min_in|u501_peak|reverse)\s*=\s*([-0-9.eE+]+)',result.stdout,re.M)}
        require(len(m)==(11 if wiring else 7),(args,result.stderr[-240:]))
    guard=min(m['low']-4.9,5.1-m['high'])
    return dict(TCJ_factor=tf,TCJ_ESR_ohm=te,C1409_nF=feed,reg_factor=f,port_factor=k,poly_factor=p,external_uF=ext,U501_ohm=efuse,bandwidth_Hz=freq,
                damping=zeta,C507_ESR_ohm=rb,max_step_us=step,sign=sign,thin_hot=hot,edge_us=slew,DC_V=v,
                low_V=m['low'],high_V=m['high'],final_V=m["finish"],max_source_V=m['fast'],min_source_V=m['slow'],
                C1405_factor=tf2,C1405_ESR_ohm=te2,
                **({x:m[x]for x in ('peak_in','min_in','u501_peak','reverse')}if wiring else{}),
                fixed_A=internal,other_reg_A=supply,peak_drive_A=m["peak"],min_drive_A=m["sink"],raw_guard_mV=guard*1e3,with_5mV_reserve=guard>=.005)
