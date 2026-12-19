"""Ten individual capacitors and six separate loads on the U121 distribution paths.

Pin currents are positive into each load or capacitor. Voltages are relative
to converter return. Use currents already accounted for by the E9 cycle model.
Precharge is a step-stimulus assumption only. Startup qualification is separate.
"""
import hashlib
from concurrent.futures import ThreadPoolExecutor
from functools import lru_cache
from itertools import product
from pathlib import Path
import os
import sys
import subprocess
import numpy as np
import isolation as iso
from isolation import HOME,parts,work,sets,run
from power import retrofit
from remote_caps import tree,corners,load
from results import output,table,read,require,pack,fitted

board=Path(sys.argv[2]).resolve()
geo,_=load(board)
catalog={a[0]:a for a in corners()}
sheet=read(HOME/"checks/power/TDK-sheet.csv")
loop=read(HOME/"checks/power/TDK-loops.csv")
critical=read(HOME/"tools/critical.csv")
p,nets=fitted()
for position,node in {"C127":"5V_SOURCE","C128":"5V_SOURCE","C1401":"5V_SOURCE",
        "C401":"GPS_5V_IN","C1402":"+5V","C1408":"+5V","C151":"3V3_VIN",
        "C152":"3V3_VIN","C162":"3V3_VIN"}.items():
    require(nets[position].get("1")==node and nets[position].get("2")=="GND",position)
require([round(parts[r]*1e6,4) for r in ("C127","C128","C401","C1401","C1402","C1408","C162")]==
        [33,33,10,22,10,10,470],"population")
require([p[r]["Value"].split()[0]for r in ("C151","C152")]==["22u","220n"],"local bank")
require(p["R128"]["MPN"]=="WSL1206R0200FEA" and p["R151"]["MPN"]=="WSL1206R1500FEA"
        and nets["R151"]=={"1":"+5V","2":"3V3_ISO_IN"},"R151")
require(p["C161"]["MPN"]=="GCM188R71H104KA57D" and p["C161"]["Value"].split()[0]=="100n"
        and nets["C161"]=={"1":"3V3_ISO_IN","2":"GND"} and
        nets["U154"]["4"]==nets["U152"]["1"]=="3V3_ISO_IN","supervisor isolation")
require(parts["R124"]==8450,"damping revision")
parts["distributed"]=True
source=iso.source
cpp=work/"power/split.cpp"
cpp.write_bytes(source.read_bytes())
retrofit(cpp,"struct Interval {",(HOME/"tools/kernel.hpp").read_text()+"\nstruct Interval {")
retrofit(cpp,"    const double r_gps",r'''
    const double asym=knob("ASYM",.5);
    const bool add=knob("PRECHARGED_UF",0)>0;
    const double scale_x=knob("CF",1);
    const double capacitance[10]={cout*asym,cout*(1-asym),gps_cap*2.2,gps_cap,excitation/2,excitation/2,
        .1e-6*scale_x,22e-6*scale_x,.22e-6*scale_x,knob("PRECHARGED_UF",470)*1e-6};
    double gain[10];
    for(int k=0;k<10;k++)gain[k]=dt/capacitance[k];
    std::ifstream coefficients(std::getenv("NETWORK"));
    Kernel<7> direct(coefficients);
    Kernel<10> active(coefficients);
    double volt[10]={},amps[10]={},prev[6]={},tap[11]={};
    double floor[11],peak[11];
    std::fill_n(floor,11,100.);
    std::fill_n(peak,11,-100.);
    double sq1401=0,q1401=0,tpeak=-1,phys=0,bank_peak=0,trunk_peak=0;
    const double move_s=knob("MOVE_NS",100.)*1.e-9;
    double balance=0,sq127=0,sq128=0,q127=0,q128=0;
    const double share=knob("SPLIT_RATIO",1.);
    bool connected=false;
    // Independent pulse input at the converter pin. DC load is already
    // included. The input winding and capacitors supply switching current.
    const double rate=knob("PWM_HZ",0.);
    const double step=knob("PWM_NS",10.)*1.e-9;
    const double supply=knob("PWM_DC",4.55);
    const double phase=knob("PWM_PHASE",0.);
    const double io=.655,output=3.4069;
    const double duty=(output+.191*io)/(supply-.1*io);
    const double pp=rate>0?(supply-output-.291*io)*duty/(4.352e-6*rate):0.;
    const double first=io-pp*.5,last=io+pp*.5;
    double sum_x=0,sum_y=0,ix=0,win=0,dcX=1.e8,hiX=-1.e8,dcY=1.e8,hiY=-1.e8;
    double sq151=0.,sq152=0.,sq162=0.,rmsLink=0.,peakLink=0.,r151=0.,pk151=0.,sq161=0.,pk161=0.;
    const bool previous=knob("PREVIOUS_SW",0)>0;
'''+"    const double r_gps")
retrofit(cpp,"""        double igps=(out-gps)/r_gps;
        gps+=dt*igps/gps_cap;""","")
retrofit(cpp,"""        double iaux=0;
        if (excitation>0) { iaux=(out-aux)/r_aux; aux+=dt*iaux/excitation; }""","")
retrofit(cpp,"""        out+=dt*(il-load-igps-ibulk-iaux-extra_current-(out-shunt_v)/rz+iq+ia_plate-leakage_pair*std::clamp(out/4.,0.,1.))/cout;""",r"""
        const double q=extra_current+leakage_pair*std::clamp(tap[1]/4.,0.,1.);
        // Polymer feed on C127.1, R128.2, U1401, U151, U403 and
        // independent shunt and ramp pickup. Never count ibulk twice.
        double demand[6]={q,load+ibulk,0,0,0,(out-shunt_v)/rz-iq-ia_plate};
        if(add&&t>=.00581){
            if(!connected){
                for(int a=7;a<10;a++)volt[a]=tap[2];
                connected=true;
            }
            const double x=move_s>0?std::min(1.,(t-.00581)/move_s):1.;
            demand[1]=.035*x+initial*(1.-x);
            demand[2]=(1.-share)*(load-initial);
            demand[3]=(initial-.090)*x+share*(load-initial);
            demand[4]=.055*x;
            if(rate>0){
                // Model each edge explicitly. Translate by phase periods
                // and scale AC load through the specified load rise/fall.
                const double a=(t-t_apply)*rate+phase;
                const double y=a-std::floor(a),edge=rate*step;
                const double sample=y<edge ? first*y/edge :
                     y<duty ? first+pp*(y-edge)/(duty-edge):
                     y<duty+edge ? last*(duty+edge-y)/edge:0.;
                demand[3]+=std::clamp((target-initial)/(loaded-initial),0.,1.)*(sample-duty*io);
            }
            active.advance(volt,amps,tap,demand,prev,il,gain,balance);
        }else{
            direct.advance(volt,amps,tap,demand,prev,il,gain,balance);
        }
        out=tap[6];
        if(t<.006){
            phys=std::max(phys,tap[0]);
            bank_peak=std::max(bank_peak,tap[1]);
            trunk_peak=std::max(trunk_peak,tap[7]);
            if(out>start_peak)tpeak=t*1e9;
        }
        if(t>=.00585){
            for(int k=0;k<11;k++){
                floor[k]=std::min(floor[k],tap[k]);
                peak[k]=std::max(peak[k],tap[k]);
            }
        }
        // Sum R128 current from both external demands and all capacitors
        // on the secondary side. Positive sign means drawn from the shunt.
        double link=demand[1]+demand[2]+demand[3]+demand[4];
        for(int k=3;k<10;k++)link+=amps[k];
        const double iso_load=demand[3]+amps[6]+amps[7]+amps[8]+amps[9];
        pk151=std::max(pk151,std::abs(iso_load));
        pk161=std::max(pk161,std::abs(amps[6]));
        peakLink=std::max(peakLink,std::abs(link));
        if(t>=.007&&t<.008){
            sum_x+=tap[4]*dt;sum_y+=tap[8]*dt;ix+=demand[3]*dt;win+=dt;
            if(win>=25.e-6-dt*.25){
                dcX=std::min(dcX,sum_x/win);hiX=std::max(hiX,sum_x/win);
                dcY=std::min(dcY,sum_y/win);hiY=std::max(hiY,sum_y/win);
                win=sum_x=sum_y=0.;
            }
            r151+=iso_load*iso_load*dt;sq161+=amps[6]*amps[6]*dt;
            sq151+=amps[7]*amps[7]*dt;sq152+=amps[8]*amps[8]*dt;sq162+=amps[9]*amps[9]*dt;
            rmsLink+=link*link*dt;
            sq1401+=amps[2]*amps[2]*dt;sq127+=amps[0]*amps[0]*dt;sq128+=amps[1]*amps[1]*dt;}
        q1401=std::max(q1401,std::abs(amps[2]));q127=std::max(q127,std::abs(amps[0]));q128=std::max(q128,std::abs(amps[1]));""")
retrofit(cpp,"argc >= 29 ? arg(27) * 1e-6 : 0",'(std::getenv("EDGE_NS")?std::stod(std::getenv("EDGE_NS"))*1.e-9:arg(27)*1.e-6)')
retrofit(cpp,"il*ls_r) : out);","il*ls_r) : (previous ? out : tap[0]));")
retrofit(cpp,"dt*(sw-out-dcr*il)/coil","dt*(sw-tap[0]-dcr*il)/coil")
retrofit(cpp,"<<pr137<<",r"""<<pr137;
    for(int a=0;a<11;a++)std::cerr<<' '<<floor[a]<<' '<<peak[a];
    std::cerr<<' '<<std::sqrt(sq127/.001)<<' '<<std::sqrt(sq128/.001)<<' '<<q127<<' '<<q128<<' '<<balance
         <<' '<<std::sqrt(sq1401/.001)<<' '<<q1401<<' '<<tpeak<<' '<<phys<<' '<<bank_peak<<' '<<trunk_peak
         <<' '<<dcX<<' '<<hiX<<' '<<dcY<<' '<<hiY<<' '<<ix/.001
         <<' '<<std::sqrt(sq151/.001)<<' '<<std::sqrt(sq152/.001)<<' '<<std::sqrt(sq162/.001)
         <<' '<<std::sqrt(rmsLink/.001)<<' '<<peakLink
         <<' '<<std::sqrt(r151/.001)<<' '<<pk151<<' '<<std::sqrt(sq161/.001)<<' '<<pk161<<""")
retrofit(cpp,"(out-extra_voltage)/extra_esr","(tap[1]-extra_voltage)/extra_esr")
iso.exe=cpp.with_suffix("")
subprocess.run(["g++","-std=c++17","-ffp-contract=off","-O3",cpp,"-o",iso.exe],check=True)

# Ports 0..8 are capacitor terminals in the order used by the compiled
# kernel. Next are C127.1, R128.2, oil converter, 3V3 converter, GPS LDO
# feedback pickup and the unloaded branch tee on the 65.5 mm trace. Reference is L121.2.
layouts={
    # uF C162, local ceramic fraction, R151 + switch (mOhm),
    # and (mOhm,nH) ESR/ESL pairs inclusive of return allowance.
    "bridge":(210.56,.35,10., (2.,1.),(4.,.50),(20.,3.)),
    "former":(210.56,.35,18., (2.,1.),(4.,.50),(20.,3.)),
    "fast":(210.56,.35,142., (2.,1.),(4.,.50),(20.,3.)),
    "nom":(470.,1.,170., (5.,2.),(12.,1.),(40.,6.)),
    "reactive":(210.56,.35,142., (2.,1.),(4.,.50),(20.,3.)),
    "quiet":(210.56,.35,209., (20.,4.),(40.,2.),(120.,12.)),
    "dry":(210.56,.35,209., (20.,4.),(40.,2.),(120.,12.)),
    "slow":(994.,1.56,209., (20.,4.),(40.,2.),(120.,12.))}

# Preserve the two superseded high-Q network extractions. Each is a
# symmetric, unloaded 15-terminal matrix. On both, the tap and the bulk
# legs were attached at C127.1. Duplicate that port for the new equations.
def earlier(label):
    from results import sha
    file=HOME/"tools/split-control.csv"
    require(sha(file)=="de1e49a486f451a88a42afa0780f4bfb62057288f9c953cd86446880c3e2e0b9","control impedance")
    a,b=np.full((2,15,15),np.nan)
    for row in read(file):
        if row["rejected"]!=label:continue
        i,j=int(row["sink"]),int(row["source"])
        require(np.isnan(a[i,j]),"duplicate")
        a[i,j]=a[j,i]=float(row["mOhm"])
        b[i,j]=b[j,i]=float(row["nH"])
    order=[*range(14),9,14]
    return a[np.ix_(order,order)],b[np.ix_(order,order)]

@lru_cache(None)
def copper(key):
    if key in ("short","offset"):return earlier(key)
    if key in ("bridge","priorTap"):
        from results import sha
        if key=="priorTap":
            file=HOME/"tools/tee-split.csv"
            expected="a6fb0616abe461c8c4c74f52424b686ede8232f2b5da1504e74fe178ff102155"
        else:
            file=HOME/"tools/bridge-control.csv"
            expected="4d11c3e27f653ac078e4f24f1077b5631ac4603444053218e65e14652c826834"
        require(sha(file)==expected,"prior split matrix")
        a,b=np.full((2,16,16),np.nan)
        for t in read(file):
            i,j=int(t["sink"]),int(t["source"])
            require(np.isnan(a[i,j]),"duplicates")
            a[i,j]=a[j,i]=float(t["mOhm"])
            b[i,j]=b[j,i]=float(t["nH"])
        if key=="priorTap":
            a[2,2],b[2,2]=6.,10.35+.5
        return a,b
    if key.startswith("foil@"):
        loss,mm,slope,extra=swept(key)
        R,L=[t.copy() for t in copper("edge"+str(slope))]
        R[2,2]=loss
        L[2,2]=slope*mm+extra
        return R,L
    _,t,stack,link,jumper,own,ground,k,esl=catalog[key]
    cond="hot" if t>=100 else "cold" if t<0 else "nominal"
    def selected(r):
        return (r["revision"]=="E912" and float(r["pitch_mm"])==(.04 if cond=="hot" else .05)
                and float(r["etch_each_mm"])==(.025 if cond=="hot" else 0.))
    squares={r["segment"]:float(r["squares"]) for r in sheet if selected(r)}
    a,b=sorted([r for r in loop if r["condition"]==cond and selected(r)],key=lambda r:r["ref"])
    scale=float(a["out_mOhm"])/squares["out01"]
    def path(i,j):
        return 0. if i==j else squares["out"+str(min(i,j))+str(max(i,j))]*scale
    def routes(n,origin,sinks):
        return tree(geo,n,origin,sinks,t,t>=100,stack)
    out=routes("5V_SOURCE","L121.2",["C127.1","C128.1","R128.1","C1401.1"])
    dist=routes("+5V","R128.2",["R401.1","C1402.1","C1408.1","U1401.12","R151.1"])
    gps=routes("GPS_5V_IN","R401.2",["C401.1","U403.1"])
    first,=routes("3V3_ISO_IN","R151.2",["U152.1"])
    local=routes("3V3_VIN","U152.9",["C151.1","C152.1","C162.1","U151.12"])
    route=[[],[],out[3],dist[0]+gps[0],dist[1],dist[2],*[dist[4]+first+e for e in local[:3]],
           [],[],dist[3],dist[4]+first+local[3],dist[0]+gps[1],[],[]]
    # A segment list begins at one root per net. No fractional sharing
    # is assumed after two Dijkstra paths separate.
    group=(1,2,0,3,3,3,3,3,3,1,3,3,3,3,5,4)
    common=[[],out[0],out[1],out[2],[s for s in out[0] if s in out[2]],
            [s for s in out[0] if s in out[1]]]
    R=np.zeros((16,16))
    L=np.zeros_like(R)
    for (i,x),(j,y) in product(enumerate(group),repeat=2):
        R[i,j]=(path(0,x)+path(0,y)-path(x,y))/2
        R[i,j]+=sum(e[2] for e in route[i] if e in route[j])
        L[i,j]=k*(sum(e[3] for e in common[x] if e in common[y])+
                  sum(e[3] for e in route[i] if e in route[j]))
        if x==y==3:R[i,j]+=18.+link
        if i in (3,13) and j in (3,13):R[i,j]+=jumper
    # Measured sheet terms already include lead-side copper. Do not count
    # the outgoing path twice. Ground barrels and plane share common return.
    for i,r in enumerate((a,b)):
        R[i,i]=float(r["loop_mOhm"])
    R[0,1]+=float(a["shared_return_mOhm"])
    R[1,0]=R[0,1]
    R[2,2]+=ground
    R[np.ix_([3,4,5],[3,4,5])]+=ground
    for i in (2,3,4,5):
        R[i,i]+=own
        L[i,i]+=esl
    return R,L

def stamped(key,esr,esl,model):
    R,L=[a.copy() for a in copper(key)]
    for i in (0,1):
        R[i,i]+=esr
        L[i,i]+=esl
    _,_,loss,*chips=layouts[model]
    R[np.ix_([6,7,8,12],[6,7,8,12])]+=loss
    for i,(r,l) in enumerate(chips,6):
        R[i,i]+=r
        L[i,i]+=l
    for field in (R,L):
        require(np.max(abs(field-field.T))<1.e-8 and np.linalg.eigvalsh(field).min()>-1.e-8,
                (key,model,"reciprocity or negative loss",np.linalg.eigvalsh(field).min()))
    return R,L


@lru_cache(None)
def local_port(key,esr,esl,profile):
    R,L=stamped(key,esr,esl,profile)
    tag=("edge1.0" if key=="priorTap" else "highQ" if key in ("short","offset","bridge") else
         "edge"+str(swept(key)[2]) if key.startswith("foil@") else key)
    _,T,st,_,_,_,_,k,_=catalog[tag]
    branches=tree(geo,"3V3_VIN","U152.9",["C151.1","C152.1","C162.1","U151.12"],T,T>=100,st)
    rr,ll=R[12].copy(),L[12].copy()
    # U152.9 is before the local bank. Its voltage excludes only the
    # common portion of the outgoing route to X on this terminal pair.
    for pin,path in zip([6,7,8,12],branches,strict=True):
        same=[s for s in path if s in branches[-1]]
        rr[pin]-=sum(s[2] for s in same)
        ll[pin]-=k*sum(s[3] for s in same)
    for v in (rr,ll):
        require(np.ptp(v[[6,7,8,12]])<1.e-8,(key,"tap consistency",v[[6,7,8,12]]))
    return np.vstack((R,rr)),np.vstack((L,ll))


# Full model. Preserve the reduced model for reproducing archived controls.
# After augmentation the capacitors are 127,128,1401,401,1402,1408,
# 161,151,152,162. The six independent loads follow. The last four
# rows are passive voltage pickups. Positive current is into the device.
@lru_cache(None)
def complete(key,esr,esl,model):
    a,b=local_port(key,esr,esl,model)
    _,_,loss,_,ceramic,_=layouts[model]
    tag="edge1.0" if key=="priorTap" else "edge"+str(swept(key)[2]) if key.startswith("foil@") else key
    _,T,stack,_,_,_,_,k,_=catalog[tag]
    a1,cap,reset=tree(geo,"3V3_ISO_IN","R151.2",["U152.1","C161.1","U154.4"],T,T>=100,stack)
    # New rows and column branch off *after* R151 but *before* U152.
    # First copy the upstream section common to U152.9. Remove all
    # copper between R151.2 and U152.1 and the fitted switch loss.
    legs=[6,7,8,12]
    distal=6,7,8,9,13
    power=[3,4,5,6,7,8,9,11,12,13,14]
    low=(loss==142.)
    high=(loss==209.)
    switch=0. if low else 50. if high else 20.
    require(loss-switch in (142.,150.,159.),"R151 stamp")
    wire=.5 if low else 5. if high else 1.
    if model=="reactive":wire=5.
    if model=="quiet":wire=.5
    res=[]
    for var,mat,es in ((2,a,ceramic[0]),(3,b,ceramic[1])):
        def total(route):
            return (k if var==3 else 1.)*sum(e[var] for e in route)
        leg=mat[16].copy()
        leg[legs]-=total(a1)+(switch if var==2 else 0.)
        require(np.ptp(leg[legs])<1.e-7,"shared copper")
        # Matrix before re-ordering. Rows 17/18/19 are C161, U154.4
        # and U152.1 respectively. Column 16 is excitation at C161.
        extended=np.zeros((20,17))
        extended[:17,:16]=mat
        for i,path in enumerate((cap,reset,a1),17):
            extended[i,:16]=leg
            extended[i,legs]+=total([e for e in path if e in a1])
            extended[i,16]=leg[6]+total([e for e in path if e in cap])
        extended[17,16]+=es
        extended[:16,16]=extended[17,:16]
        extended[16,16]=extended[19,16]
        m=extended[np.ix_([*range(6),17,*range(6,17),18,19],[*range(6),16,*range(6,16)])]
        if var==3:
            # Include common WSL inductance in both resistors. The
            # repeated R151 branch also includes package L of U152.
            m[np.ix_(power+[17,18,19],power)]+=wire
            m[np.ix_([*distal,17,18,19],distal)]+=wire
            m[np.ix_([7,8,9,13,17],[7,8,9,13])]+=(0. if low else 2. if high else .5)
        require(np.max(abs(m[:17]-m[:17].T))<1.e-7 and np.linalg.eigvalsh(m[:17]).min()>-1.e-7,
                ("full matrix",tag,model,var,np.linalg.eigvalsh(m[:17]).min()))
        res.append(m)
    return tuple(res)


def kernel(key,h,esr,esl,model,n,full=False):
    origin=10 if full else 9
    R,L=(complete if full else local_port)(key,esr,esl,model)
    H=L/h
    Z=H+R*.001
    # Explicit C integration as in the original integrator, except the
    # small C152 at the U151 input. Include its charge increment in the
    # solve for that terminal to avoid an artificial low-L instability.
    if full:Z[6,6]+=.001*h/(.10*layouts[model][1])
    Z[origin-2,origin-2]+=.001*h/(.22*layouts[model][1])
    vc,old,f,past,source=np.split(np.eye(2*n+13),[n,2*n,2*n+6,2*n+12])
    A=np.block([[Z[:n,:n],-np.ones((n,1))],[np.ones((1,n)),np.zeros((1,1))]])
    rhs=H[:n,:n]@old-Z[:n,origin:origin+6]@f+H[:n,origin:origin+6]@past-vc
    b=np.vstack((rhs,source-f.sum(axis=0)))
    y=np.linalg.solve(A,b)
    i,V=y[:n],y[-1:]
    probes=V-Z[origin:,:n]@i+H[origin:,:n]@old-Z[origin:,origin:origin+6]@f+H[origin:,origin:origin+6]@past
    # Independently use the Norton admittance form to check every column
    # of the solve, including all currents, history terms and probes.
    G=np.linalg.inv(Z[:n,:n])
    ref=(b[-1]-(G@rhs).sum(axis=0))/G.sum()
    require(np.max(abs(A@y-b))<1e-9 and np.max(abs(ref-V))<1e-9 and
            np.max(abs(G@(rhs+ref)-i))<1e-8 and np.all(np.isfinite(probes)),"KCL solve")
    require(np.max(abs(probes[0]-V[0]+Z[origin,:n]@i-H[origin,:n]@old+Z[origin,origin:origin+6]@f-H[origin,origin:origin+6]@past))<1e-9,
            "reservoir port")
    return np.vstack((i,V,probes))

def branch(which,h,r,l,profile,full=False):
    return (which,h,r,l,"nom" if profile=="raw" else profile,full)
@lru_cache(None)
def stamp(settings):
    # Reproduce the archived nine-capacitor model with a disconnected
    # C161 slot. Keep Z and W out of the acceptance data in that case.
    def solution(n):
        if settings[-1]:return kernel(*settings[:-1],n,True)
        matrix=kernel(*settings[:-1],n-1)
        a=np.zeros((n+11,2*n+13))
        rows=[*range(6),*range(7,n+9)]
        col=[*range(6),*range(7,n+6),*range(n+7,2*n+13)]
        a[np.ix_(rows,col)]=matrix
        return a
    body=np.concatenate([solution(n).ravel() for n in (7,10)])
    file=work/"power"/(hashlib.sha256(repr(settings).encode()).hexdigest()+".rl")
    file.write_text("\n".join(map(str,map(float,body)))+"\n")
    return str(file)

def one(args):
    row,key,h,r,l,ratio,profile,share,shift,amp,slew,*override=args
    s,i,k=row["suite"],int(row["line"]),row["corner"]
    issue=sets[s][i-2]
    c=float(issue["C_fraction"])
    frac=override[0] if override else .2 if c<=.35 else 1.56 if c>=1.1 else .60
    full=not row.get("reduced",False)
    env=dict(NETWORK=stamp(branch(key,h,r,l,profile,full)),PREVIOUS_SW=str(int(not full)),ASYM=str(ratio),SPLIT_RATIO=str(share))
    if "charge_law" in row:
        env["PAIR_LAW"]=str(row["charge_law"])
    env["MOVE_NS"]=str(row.get("move",100.))
    hz,dc,ns,phi=row.get("pwm",(0.,4.55,10.,0.))
    env.update(PWM_HZ=str(hz),PWM_DC=str(dc),PWM_NS=str(ns),PWM_PHASE=str(phi))
    if slew is not None:env["EDGE_NS"]=str(slew)
    if profile!="raw":
        require(issue["bank_start"]=="precharged" and float(issue["bank_ohm"])==0.,"double count")
        env.update(PRECHARGED_UF=str(layouts[profile][0]),CF=str(layouts[profile][1]))
    variant=(-1,1,float(issue["poly_ESR"])) if row.get("flip") else ()
    out=run(("split",s,i,k,frac,h,shift,25,1,.96,.0052,100,amp,*variant),env)
    ok=(out["pass"] and out["floor_guard_mV"]>=0 and out["high_guard_mV"]>=0 and
        out["ripple_mV"]>=13 and out["short_ns"]>=1001+2*h)
    require(out["residual"]<1.e-7 and all(np.isfinite(out[z]) for z in iso.terminal_fields),("balance",out))
    return dict(installed=full,opposed=bool(variant),R124_nominal=parts["R124"],series_mOhm=layouts["nom" if profile=="raw" else profile][2],other_fraction=c,pwm_Hz=hz,pwm_V=dc,pwm_ns=ns,phase=phi,move_ns=row.get("move",100.),edge_ns=float(issue["slew_us"])*1000 if slew is None else slew,
         profile=profile,share=share,trace=key,esr_mOhm=r,esl_nH=l,ratio=ratio,screen=ok,**out)

def impedance(key,esr,esl,name,ratio,uf,scale):
    """Challenge the time solver with small signals, including circulating current.

    Use V(P) as the common excitation and impose zero L121 input current.
    Excite ONE load at a time. The buck and auxiliary feedback legs are open
    in this AC cross-check. This does not give closed-loop gain or phase.
    """
    C=np.array([uf*ratio,uf*(1-ratio),22*scale,10*scale,10*scale,10*scale,
                .10*layouts[name][1],22*layouts[name][1],.22*layouts[name][1],layouts[name][0]])*1e-6
    n=10
    R,L=complete(key,esr,esl,name)
    # kHz with an exact continuous reference and discrete probes. A unit
    # current injection into each port of an open-source impedance network.
    for khz in (1,10,100,250,400,500,950,2000,5000,10000,25000):
        s=2j*np.pi*khz*1e3
        z=R*.001+s*L*1e-9
        # Eliminate the source current explicitly. Difference equations
        # between capacitor ports remove V(P) before solving for currents.
        zc=z[:n,:n]+np.diag(1/(s*C))
        e=-z[:n,n:16]
        mat=np.vstack((zc[1:]-zc[:1],np.ones((1,n))))
        rhs=np.vstack((e[1:]-e[:1],-np.ones((1,6))))
        j=np.linalg.solve(mat,rhs)
        vp=zc[:1]@j-e[:1]
        ref=np.vstack((vp,vp-z[10:,:16]@np.vstack((j,np.eye(6)))))
        # Reconstruct the steady-state response of the actual integration
        # matrix by applying one harmonic time shift to every dynamic state.
        last=[]
        for h in (5.,1.25,.3125):
            dt=h*1.e-9
            a=np.exp(s*dt)
            kernel0=kernel(key,h,esr,esl,name,n,True)
            inj=np.vstack((np.eye(6),np.eye(6)/a,np.zeros((1,6))))
            link=np.vstack((np.diag(dt/C/(a-1)),np.eye(n)/a))
            jc=np.linalg.solve(np.eye(n)-kernel0[:n,:2*n]@link,kernel0[:n,2*n:]@inj)
            ac=kernel0[n:]@np.vstack((link@jc,inj))
            error=np.max(abs(ac-ref))
            require(np.max(abs(j.sum(axis=0)+1))<1.e-9 and np.max(abs(jc.sum(axis=0)+1))<1.e-9,"phasor balance")
            last.append(error)
            for i,port in enumerate(("reservoir","link","oil","digital","GPS","sense")):
                yield dict(path=key,profile=name,pair_uF=uf,ratio=ratio,other_fraction=scale,port=port,
                           kHz=khz,h_ns=h,source_mOhm=1000*abs(ref[0,i]),sense_mOhm=1000*abs(ref[6,i]),
                           local_mOhm=1000*abs(ref[i+1,i]),max_error_mOhm=1000*np.max(abs(ac[:,i]-ref[:,i])),
                           C127_A_per_A=abs(j[0,i]),C128_A_per_A=abs(j[1,i]))
        require(last[-1]<last[0] and (khz>950 or last[-1]<.003),("AC convergence",key,khz,last))
def acrows():
    for key,esr,esl,profile in [("highQ",1.,.5,"fast"),("typ",3.,1.,"nom"),("hot",5.,2.,"slow"),("highL",8.,3.,"dry")]:
        for x,frac,c in [(.5,13.2,.35),(.5,16.5,.35),(.35,39.6,.50),(.65,39.6,.50),(.5,97.02,1.1),(.5,102.96,1.1)]:
            yield from impedance(key,esr,esl,profile,x,frac,c)

def hard_cases():
    return [dict(suite=s,line=i,corner=k) for s,i,k in (
        ("timing",230,"fast"),("timing",231,"fast"),("main",2488,"hot"),("uvlo",1328,"hot"))]

def tests():
    for row,(key,r,l,profile),h in product(hard_cases(),(
        ("highQ",1.,.5,"fast"),("highL",8.,3.,"dry"),("hot",5.,2.,"slow"),("typ",3.,1.,"nom")),
        (5.,2.5,1.25)):
        for ratio,a in ((.50,.20),(.50,.25),(.35,.6),(.5,.6),(.65,.6),(.50,1.47),(.50,1.56)):
            yield row,key,h,r,l,ratio,profile,.8,0.,.99,50.,a
    for row,(key,r,l,profile),h in product(hard_cases(),(
        ("highQ",1.,.5,"fast"),("highL",8.,3.,"dry"),("hot",5.,2.,"slow"),("typ",3.,1.,"nom")),
        (5.,2.5,1.25)):
        for current in (.93,.99):
            yield row,key,h,r,l,.5,profile,1.,0.,current,100.
        yield row,key,h,r,l,.5,profile,.8,0.,.99,0.
        yield row,key,h,r,l,.5,"raw",0.,0.,.99,0.

def exercise(items):
    # Generate each kernel before starting workers. No concurrently written
    # coefficient files or result concatenation in completion order.
    for a in items:stamp(branch(*a[1:5],a[6],not a[0].get("reduced",False)))
    with ThreadPoolExecutor(int(os.getenv("JOBS","4"))) as pool:
        rows=[]
        for i,t in enumerate(pool.map(one,items),1):
            rows.append(t)
            if i%100==0:print(i,len(items),sum(not x["screen"] for x in rows),flush=True)
    return rows
def swept(key):
    c,L,k,l = map(float,key.split("@")[1:])
    return c,L,k,l
for g in (.15,.35,.55,.75,1.):
    name="edge"+str(g)
    catalog[name]=(name,-40,"E912",0.,0.,1.,0.,g,.5)

def foil_trials(full=False):
    # Vary C1401 impedance independently of TDK ESR, ESL and DC bias.
    # Include the routed length, plus a bracket for field extraction and ESL.
    selected=[*hard_cases()[:2],dict(suite="uvlo",line=1457,corner="hot")]
    for a,r,k,pad,c in product(selected,(6.,8.,10.,15.,25.,36.,48.),(.15,.35,.55,.75,1.),(.5,2.,4.),
                         (.2,.4,.5,.55,.6,.65,.7,.8,1.,1.47,1.56)):
        if a["suite"]=="uvlo":
            c={.4:.225,.5:.25,.55:.275,.6:.30,.65:.325,.7:.35,.8:.4,1.:.45,1.47:.6}.get(c,c)
        m="foil@"+"@".join(map(str,(r,10.35,k,pad)))
        if full or (a["line"] in (230,1457) and r in (6.,15.,48.) and k in (.15,.55,1.) and pad in (.5,4.)):
            yield a,m,5.,1.,.5,.6 if a["suite"]=="uvlo" else .5,"fast",.8,0.,.99,50.,c

def edge_cases():
    # Verify the low-input minimum. Force independent local and remote
    # capacitance, unequal sharing, temperature extremes and six return loops.
    for i,(key,r,l,profile),x,I,f in product((1328,1457),
            (("highQ",1.,.5,"fast"),("cold",2.,1.,"fast"),("cold0",1.,.5,"nom"),
             ("highL",8.,3.,"dry"),("hot",5.,2.,"slow"),("typ",3.,1.,"nom")),
            (.4,.5,.6),(.93,.99),(.2,.225,.25,.275,.3,.35,.4,.5,.6,.8,1.,1.56)):
        yield dict(suite="uvlo",line=i,corner="hot"),key,5.,r,l,x,profile,.8,0.,I,50.,f
def junction():
    # Each load point has an explicitly connected bank. The controlled
    # precharge fixture is covered separately in the startup and remote lanes.
    for row in critical:
        if int(row["line"])==1867:continue
        for key,r,l,profile,I,h in (("highQ",1.,.5,"fast",.99,50.),
                                ("highL",8.,3.,"dry",.99,50.),("hot",3.,1.,"nom",.93,50.),
                                ("typ",3.,1.,"nom",.99,500.)):
            yield row,key,5.,r,l,.5,profile,.8,0.,I,h

def rejected():
    for key in ("short","offset","bridge","highQ"):
        for row,c,x in [(hard_cases()[0],.6,.5),(hard_cases()[1],.6,.5),
                        (hard_cases()[0],1.47,.5),(hard_cases()[1],1.56,.5),
                        (hard_cases()[-1],.25,.5),(dict(suite="uvlo",line=1457,corner="hot"),.3,.60)]:
            for h in (5.,2.5,1.25):
                yield dict(row,move=(0. if key in ("short","offset") else 100.)),key,h,1.,.5,x,"fast" if key=="highQ" else "bridge",.80,0.,.99,50.,c

def jumps():
    for key,h,move in product(("highQ","typ","highL"),(10.,5.,2.5,1.25,.625,.3125),
                               (0.,5.,15.,30.,50.,100.,500.)):
        yield dict(hard_cases()[0],move=move),key,h,1.,.5,.50,"fast",.8,0.,.99,50.,.6

def steps():
    # Simultaneous branch ramp controls and dwell perturbations.
    for key,h,edge,amp,share in product(("highQ","typ","highL"),(5.,1.25,.3125),
                     (0.,2.,5.,10.,20.,50.,100.,200.),(.93,.99),(.8,1.)):
        yield hard_cases()[0],key,h,1.,.5,.50,"fast",share,0.,amp,edge,.6

def coincidence():
    for a,cf,x in ((hard_cases()[0],.6,.5),(hard_cases()[1],.60,.5),(hard_cases()[-1],.2,.5),
                   (dict(suite="uvlo",line=1457,corner="hot"),.3,.60),(hard_cases()[2],.20,.50)):
        for (k,r,l,pf),f,v,phase in product((("highQ",1.,.5,"fast"),("highL",8.,3.,"dry"),("hot",5.,2.,"slow")),
                (360000,390000,400000,415000,440000),(4.55,5.10),(0.,.25,.5,.75)):
            yield dict(a,pwm=(f,v,10.,phase)),k,5.,r,l,x,pf,.8,0.,.93,50.,cf

def simultaneous():
    for a,c,x in ((hard_cases()[0],.6,.5),(hard_cases()[1],.6,.5),(hard_cases()[2],.2,.5),
                  (hard_cases()[-1],.2,.5),(dict(suite="uvlo",line=1457,corner="hot"),.3,.60)):
        for (k,r,l,pf),f,e,h in product((("highQ",1.,.5,"fast"),("highL",8.,3.,"dry")),
                (360000,400000,440000),(2.,5.,10.,20.,50.),(1.25,)):
            for v in (4.55,5.1):
                yield dict(a,pwm=(f,v,e,.25)),k,h,r,l,x,pf,.8,0.,.99,50.,c

def paired():
    # Original 300 cases reproduce the near miss of the R151 jumper.
    # Replay each without changing effective capacitance or clock.
    for row,key,h,r,l,x,pf,share,shift,amp,step,c in simultaneous():
        yield row,"bridge" if key=="highQ" else key,h,r,l,x,"bridge" if pf=="fast" else pf,share,shift,amp,step,c

def link():
    # Focused trial on the baseline copper before building the 20 mOhm trial.
    for n in (0.,10.,18.,23.,30.,46.,55.):
        name="F"+str(n)
        ori=layouts["bridge"]
        layouts[name]=ori[:2]+(10.+n,)+ori[3:]
        for i,f,phase in product((1328,1457),(360000,380000,400000,420000,440000),(0.,.25)):
            row=dict(suite="uvlo",line=i,corner="hot",pwm=(f,5.1,50.,phase))
            yield row,"bridge",1.25,1.,.5,.5 if i==1328 else .60,name,.8,0.,.99,50.,.2 if i==1328 else .3

def frequencies():
    for i,f,h in product((1328,1457),range(360000,440001,2000),(5.,1.25)):
        row=dict(suite="uvlo",line=i,corner="hot",pwm=(f,5.1,50.,.25))
        yield row,"highQ",h,1.,.5,.5 if i==1328 else .60,"fast",.8,0.,.99,50.,.2 if i==1328 else .3

def opposed():
    for i,cf,x in ((1328,.35,.4),(1457,.25,.4),(1457,.3,.6),(1457,.20,.4)):
        for g,f,h,ph in product((.55,.75,1.),range(360000,440001,8000),(5.,1.25),(.25,.75)):
            key="foil@"+'@'.join(map(str,(48.,10.35,g,.5)))
            yield dict(suite="uvlo",line=i,corner="hot",pwm=(f,5.1,50.,ph),flip=True),key,h,1.,.5,x,"fast",.8,0.,.99,50.,cf

def mixed():
    # Independent variation of the local 22u, the thin and wide branch,
    # and ceramic sharing at the low-input timing limits.
    for i,r,g,cf,x,j in product((1328,1457),(6.,10.,15.,25.,48.),(.15,.55,.75,1.),(.2,.25,.3,.35),
                             (.4,.5,.6),(0,1)):
        f=(360000,398000)[j]
        start=dict(suite="uvlo",line=i,corner="hot",pwm=(f,5.1,50.,.25))
        key="foil@"+"@".join(map(str,(r,10.35,g,.5)))
        yield start,key,5.,1.,.5,x,"fast",.8,0.,.99,50.,cf

def reduced(seq):
    for row,*rest in seq:
        yield dict(row,reduced=True),*rest
def previous():
    # Run old boards and a frozen-configuration control on new copper.
    for row,key,h,r,l,x,m,*rest in rejected():
        yield row,key,h,r,l,x,"former" if key=="highQ" else m,*rest
def pilot_jumper():
    for row,k,h,r,l,x,name,*rest in paired():
        yield row,k,h,r,l,x,"oldDry" if name=="dry" else name,*rest
layouts["oldDry"]=(210.56,.35,100., (20.,4.),(40.,2.),(120.,12.))

def resistors(low):
    # Shared controls, moved copper, no C161, fixed C1401 upper loss.
    # Explicitly force each link choice to face the same difficult inputs.
    name="R"+str(low)
    ori=layouts["fast"]
    layouts[name]=ori[:2]+(low,)+ori[3:]
    for (i,cf,x),g,f,flip in product(((1328,.35,.4),(1457,.25,.4),(1457,.30,.60),(1457,.20,.4)),
                            (.55,.75,1.),(360000,398000),(True,False)):
        key="foil@"+"@".join(map(str,(48.,10.35,g,.5)))
        yield dict(suite="uvlo",line=i,corner="hot",pwm=(f,5.1,50.,.25),flip=flip),key,5.,1.,.5,x,name,.8,0.,.99,50.,cf

def dampers():
    for m in (18.,45.,63.,95.,114.,142.,169.):
        yield from resistors(m)

def retained():
    for row,*rest in resistors(142.):
        yield row,*rest[:5],"fast",*rest[6:]

def transient():
    # Decouple the WSL inductance from its resistance. Check the
    # antiresonance at high L, low R, plus the reverse combination.
    for row,k,h,r,l,x,pf,share,shift,amp,step,c in simultaneous():
        yield row,k,h,r,l,x,("reactive" if pf=="fast" else "quiet"),share,shift,amp,step,c
    for row,k,h,r,l,x,pf,share,shift,amp,step,c in retained():
        yield row,k,h,r,l,x,"reactive",share,shift,amp,step,c

def charge_move():
    for row,key,h,r,l,x,pf,share,delay,a,edge,c in jumps():
        # Direct jump is deliberately sampled again against the minimum
        # physical handoff, with two independent sets of terminal losses.
        yield row,key,h,r,l,x,pf,share,delay,a,edge,c
        yield row,key,h,r,l,x,"reactive",share,delay,a,edge,c

def slews():
    for row,key,h,r,l,x,pf,share,delay,a,edge,c in steps():
        # No PWM at the pin in this edge test. Controls include
        # zero rise time, which drives L di/dt without a finite bound.
        yield row,key,h,r,l,x,pf,share,delay,a,edge,c

def coarse_checks():
    for i,cf,x in ((1328,.35,.4),(1457,.25,.4),(1457,.30,.60),(1457,.20,.4)):
        for g,f,ph in product((.75,1.),range(360000,440001,4000),(.25,.75)):
            key="foil@"+"@".join(map(str,(48.,10.35,g,.5)))
            yield dict(suite="uvlo",line=i,corner="hot",pwm=(f,5.1,50.,ph)),key,5.,1.,.5,x,"fast",.8,0.,.99,50.,cf

def upper():
    # High-side clock sweep at the opposing antiresonance. Cover
    # 97.02 and 102.96 uF separately, then force lower capacitance.
    for cf,f,h,phase,pr in product((.6,1.,1.47,1.56),(360000,400000,440000),(5.,1.25),(0.,.25,.5,.75),("fast","reactive")):
        z=dict(suite="timing",line=230,corner="fast",pwm=(f,5.1,10.,phase))
        yield z,"foil@6.0@10.35@1.0@0.5",h,1.,.5,.5,pr,.8,0.,.99,50.,cf
    for cf,f,h,phase,pr in product((.6,1.56),(360000,440000),(1.25,),(0.,.25,.5,.75),("fast","reactive")):
        z=dict(suite="timing",line=231,corner="fast",pwm=(f,5.1,2.,phase))
        yield z,"foil@6.0@10.35@1.0@0.5",h,1.,.5,.5,pr,.8,0.,.99,50.,cf


def population(label,point):
    # Separate prior hardware and deliberately excessive load-edge tests.
    # Keep all voltage and timing failures, including on unregulated ports.
    if label in ("archive","jumper","link","damper","reduced","prior tap"):return "earlier model"
    if label=="move" and point["move_ns"]<15.:return "fast precharge control"
    if point["edge_ns"]<10.:return "fast step control"
    return "coupled challenge"


def judge(row):
    # Local buck voltages are measured before R128. B is a load node.
    # Downstream pins retain the DC path budget, including 30 mV for return.
    t=row
    errors=[]
    if not t["screen"]:errors.append("COT")
    for k in "PAST":
        if not 4.9005<=t["lo"+k]<=t["hi"+k]<=5.0995:errors.append(k)
    for k in ("cold_P","cold_C127","cold_T","cold_peak_V"):
        if t[k]>5.0995:errors.append(k)
    if t["loO"]<4.68:errors.append("oil")
    if t["loG"]<4.83:errors.append("GNSS")
    if not 3.53<=t["loX"]<=t["hiX"]<=35.97:errors.append("X")
    if not t["pwm_Hz"] and t["loX"]<4.58:errors.append("X-step")
    if t["dcXmin"]<4.58 or t["dcXmax"]>5.07:errors.append("X-DC")
    if t["loY"]<3.53 or t["hiY"]>5.67:errors.append("Y")
    if t["installed"]:
        if not 4.53<=t["loZ"]<=t["hiZ"]<=5.67:errors.append("supervisor")
        if not 4.53<=t["loW"]<=t["hiW"]<=5.67:errors.append("switch")
    if not (t["enables"]==1 and not t["resets"] and t["cycles"]>=3 and
            .130<=t["min_shunt_mA"]<=t["max_shunt_mA"]<=30 and
            0<t["whole_peak_A"]<=t["delayed_peak_ceiling_A"]<14 and 0<t["loaded_rms_A"]<12 and
            0<t["settled_max_Hz"]<=1.e6 and t["regulated_off_slack_ns"]>=-1.e-4 and
            51+2*t["dt_ns"]<=t["sw_min_ns"]<=t["sw_max_ns"]<=9999-2*t["dt_ns"]):
        errors.append("cycle")
    if not (.023*t["rmsR128"]**2<.1625 and .159*t["rmsR151"]**2<.1625):errors.append("link heat")
    return errors


def summary(rows):
    from collections import Counter
    report=dict(samples=len(rows),cot_misses=sum(not t["screen"] for t in rows),
           faults=sum(bool(t["flags"]) for t in rows),by_reason=dict(Counter(z for t in rows for z in t["flags"].split())))
    for name in ("low_V high_V ripple_mV short_ns cold_peak_V whole_peak_A regulated_off_slack_ns "
            "loP hiP loA hiA loB hiB loO hiO loX hiX loG hiG loS hiS loT hiT loY hiY loZ hiZ loW hiW "
            "rms127 rms128 rms1401 pk127 pk128 pk1401 residual cold_P cold_T cold_C127 dcXmin dcXmax "
            "dcYmin dcYmax rms151 rms152 rms162 rmsR128 pkR128 rmsR151 pkR151 rmsC161 pkC161").split():
        fn=min if name.startswith("lo") or name.endswith("min") or name in ("ripple_mV","short_ns","regulated_off_slack_ns") else max
        report[name]=fn(t[name]for t in rows)
    report["R151_mW"]=159*report["rmsR151"]**2
    report["R128_mW"]=23*report["rmsR128"]**2
    return report


def inspect(label,out):
    for t in out:
        t.update(series=label,group=population(label,t),flags=" ".join(judge(t)))
    a=summary(out)
    print(label,len(out),a["cot_misses"],a["by_reason"],a["ripple_mV"],flush=True)
    return a

def prior():
    for row,_,*rest in upper():
        yield row,"priorTap",*rest



def refined_edges():
    # Worst high- and low-line clock interactions. Repeat selected
    # simultaneous cases with a 0.3125 ns update (6.4 samples per
    # 2 ns ramp) so the fastest switched input is resolved explicitly.
    for i,frac,ratio,slew,phase in ((230,1.56,.5,2.,.5),(231,.6,.5,2.,.25),
                                     (1328,.2,.5,50.,.25),(1457,.3,.6,50.,.25)):
        upper=i<1000
        tap="foil@6.0@10.35@1.0@0.5" if upper else "foil@48.0@10.35@1.0@0.5"
        for f,pf,h in product((360000,400000,440000),("fast","reactive"),(1.25,.3125)):
            job=dict(suite="timing" if upper else "uvlo",line=i,corner="fast" if upper else "hot",
                     pwm=(f,5.1,slew,phase))
            yield job,tap,h,1.,.5,ratio,pf,.8,0.,.99,50.,frac

def inventory():
    # Never use a perturbation run to change the population of the
    # subsequent challenge. R124 is varied only for archived pilot boards.
    return [
        ("archive",8660,72,reduced(previous())),
        ("link",8660,140,reduced(link())),
        ("jumper",8660,300,reduced(pilot_jumper())),
        ("damper",8250,336,reduced(dampers())),
        ("prior tap",8250,224,prior()),
        ("upper",8450,224,upper()),
        ("refined",8450,48,refined_edges()),
        ("core",8450,528,tests()),
        ("opp",8450,528,opposed()),
        ("mixed",8450,960,mixed()),
        ("edges",8450,864,edge_cases()),
        ("junction",8450,584,junction()),
        ("sim",8450,300,simultaneous()),
        ("transient",8450,348,transient()),
        ("driven",8450,600,coincidence()),
        ("frequency",8450,164,frequencies()),
        ("coarse",8450,336,coarse_checks()),
        ("move",8450,252,charge_move()),
        ("steps",8450,288,slews()),
        ("foil",8450,3465,foil_trials(True))]


def main():
    from collections import Counter
    ac=list(acrows())
    err=max(t["max_error_mOhm"] for t in ac if t["kHz"]<=950 and t["h_ns"]==.3125)
    require(len(ac)==4752 and err<.20,"impedance convergence")
    table("checks/regulator/terminals.csv",ac)
    rows=[]
    detail={}
    for label,ohm,count,seq in inventory():
        parts["R124"]=ohm
        cases=list(seq)
        require(len(cases)==count,(label,count,len(cases)))
        sample=exercise(cases)
        detail[label]=inspect(label,sample)
        rows.extend(sample)
        # Preserve each batch in the scratch directory for diagnosis.
        table(work/"results"/(label.replace(" ","-")+".csv"),sample)
    path=work/"results/split.csv"
    table(path,rows)
    pack(path,"checks/regulator/split.csv.gz")
    groups=Counter(t["group"] for t in rows)
    live=[t for t in rows if t["group"]=="coupled challenge"]
    limits=summary(live)
    output("checks/regulator/split-summary.json",dict(operating=limits,series=detail,
           groups=groups,fine_max_mOhm_to_950_kHz=err,ac_samples=len(ac),
           by_group={k:summary([t for t in rows if t["group"]==k]) for k in groups},
           limits="Require finite branch slew, prepared bank, verified parasitics, local DC and PWM measurements on hardware."))
    require(groups=={"earlier model":1072,"fast precharge control":72,
                      "fast step control":204,"coupled challenge":9213},groups)
    require(all(t["installed"] and t["R124_nominal"]==8450 for t in live),"incorrect population")
    bad=[t for t in live if t["flags"]]
    require(not bad,("operating sample",len(bad),bad[:1]))
    prev=detail["archive"]
    require(prev["cot_misses"]==12 and abs(prev["ripple_mV"]-11.3935379822)<1.e-6 and
            prev["short_ns"]==962.5 and prev["hiP"]>5.1049,"early geometry control")
    require(detail["jumper"]["cot_misses"]==1 and detail["link"]["cot_misses"]==2 and
            abs(detail["link"]["ripple_mV"]-12.9922274895)<1.e-6,"link controls")
    require(Counter(t["series_mOhm"] for t in rows if t["series"]=="damper" and not t["screen"])==
            {18.:42,45.:24,63.:9,95.:1},"low resistance sensitivity")
    previous_tap=detail["prior tap"]
    require(previous_tap["by_reason"]=={"P":26} and abs(previous_tap["hiP"]-5.10024754611)<1.e-6 and
            previous_tap["hiA"]<5.0995 and detail["upper"]["hiP"]<5.0995,"probe blind spot")
    require(detail["core"]["cot_misses"]>=1 and detail["move"]["faults"] and
            detail["steps"]["faults"],"negative edge controls")
    print("PASS",len(rows),groups,err,"mOhm",limits)


if __name__=="__main__":
    main()
