"""Independent check of the U151 capacitor banks at the extracted route lengths.

Uses series resistance and a loop-inductance sensitivity per routed mm.
This cannot bound return geometry, inter-branch magnetic coupling, the switch
node, the controller, or the excursion after the first synchronous cycle.
"""
import math
from pathlib import Path
import sys
from itertools import product
import numpy as np
from remote_caps import tree,load,stacks
from results import HOME,require,fitted,read,table,output

P,N=fitted()
out=HOME/"checks/power"
rows=read(out/"U151-capacitors.csv")
cap={p["ref"]:float(p["uF"])for p in rows}
net={p["ref"]:p["net"] for p in rows}
require(len(cap)==27 and all(P[k]["MPN"]==m for k,m in
        [("R153","WSLP0603R0500FEA"),("R155","RNCF0603TKY4K70"),("R156","RNCF0603TKY2K00"),
         ("C201","MCAST32MSB7226KPNA01"),("C204","CL32B106KBJNNNE"),("C801","C0805C106J8RACAUTO")]),
        "3V3 identity")
loads=read(out/"load.csv")
maxi=max(float(r["digital_A"]) for r in loads if r["permitted_sequence"]=="True")
dcs=sorted(float(r["source_DC_V"])for r in read(out/"feedback.csv") if r["applicable"]=="conditional")
lo,hi=dcs
require(maxi==.655 and 3.293<lo<3.294 and 3.406<hi<3.407,"operating points")
# WSLP0603 component TCR 75 ppm/K at 50 mOhm. Stress at 110 ppm/K
# pending lot and construction approval. Stack a high-temperature
# load-life and one reflow shift plus 0.5 percent initial and 125 K.
tol=.050*(.010+.000110*125+.01+.01)+2*.0005
require(.050-tol>.046 and .050+tol<.054,"R153 envelope")
link=[]
for t,a in product((60,85,105,125,155),(.655,.739,.99,2.771,2.841)):
    p=.054*a*a
    rated=.4*min(1.,max((170.-t)/100.,0.))
    link.append(dict(ambient_C=t,current_A=a,continuous_W=p,thermal_screen_W=rated,
                     power_ok=p<=rated,max_drop_mV=a*54,min_mohm=50-tol*1000,max_mohm=50+tol*1000))
require(all(r["power_ok"] for r in link if r["current_A"]<=.99 and r["ambient_C"]<=125)
        and any(not r["power_ok"] for r in link),"R153 stress")
table(out/"R153.csv",link)

# Budget differential capacitance and charge separately. Hold effective
# C at 25 uF per bank. Stress each loss and do not silently omit age.
envelope=[]
for rail in ("3V3_SOURCE","+3V3"):
    group={k:v for k,v in cap.items() if net[k]==rail}
    rated=math.fsum(group.values())
    # KEMET 5%, Taiyo Yuden, TDK and Samsung 10%. Stress small parts at 20%.
    low=sum(v*(.95 if k=="C801" else .90 if v>=2 else .80) for k,v in group.items())
    for temp,age,bias in product((.85,1.),(.70,.85,.90,1.),(.40,.60,.75,.80,.85,.90,.95,1.)):
        eff=low*temp*age*bias
        envelope.append(dict(net=rail,rated_uF=rated,tolerance_low_uF=low,temperature_factor=temp,
           age_factor=age,bias_factor=bias,effective_uF=eff,meets_floor=eff>=25,
           required_bias_retention=25/(low*temp*age),max_charge_uC=1.56*3.46*rated))
table(out/"U151-budget.csv",envelope)
require(sum(r["meets_floor"]for r in envelope) not in (0,len(envelope)),"C floor")
# Compute common-path resistances and inductance sensitivities using actual
# artwork. Model the three large remote capacitors and the U153 input port.
sinks=["C201.1","C204.1","C801.1","U153.1"]
def paths(work):
    geo,_=load(work)
    route=[]
    result={}
    for st,(temp,thin,rs,k,offset) in product(stacks,
        ((-40,False,.046,.2,2.),(25,False,.050,.4,5.),(125,True,.054,.75,15.))):
        w=tree(geo,"+3V3","R153.2",sinks,temp,thin,st)
        local=tree(geo,"3V3_SOURCE","R153.1",["C157.1","C155.1","L151.2"],temp,thin,st)
        for via,base in enumerate(local):
            R=np.zeros((4,4))
            L=np.zeros((4,4))
            for a,b in product(range(4),repeat=2):
                common=[e for e in w[a] if e in w[b]]
                require(common==w[a][:len(common)]==w[b][:len(common)],"routing tree")
                mm=sum(e[3] for e in base+common)
                R[a,b]=rs+.001*sum(e[2] for e in base+common)
                L[a,b]=.001*(offset+mm*k)
                route.append(dict(stack=st,T_C=temp,minimum=thin,source=["C157.1","C155.1","L151.2"][via],
                    from_port=sinks[a],to_port=sinks[b],common_length_mm=mm,
                    rate_nH_mm=k,allowance_nH=offset,nH=L[a,b]*1000,mOhm=R[a,b]*1000))
            result[st,temp,via]=R,L
            for M in (R,L):
                require(np.linalg.eigvalsh(M).min()>0,"positive impedance")
    table(out/"U151-routes.csv",route)
    leaders=[r for r in route if r["from_port"]==r["to_port"] and r["from_port"]!=sinks[-1]]
    print("3V3 capacitor paths",len(route),max(r["nH"] for r in leaders),max(r["mOhm"] for r in leaders))
    require(len(route)==576 and all(2<=r["nH"]<=100 and 46<=r["mOhm"]<=200 for r in leaders),"RLC sweep")
    return result
def impedance(data):
    # Keep the undamped total in stages.py as a control. Add R153 and
    # the dispersive impedance of each actual branch to the phasor model.
    rows=[]
    for key,(R,L) in data.items():
        st,T,k=key
        if k!=1:continue
        for cf,cb,rb,hz in product((.20,1.,1.56),(0.,304.64,680.,1432.08),(.2895,.48,.75),
                        (10,100,1000,10000,40000,100000,360000,440000)):
            s=2j*math.pi*hz*1e-6 # ohms, uF, uH
            n=4 if cb else 3
            # Assign 7.4 uF small bypass to the near branch in this sensitivity.
            caps=np.array([29.4*cf,10.*cf,10.*cf,cb])[:n]
            esr=np.array([.005,.005,.005,rb])[:n]
            z=R[:n,:n]+s*L[:n,:n]+np.diag(esr+1./(caps*s))
            yr=np.linalg.solve(z,np.ones(n)).sum()
            y=yr+1/(.005+1/(46.3*cf*s))
            rows.append(dict(stack=st,T_C=T,factor=cf,bulk_uF=cb,series_ohm=rb,Hz=hz,real_S=y.real,
                apparent_uF=y.imag/s.imag,magnitude_ohm=abs(1/y),phase_deg=np.angle(1/y,deg=True)))
    require(min(r["real_S"]for r in rows)>0 and any(r["apparent_uF"]>1000 for r in rows),"bulk sensitivity")
    table(out/"U151-ports.csv",rows)

def release(R,L,coil,local,remote,near,far,draw,v,hz,ext,split,dc,npts):
    # ODE after load removal. x = [coil current, three branch currents,
    # four capacitor voltages]. K maps inductor to capacitor currents.
    K=np.eye(4)
    K[0,1:]=-1.
    H=np.zeros((4,4))
    H[0,0]=coil
    H[1:,1:]=L[:3,:3]
    G=np.zeros_like(H)
    G[1:,1:]=R[:3,:3]
    E=np.diag([near,far,far,far])*.001
    C=np.diag(1./np.array([local,*(np.array(remote))]))
    B=np.hstack([E@K,np.eye(4)])
    A=np.vstack([-np.linalg.solve(H,np.hstack([G,np.zeros_like(G)])+K.T@B),
                 np.hstack([C@K,np.zeros_like(C)])])
    eig,V=np.linalg.eig(A)
    require(max(eig.real)<0 and np.linalg.cond(V)<1.e6,"multiport poles")
    W=np.linalg.inv(V)
    charge=draw*np.array(split)
    require(abs(charge.sum()-draw)<1.e-8,"load sharing")
    on=(dc+.191*draw)/(v-.10*draw)*1.e6/hz
    ripple=(v-dc-.291*draw)*on/coil
    x=np.array([draw-.5*ripple,*charge,dc+.005,*(dc+.005-G[1:,1:]@charge)])
    worst=np.zeros(4)
    for u,dt in ((v,on+ext/1000),(0.,7.-on-ext/1000)):
        base=np.array([0.]*4+[u]*4)
        t=np.linspace(0,dt,npts+1)
        modes=(W@(x-base))[:,None]*np.exp(eig[:,None]*t)
        worst=np.maximum(worst,(B@base)+(B@V@modes).real.max(axis=1))
        x=base+(V@modes[:,-1]).real
    return worst

def distributed(data):
    peak=[]
    shares={"near":(1.,0.,0.),"write":(.240/.655,.235/.655,.180/.655),"card":(0.,0.,1.)}
    shares["mid"]=(0.,1.,0.)
    for (st,temp,k),(R,L) in data.items():
        for u,e,f,v,sh,ext,d in product((4.352,8.16),(.1,10.),(.1,10.),(4.55,5.1,5.25,5.35,5.5),shares,(0.,250.),("scaled","card weak","near weak","high")):
            vals={"scaled":25.*np.array([29.4,10.,10.])/49.4,"card weak":[17.,6.,2.],"near weak":[11.,7.,7.],
                  "high":[45.864,15.6,15.6]}[d]
            trace=release(R,L,u,25.,vals,e,f,maxi,v,360000,ext,shares[sh],hi,512)
            peak.append(dict(stack=st,T_C=temp,source_index=k,partition=d,C201_group_uF=vals[0],
                        C204_uF=vals[1],C801_uF=vals[2],L_uH=u,src_ESR_mohm=e,bus_ESR_mohm=f,split=sh,
                        vin_V=v,extra_ns=ext,source_V=trace[0],C201_V=trace[1],C204_V=trace[2],C801_V=trace[3],
                        margin_mV=(3.46-max(trace))*1000))
    table(out/"U151-distributed.csv",peak)
    require(len(peak)==46080 and min(r["margin_mV"] for r in peak)>0,"distributed peaks")
    repeats=[]
    for group in shares:
        subset=sorted((r for r in peak if r["split"]==group),key=lambda r:r["margin_mV"])
        for r in subset[:16]:
            R,L=data[r["stack"],r["T_C"],r["source_index"]]
            s=release(R,L,r["L_uH"],25.,[r["C201_group_uF"],r["C204_uF"],r["C801_uF"]],
                      r["src_ESR_mohm"],r["bus_ESR_mohm"],maxi,r["vin_V"],360000,r["extra_ns"],
                      shares[group],hi,8192)
            err=max(abs(a-r[b]) for a,b in zip(s,("source_V","C201_V","C204_V","C801_V"),strict=True))
            require(max(s)<3.46 and err<.00001,(group,err))
            repeats.append(dict(**r,refined_margin_mV=(3.46-max(s))*1000,worst_difference_uV=err*1e6))
    table(out/"U151-refined.csv",repeats)
    print("distributed",len(peak),min(r["margin_mV"] for r in peak),len(repeats),max(r["worst_difference_uV"]for r in repeats))

if __name__=="__main__":
    data=paths(Path(sys.argv[1]).resolve())
    impedance(data)
    distributed(data)
