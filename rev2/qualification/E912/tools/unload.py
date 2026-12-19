"""Lossless load-shed envelope and split-reservoir first-excursion challenge."""
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from itertools import product
from math import sqrt
import os
from pathlib import Path
import re
import subprocess
import tempfile
import numpy as np
from results import HOME, fitted, output, pack, read, require, table

out=HOME/"checks/power"
parts,pins=fitted()
require(parts["L151"]["MPN"]=="XGL6030-682MEC" and
        parts["R153"]["MPN"]=="WSLP0603R0500FEA" and pins["R153"]=={"1":"3V3_SOURCE","2":"+3V3"},
        "U151 reservoir isolation")
loads=read(out/"load.csv")
service=max(float(r["digital_A"])for r in loads if r["permitted_sequence"]=="True")
require(service==.655,"service load")
hi=max(float(r["source_DC_V"])for r in read(out/"feedback.csv") if r["applicable"]=="conditional")
require(3.406<hi<3.407,"feedback")
original,=[float(r['source_DC_V']) for r in read(out/'feedback.csv') if r['case']=='PTFR + RNCF' and r['sign']=='1']
middle,=[float(r['source_DC_V']) for r in read(out/'feedback.csv') if r['case']=='4k70 / 2k00' and r['sign']=='1']
require(3.427<original<3.428 and 3.409<middle<3.410,"control DC")
freqlow=min(float(r["frequency_Hz"])for r in read(out/"L151.csv"))
require(freqlow==360000,"clock")
# Compare cases at the start, middle and end of the on ramp. Estimate the
# loaded PWM duty using 250/150 mOhm switches and a 41 mOhm winding. Set
# the initial current using that ramp, then remove both switch resistances
# during shedding. Force completion of the entire pending high-side pulse
# into the unloaded output at full VIN. There is no assumed early turnoff.
# This is a sensitivity. It does not bound controller response, later pulses
# or switch-node ringing and it cannot replace stability and load-step tests.
def simulate(job):
    block,dt=job
    deck=["U151 load shedding. First energy release into two nonideal reservoirs."]
    for j,q in enumerate(block):
        u,load,cs,cb,esr,wire,nh,base,phase,remote,dc,vi,hz,dcr,far,extension=q
        duty=(dc+load*(.15+.041))/(vi-load*.10)
        delay=(1-phase)*duty/hz*1e9+extension
        delta=max(.0001,delay)
        drive=vi if delay else 0.
        start=dc+base*.001
        ripple=(vi-dc-load*(.25+.041))*duty/(hz*u*1e-6)
        current=load+(phase-.50)*ripple
        # Current can flow through the synchronous rectifier after the first
        # zero crossing. The model omits further switching and regulation.
        # Use a 50 ps edge. Let the remote bank carry zero residual load.
        # A literal zero-valued SPICE resistor can become 1 mOhm. Join
        # the nodes instead and challenge the result by state propagation.
        terminal="x" if dcr else "s"
        deck.extend([
            f"V{j} d{j} 0 PWL(0 {drive} {delta}n {drive} {delta+.05}n 0)",
            f"L{j} d{j} {terminal}{j} {u}u ic={current}",
            *([f"Rh{j} x{j} s{j} {dcr}m"] if dcr else []),
            f"Ra{j} s{j} a{j} {esr}m",
            f"Ca{j} a{j} 0 {cs}u ic={start}",
            f"Rw{j} s{j} w{j} {wire}m",
            f"Lw{j} w{j} b{j} {nh}n ic={load*remote}",
            f"Rb{j} b{j} e{j} {far}m",
            f"Cb{j} e{j} 0 {cb}u ic={start-load*remote*wire*.001}",
            f".measure tran src{j} MAX v(s{j})",
            f".measure tran bus{j} MAX v(b{j})",
        ])
    deck.extend([".options reltol=1e-6 abstol=1e-10 vntol=1e-8",
                 f".tran {dt}n 7u 0 {dt}n UIC",".end"])
    with tempfile.TemporaryDirectory() as d:
        (Path(d)/"shed.cir").write_text("\n".join(deck)+"\n")
        p=subprocess.run([os.environ["NGSPICE"],"-n","-b","shed.cir"],cwd=d,text=True,capture_output=True)
    values=dict(re.findall(r"^((?:src|bus)\d+)\s*=\s*([\d.eE+-]+)",p.stdout,re.M))
    require(p.returncode==0 and len(values)==2*len(block),(p.stderr[:200],p.stdout[-170:]))
    rows=[]
    for j,q in enumerate(block):
        src,bus=map(float,(values[f"src{j}"],values[f"bus{j}"]))
        data=dict(zip("L_uH initial_A local_uF remote_uF ESR_mohm series_mohm trace_nH pre_mV on_phase remote_fraction dc_V vin freq_Hz dcr_mohm remote_ESR_mohm extra_ns".split(),q,strict=True))
        rows.append(dict(**data,dt_ns=dt,source_peak_V=src,remote_peak_V=bus,
                         margin_mV=1000*(3.46-max(src,bus))))
    return rows

def solve(cases,dt):
    batches=[(cases[j:j+24],dt) for j in range(0,len(cases),24)]
    with ThreadPoolExecutor(max_workers=int(os.environ.get("JOBS","3"))) as pool:
        return [r for block in pool.map(simulate,batches) for r in block]

# Independent homogeneous state transition. Units are microseconds, volts,
# amps, ohms, uF and uH. The equilibrium of each mode has both reservoirs
# at the drive and both currents zero. Solve independently at the actual
# switching instant, including the endpoints, without the SPICE edge ramp.
def transition(q):
    L,I,C,D,esr,r,nh,pre,k,f,dc,v,hz,rd,far,ext=q
    a,b,g,z=esr*.001,far*.001,r*.001,rd*.001
    l=nh*.001
    on=(dc+.191*I)/(v-.1*I)*1.e6/hz
    last=(1-k)*on+ext/1000
    start=dc+pre*.001
    x=np.array([I+(k-.5)*(v-dc-.291*I)*on/L,start,f*I,start-g*f*I])
    A=np.array([[-(z+a)/L,-1/L,a/L,0],[1/C,0,-1/C,0],[a/l,1/l,-(a+g+b)/l,-1/l],[0,0,1/D,0]])
    B=np.array([[a,1,-a,0],[0,0,b,1]])
    eig,V=np.linalg.eig(A)
    require(max(eig.real)<0 and np.linalg.cond(V)<1e6,"passivity")
    top=B@x
    for drive,us in ((v,last),(0,7.-last)):
        if us==0:continue
        eq=np.array([0.,drive,0.,drive])
        t=np.linspace(0.,us,int(us*2000)+2)
        result=eq[:,None]+(V@(np.linalg.solve(V,x-eq)[:,None]*np.exp(eig[:,None]*t))).real
        top=np.maximum(top,(B@result).max(axis=1))
        x=result[:,-1]
    return top

# Reconstruct the pre-step orbit. Use a fixed current for switch voltage
# drops and a linear winding drop before release. With a constant load
# removed, capacitor voltages and both inductor currents are continuous.
# The DC reference of each reservoir is independent of the ESR.
def pwm(q):
    L,I,C,D,esr,r,nh,_,_,f,dc,v,hz,rd,far,ext=q
    a,b,g=esr*.001,far*.001,r*.001
    l=nh*.001
    def modes(z):
        A=np.array([[-(z+a)/L,-1/L,a/L,0],[1/C,0,-1/C,0],[a/l,1/l,-(a+g+b)/l,-1/l],[0,0,1/D,0]])
        eig,V=np.linalg.eig(A)
        require(max(eig.real)<0 and np.linalg.cond(V)<1e6,"orbit passivity")
        return eig,V,np.linalg.inv(V)
    B=np.array([[a,1,-a,0],[0,0,b,1]])
    eig,V,W=modes(.041)
    ts=1.e6/hz
    on=(dc+.191*I)/(v-.1*I)*ts
    drive=v-.291*I-dc
    free=-.191*I-dc
    require(0.<on<ts and abs(on*drive+(ts-on)*free)<1e-12,"volt seconds")
    high=W@np.array([0.,drive,0.,drive])
    low=W@np.array([0.,free,0.,free])
    H,F=np.exp(eig*on),np.exp(eig*(ts-on))
    begin=(F*(1-H)*high+(1-F)*low)/(1-H*F)
    change=high+H*(begin-high)
    require(max(abs(begin-(low+F*(change-low))))<1e-10,"orbit closure")
    X=np.array([I,dc,I*f,dc-g*I*f])[:,None]
    def orbit(us,initial,target):
        return (V@(target[:,None]+(initial-target)[:,None]*np.exp(eig[:,None]*us))).real
    raw=np.column_stack([orbit(np.linspace(0,on,128),begin,high),orbit(np.linspace(0,ts-on,128),change,low)])
    rip=B@raw
    ripple=[abs(rip[i]).max()*1e3 for i in range(2)]
    eg,Z,M=modes(rd*.001)
    peak=[]
    # Propagate each phase through its own remaining on-time (no new
    # pulse in the falling half-cycle). Include 250 ns extension when on.
    for delay,state in ((np.linspace(on,0.,9)+ext/1000,X+orbit(np.linspace(0,on,9),begin,high)),
                        (np.zeros(4),X+orbit(np.linspace(0,ts-on,5)[1:],change,low))):
        eq=np.array([0.,v,0.,v])[:,None]
        Q=M@(state-eq)
        x=eq+(Z@(Q*np.exp(eg[:,None]*delay))).real
        up=np.exp(eg[:,None,None]*np.linspace(0.,delay,80))
        a1=(B@eq)[:,None]+((B@Z)@(Q[:,None,:]*up).reshape(4,-1)).real.reshape(2,80,-1)
        dec=np.exp(eg[:,None,None]*np.linspace(0.,7.-delay,160))
        a2=((B@Z)@((M@x)[:,None,:]*dec).reshape(4,-1)).real.reshape(2,160,-1)
        peak.append(np.maximum(a1.max(axis=1),a2.max(axis=1)))
    p=np.column_stack(peak)
    return dict(L_uH=L,A=I,src_uF=C,bus_uF=D,local_ESR_mohm=esr,wire_mohm=r,trace_nH=nh,
                remote_fraction=f,dc_V=dc,vin_V=v,freq_Hz=hz,coil_mohm=rd,bus_ESR_mohm=far,
                extra_ns=ext,source_ripple_peak_mV=ripple[0],bus_ripple_peak_mV=ripple[1],
                source_V=p[0].max(),bus_V=p[1].max(),phase=int(p.max(axis=0).argmax()),margin_mV=(3.46-p.max())*1e3)

# Pilot 1 includes the previous production candidate, even at low effective C.
pilot=[q+(360000,40.,q[4],0.) for q in product((4.352,8.16),(service,),
       (15.,20.,25.,30.,40.),(15.,20.,25.,30.,40.),(1.,10.),(20.,40.,100.),(5.,60.),
       (5.,),(0.,.5,1.),(.99,),(original,middle),(4.55,5.10))]
# Include maximum local and remote capacitance and the low winding loss case.
grid=[q+(q[4],0.) for q in product((4.352,8.16),(service,), (25.,28.,30.,46.3,72.228),
      (25.,28.,30.,49.4,77.064),(1.,10.),(20.,40.,100.),(2.,25.,60.),
      (5.,),(0.,.25,.50,1.),(.99,1.),(middle,),(4.55,5.10),(360000,),(15.,))]
# Target the narrowest corners. Decouple the ESRs and refine interconnect L.
edge=[(8.16,service,a,b,e,20.,h,5.,k,f,middle,4.55,hz,15.,far,0.)
      for a,b,e,h,k,f,hz,far in product((25.,28.),(25.,28.),(1.,10.),
        (2.,10.,20.,30.,40.,45.,48.,50.,52.,54.,56.,58.,60.),(0.,.05,.125),(.99,1.),
        (360000,400000,440000),(1.,10.))]
extra=[(8.16,i,a,b,1.,20.,h,base,0.,1.,middle,4.55,360000,15.,10.,ext)
       for i,a,b,h,base,ext in product((.655,.775,.99),(25.,28.,35.),(25.,28.,35.),
                                      (20.,50.,60.),(5.,15.,30.),(0.,100.,250.,500.,1000.))]

# Retain the 20 milliohm second trial. Include the lower TCR pair, then
# challenge the effect of R153, including a physically zero winding loss.
pair=[q[:10]+(hi,)+q[11:]for q in edge]
before=list(product((8.16,),(service,), (25.,),(25.,),(.5,1.,10.),(20.,),(10.,25.,32.,35.,37.,40.,42.,45.,46.,50.,60.),(5.,),(0.,),(.99,1.),(hi,),(4.55,5.1),(360000,),(0.,15.),(.5,10.),(0.,50.,100.)))
trace=list(product((4.352,8.16),(service,), (25.,28.,35.),(25.,28.,35.),(.5,10.),(30.,40.,75.,165.),(2.,25.,40.,60.),(5.,),(0.,),(.99,1.),(hi,middle),(4.55,5.1),(360000,),(0.,),(.5,10.),(0.,100.,250.)))
link=list(product((4.352,8.16),(service,), (25.,),(25.,),(.1,.5,10.),(30.,32.,34.,36.,38.,40.,41.,42.,45.,47.,50.,52.,75.,165.),(2.,9.,16.,25.,30.,35.,40.,45.,50.,55.,60.),(5.,),(0.,),(.99,1.),(hi,middle),(4.55,5.1),(360000,),(0.,),(.1,10.),(250.,)))
# 40 mOhm R153 trial, upper includes board series loss. Do not take
# credit for PCB resistance at the lower edge. Keep 5 mV precharge on both
# banks, including at start of the rising ramp. Add a quarter microsecond.
service_grid=[q+(q[4],250.) for q in product((4.352,6.8,8.16),(service,),
     (25.,28.,46.3,72.228),(25.,28.,49.4,77.064),(.1,10.),(37.,75.,165.,200.),
     (2.,25.,55.,60.,100.),(5.,),(0.,.25,.5,1.),(.99,1.),(hi,),(4.55,5.1),(360000,),(0.,))]
service_edge=list(product((4.352,6.8,8.16),(service,), (25.,),(25.,),(.1,1.,10.),(37.,43.,58.,165.,200.),
     (2.,12.,25.,35.,40.,45.,50.,55.,60.,65.,75.,85.,100.,120.,150.),(5.,),(0.,),(.99,1.),(hi,),(4.55,5.1),(360000,),(0.,),(.1,10.),(250.,)))
steps=list(product((4.352,8.16),(.25,.475,.655,.775,.99),(20.,25.,35.),(20.,25.,35.),(.1,10.),(37.,55.),(5.,55.,100.),(5.,15.,30.),(0.,),(.99,),(hi,),(4.55,5.10),(360000,),(0.,),(.1,10.),(0.,100.,250.,500.,1000.)))

# Independent asymmetrical ESR and intermediate phase refinements. The
# separate 120 and 150 nH stress cases bracket a wire beyond the contract.
fine=list(product((4.352,8.16),(service,), (25.,),(25.,),(.1,10.),(37.,43.),
     (2.,20.,35.,42.,47.,51.,54.,57.,61.,70.,80.,92.,100.),(5.,),(0.,.025,.1),
     (.99,1.),(hi,),(4.55,4.825,5.10),(360000,400000,440000),(0.,),(.1,10.),(0.,250.)))
# Keep the earlier 40 mOhm study and extend beyond regulated VIN. A
# brief edge at the U151 pin is different from a sustained high input.
def high_cases(tests,r):
    return list(product((4.352,6.8,8.16),(service,),(25.,),(25.,),(.1,10.),r,
             (2.,15.,25.,35.,42.,47.,52.,57.,61.,72.,85.,100.),(5.,),(0.,.05),(.99,1.),
             (hi,),tests,(360000,),(0.,),(.1,10.),(250.,)))
r_test=(37.,43.,65.,165.,200.)
highinput=high_cases((5.13,5.16,5.20,5.25,5.35,5.50),r_test)
wide=high_cases((4.55,4.825,5.1,5.13,5.16,5.20,5.25,5.35,5.50),(46.,50.,54.,65.,100.,165.,200.))
def revise(seq):
    return [q[:5]+({37.:46.,43.:54.}.get(q[5],q[5]),)+q[6:] for q in seq]
current=revise(service_grid+service_edge+fine)
def profile(row):
    return row["initial_A"]<=service and min(row["local_uF"],row["remote_uF"])>=25 and row["trace_nH"]<=100 and row["extra_ns"]<=250 and row["pre_mV"]<=5
groups={"settings":pilot,"second":grid,"saddle":edge,"outside":extra,"pair":pair,"delay":before,
        "one_mohm":[q[:13]+(1.,)+q[14:] for q in trace],"series":trace,"link":link,"selected":service_grid,"asymmetric":service_edge,"scope":steps,"refined":fine,
        "high-input":highinput,"50m":current,"50m-line":wide}
def archive(name,rows):
    with tempfile.TemporaryDirectory() as td:
        p=Path(td)/"dataset"
        table(p,rows)
        pack(p,out/(name+".csv.gz"))

def run():
    stats=[]
    audit=[]
    for label,qs in groups.items():
        records=solve(qs,5 if label in ("high-input","50m-line") else 10)
        require(len(records)==len(qs),label)
        archive("shed-"+label,records)
        def subset(tag,pred,expected=None):
            s=[(i,r) for i,r in enumerate(records) if pred(r)]
            require(s,(label,tag))
            bad=sum(r["margin_mV"]<0 for i,r in s)
            ordered=sorted(s,key=lambda t:t[1]["margin_mV"])
            index,w=ordered[0]
            if expected=="miss":require(bad>0,(label,tag))
            elif expected is not None:require(bad==expected,(label,tag,bad,expected))
            stats.append(dict(group=label,subset=tag,cases=len(s),failures=bad,
                              expectation="diagnostic" if expected is None else str(expected),
                              worst_index=index,**w))
            print(label,tag,len(s),bad,round(w["margin_mV"],4))
            audit.extend((label,tag,i,qs[i],r) for i,r in ordered[:3])
        if label=="settings":
            for val,name,count in ((original,"E911",178),(middle,"second",0)):
                subset(name,lambda r:r["dc_V"]==val and min(r["local_uF"],r["remote_uF"])>=25,count)
            subset("undercap",lambda r:min(r["local_uF"],r["remote_uF"])<25,"miss")
        elif label=="saddle":subset("second",lambda r:True,29)
        elif label=="second":subset("second",lambda r:True,0)
        elif label=="pair":subset("pair",lambda r:True,0)
        elif label=="delay":
            subset("nominal",lambda r:r["extra_ns"]==0,0)
            subset("late_100",lambda r:r["extra_ns"]==100,"miss")
        elif label in ("series","link","one_mohm"):
            subset("insufficient_30",lambda r:r["dc_V"]==hi and r["series_mohm"]==30,"miss")
            subset("installed",lambda r:r["dc_V"]==hi and 37<=r["series_mohm"]<=165,0)
            subset("intermediate",lambda r:r["dc_V"]==middle,"miss")
        elif label=="outside":subset("stress",lambda r:True,"miss")
        elif label=="high-input":
            subset("40m_535",lambda r:r["vin"]<=5.35,0)
            subset("40m_550",lambda r:r["vin"]==5.50,3)
        elif label in ("50m","50m-line"):
            subset("50m_510",lambda r:profile(r) and 46<=r["series_mohm"]<=200 and r["vin"]<=5.10,0)
            if label=="50m-line":subset("50m_550",lambda r:r["vin"]>5.10,0)
            else:subset("long_wire",lambda r:r["trace_nH"]>100)
        else:
            subset("selected",profile,0)
            if label=="scope":
                subset("higher_current",lambda r:r["initial_A"]>service,"miss")
                subset("pre_30mV",lambda r:r["pre_mV"]==30 and r["extra_ns"]==0 and min(r["local_uF"],r["remote_uF"])>=25 and r["initial_A"]==service,"miss")
                subset("delayed",lambda r:r["extra_ns"]>250,"miss")
                subset("depleted",lambda r:min(r["local_uF"],r["remote_uF"])<25,"miss")
            elif label=="asymmetric":subset("long_wire",lambda r:r["trace_nH"]>100,"miss")
    table(out/"shed-extrema.csv",stats)
    repeats=solve([q for _,_,_,q,_ in audit],1.25)
    detail=[]
    for (label,tag,num,q,row),fine_row in zip(audit,repeats,strict=True):
        peaks=transition(q)
        data=dict(group=label,subset=tag,index=num)
        for j,key in enumerate(("source_peak_V","remote_peak_V")):
            data[key+"_propagated"]=peaks[j]
            data[key+"_original"]=row[key]
            data[key+"_refined"]=fine_row[key]
            require(abs(row[key]-fine_row[key])<.000025 and abs(peaks[j]-fine_row[key])<.000025,(label,num,key,data))
        if tag in ("selected","installed","50m_510","50m_550"):require(max(peaks)<3.46 and fine_row["margin_mV"]>0,(label,tag))
        detail.append(data)
    table(out/"shed-crosscheck.csv",detail)

    # Also propagate PWM orbits with steady-state ripple in both banks.
    # Ripple can exceed the simultaneous +5 mV trial at some phases.
    periodic=[q+(0.,e,250.) for q in product((4.352,8.16),(.475,service),(25.,46.3),(25.,49.4),
            (.1,10.),(37.,46.,50.,54.,65.,165.,200.),(2.,25.,55.,100.),(0.,),(0.,),(.99,1.),(hi,),(4.55,5.1,5.25,5.35,5.5),
            (360000,400000,440000))for e in (.1,10.)]
    rows=list(map(pwm,periodic))
    earlier=[r for r in rows if r["wire_mohm"] in (37.,65.,165.,200.) and r["vin_V"]<=5.10]
    require(len(earlier)==12288 and min(r["margin_mV"] for r in earlier)>4,"PWM controls")
    require(len(rows)==53760 and min(r["margin_mV"] for r in rows)>0 and
            max(max(r["source_ripple_peak_mV"],r["bus_ripple_peak_mV"]) for r in rows)<10,"PWM")
    now=[r for r in rows if r["wire_mohm"]>=46.]
    require(len(now)==46080 and min(r["margin_mV"] for r in now)>5,"R153 PWM clearance")
    archive("shed-orbits",rows)
    print("Periodic",len(rows),min(r["margin_mV"]for r in rows))
    output(out/"shed-summary.json",dict(spice_cases=sum(map(len,groups.values())),
        timestep_repeats=len(audit),periodic=len(rows),release_phases=13,
        minimum_orbit_margin_mV=min(r["margin_mV"]for r in rows),
        min_fitted_orbit_mV=min(r["margin_mV"] for r in now),
        max_source_peak_ripple_mV=max(r["source_ripple_peak_mV"] for r in rows),
        max_remote_peak_ripple_mV=max(r["bus_ripple_peak_mV"] for r in rows),
        trial_40m=sum(r["cases"] for r in stats if r["subset"]=="selected"),
        minimum_40m_margin_mV=min(r["margin_mV"] for r in stats if r["subset"]=="selected"),
        selected=sum(r["cases"] for r in stats if r["subset"]=="50m_510"),
        sustained_high_input_margin_mV=min(r["margin_mV"] for r in stats if r["subset"]=="50m_550"),
        minimum_selected_margin_mV=min(r["margin_mV"]for r in stats if r["subset"]=="50m_510"),
        disposition="First release sensitivity only. Measure ripple, interconnect impedance, bias, actual on-time, recovery and all later cycles."))

if __name__=="__main__":
    run()
