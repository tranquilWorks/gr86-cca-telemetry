"""Additional divider feedthrough at U804. No averaging of positive or negative peaks.

The independent source is buck/input_edges.py. Solve the 5V_VIN copper at open
circuit and with a known load to recover Zth at the tap without assuming
that it is stiff at frequencies near the monitor-line modes. Restore the
loaded divider via exact complex nodal elimination. Check against the prior
carrier extrema with no cross-branch feedthrough.
"""
from argparse import ArgumentParser
from csv import DictReader
from itertools import product
import sys
from functools import lru_cache
from check import require,save,BASE

N=16384


@lru_cache(None)
def powers(profile,bank,k):
    s=2j*np.pi*k*1000*np.arange(1,N//2)
    # Local, process-isolated Thévenin measurement. A 10 nΩ link
    # preserves the network's terminal inventory for both excitations.
    original=e.network
    def op(g):
        def study(*args):
            links,shunts=original(*args)
            i=links.index(('tap','sense',182000.,0.))
            links[i]=('tap','sense',1e-8,0.)
            # The independent UV shunt also loads PVIN. Retiring
            # 180k/1n changes the reference peaks by about 25 nV.
            shunts[shunts.index(("uvdiv",180e3,0.,1e-9))]=("uvdiv",43200.,0.,5.1e-9)
            shunts=[p for p in shunts if p[0]!='sense']
            shunts.append(('sense',g,0.,0.))
            return links,shunts
        e.network=study
        try:
            return e.impedance(profile,bank,s,8)['tap']
        finally:
            e.network=original
    base=op(1e18)
    ref=op(100.)
    imp=(100.+1e-8)*(base/ref-1.)
    return s,base,imp


def signal(profile,bank,k,r,cm,ct,cn,ca,cb,cx):
    s,base,imp=powers(profile,bank,k)
    a,b,c,d=r
    j=s*1e-12
    ya=1./a+ca*j
    yb=1./b+cb*j
    yc=1./(c+1./(1./d+cn*j))
    yx=cx*j
    ym=ya+yb+cm*j
    yt=yb+yc+ct*j+yx
    det=ym*yt-yb*yb
    mid=(ya*yt+yb*yx)/det
    sense=(ym*yx+ya*yb)/det
    tap=base/(1.+imp*(ya*(1.-mid)+yx*(1.-sense)))
    return tap*sense*(1.+(a+b)/(c+d))


@lru_cache(None)
def inj(k,vin,rise):
    duty,ripple=e.points(vin,.93,k,True)
    return -e.coefficients(duty,ripple,.93,k*1000*np.arange(1,N//2),rise)


@lru_cache(None)
def grid(k):
    lines=[(v,ed) for v,ed in product((8.,6.,6.55,6.69,6.77575,6.81,7.),e.EDGE)]
    rhs=np.vstack([inj(k,v,ed) for v,ed in lines])
    return lines,rhs


def full(r,cm,ct,cn,ca,cb,cx):
    limited=[(-1,),(-1,)]
    for key in product(e.SWEEPS,(.35,1.,1.56),e.FREQ):
        f=key[-1]
        y=signal(*key,r,cm,ct,cn,ca,cb,cx)
        lines,rhs=grid(f)
        z=y*rhs
        samples=np.empty((len(lines),N//2+1),dtype=complex)
        samples[:,(0,-1)]=0.
        samples[:,1:-1]=z
        waves=np.fft.irfft(samples,axis=1)*N
        interp=np.sum(np.abs(z)*(np.pi*np.arange(1,len(y)+1)/N)**2,axis=1)
        for i,bound in enumerate((np.max(waves,axis=1),-np.min(waves,axis=1))):
            q=[j for j,w in enumerate(lines) if (w[0]==8.)==bool(i)]
            j=max(q,key=lambda j:bound[j]+interp[j])
            val=bound[j]+interp[j]
            limited[i]=max(limited[i],(1000*val,*key,*lines[j],1000*interp[j]))
    return limited


def step(r,cm,ct,cn,ca,cb,cx,*,modes=False):
    """Exact internal poles, step sign and ramp delay. pF, ohm, ns."""
    # Capacitances on the first and second arms and a direct input
    # path make charge feedthrough instantaneous in this ideal RC model.
    # Eliminate the 14.3 ohm branch midpoint when its shunt is zero.
    a,b,c,d=r
    g,h,u,v=1./a,1./b,1./c,1./d
    if cn:
        G=np.array([[g+h,-h,0.],[-h,h+u,-u],[0.,-u,u+v]])
        C=np.array([[cm+ca+cb,-cb,0.],[-cb,ct+cb+cx,0.],[0.,0.,cn]])
        E=np.array([ca,cx,0.])
    else:
        G=np.array([[g+h,-h],[-h,h+1./(c+d)]])
        C=np.array([[cm+ca+cb,-cb],[-cb,ct+cb+cx]])
        E=np.array([ca,cx])
    B=E*0.
    B[0]=g
    initial=np.linalg.solve(C,E)
    final=np.linalg.solve(G,B)
    roots,U=np.linalg.eig(1.e3*np.linalg.solve(C,G))
    require((roots>0.).all() and abs(final[1]*(1.+(a+b)/(c+d))-1.)<1.e-10,
        "RC poles and divider value")
    weights=U[1,:]*np.linalg.solve(U,initial-final)
    moment=-sum(weights/roots)/final[1]
    if modes:
        return roots,weights/final[1],float(moment)
    # After division by the slowest exponential the derivative
    # has the form A+B*x+D*x^p on [0,1] with at most one interior
    # extremum. A nonnegative minimum proves a monotone step.
    ix=np.argsort(roots)
    lam=roots[ix]
    coeff=(-roots*weights)[ix]
    points=[coeff[0],sum(coeff)]
    if len(ix)==3 and coeff[1]*coeff[2]<0:
        p=(lam[2]-lam[0])/(lam[1]-lam[0])
        q=-coeff[1]/(p*coeff[2])
        if 0.<q<1.:
            x=q**(1./(p-1.))
            points.append(coeff[0]+coeff[1]*x+coeff[2]*x**p)
    # A 1e-15/ns roundoff allowance can integrate to no more than
    # 1e-15/min(lambda), below 1e-11 across this entire grid.
    require(min(lam)>1.e-4,"pole range")
    if min(points)>=-1.e-15:
        limits=(initial[1],final[1])
    else:
        # If the derivative changes sign, summation by parts bounds
        # the exact step between the extrema of these partial sums.
        limits=np.r_[final[1],final[1]+np.cumsum(weights[ix])]
    # Include both a full upward and downward 65 V step.
    lo=min(min(limits),final[1]-max(limits))
    hi=max(max(limits),final[1]-min(limits))
    tt=np.r_[0.,np.geomspace(1.e-4,1.e4,700)]
    v=final[1]+weights@np.exp(-np.outer(roots,tt))
    return (float(moment),float(65*lo),float(65*hi),
            float(65*min(min(v),final[1]-max(v))),float(min(points)))


def resistors(sign):
    return tuple(v+sg*q for sg,v,q in zip(sign,(1.e5,1.e4,1.e4,14.3),
                 (485.3,23.55,23.55,.22875),strict=True))


def routed():
    with (BASE/"copper-HOLD.csv").open() as f:
        records=list(DictReader(f))
    def node(net,times):
        return next(float(r["wire_budget_pF"]) for r in records
             if r["net"]==net and float(r["fringe_ratio"])==times and float(r["probe_pF"])==0.)
    return (node("/Storage/SD_Interlock/INPUT_MON_MID",1.),
            node("INPUT_MON",1.),node("INPUT_MON",1.5))


def networks():
    anchor=(.3,16.,0.,0.,0.,0.)
    yield 'original',False,anchor
    # Qualify actual joint loading. The old 16…25 pF and 0.3…1.5 pF
    # controls are retained unmodified. Include open feedthrough,
    # representative loads and extreme cases at the same carrier corners.
    for cm,ct,cn in product((.5,1.5),(21.,25.),(0.,1.5)):
        yield "loaded",True,(cm,ct,cn,.10,.12,.005)
    mid,wire,upper=routed()
    for ca in (.05,.09,.10,.125,.2,.30):
        yield "typical-load",ca<=.10,(mid,16.+wire+5.,1.5,ca,.12,.005)
    # Half the typical 3+2 pF input and minimum C811 put pressure on
    # ripple. Upper load + 0.5 pF reserve controls release independently.
    for value in (15.,16.,17.,18.,20.):
        for ca,cb in ((.09,.06),(.10,.12)):
            yield "low-%d"%value,value==16. and ca==.09,(mid,.98*value+wire+2.5,1.5,ca,cb,.005)
        yield "high-%d"%value,False,(1.5,1.02*value+upper+5.5,1.5,.10,.12,.005)
    for cm,ct in ((.3,16.),(.3,21.),(.557,19.6),(.75,19.6),(.5,21.),(1.5,25.),(1.5,26.)):
        yield "midpoint",False,(cm,ct,1.5,.1,.12,.005)
    for ca,cb,cx in ((.1,0.,0.),(.1,.12,0.),(0.,.12,.005),(.1,.12,.01),(.2,.2,.02)):
        yield "opposed",cx<=.005,(.5,21.,1.5,ca,cb,cx)


def solve():
    rows=[]
    for key,(group,selected,caps) in enumerate(networks()):
        for signs in product((-1,1),repeat=4):
            r=resistors(signs)
            cm,ct,cn,ca,cb,cx=caps
            lag,lead=full(r,*caps)
            moment,lo,hi,lo_sample,derivative=step(r,*caps)
            passive=step(r,cm,ct,cn,0.,0.,0.)[0]
            row=dict(index=key,group=group,selected=selected,sign="".join("+" if v>0 else "-" for v in signs),
                 count=1008,R812=r[0],R819=r[1],R813=r[2],R821=r[3],
                 mid_pF=cm,end_pF=ct,return_pF=cn,shunt812_pF=ca,shunt819_pF=cb,
                 direct_pF=cx,delay_ns=moment,extra_delay_ns=moment-passive,
                 step_lower_bound_V=lo,step_upper_bound_V=hi,step_sample_low_V=lo_sample,derivative=derivative)
            for name,p in (("lag",lag),("lead",lead)):
                for k,v in zip(("mV","profile","bank","kHz","line_V","edge_ns","interp_mV"),p,strict=True):
                    row[name+"_"+k]=v if isinstance(v,str) else float(v)
            row.update(late_spare_mV=40.-lag[0],early_spare_mV=42.-lead[0],
                 warning_V=6.78010997951-.008-.001*lag[0],
                 eight_spare_mV=1e3*(8.-7.92211146032)-8.-lead[0],
                 at6V_spare_us=(6.78010997951-.008-.001*lag[0]-6.)/.25-2.2)
            # Numerical roundoff below 1e-11 V is not physical signal.
            if abs(row["step_sample_low_V"])<1.e-11:
                row["step_sample_low_V"]=0.
            rows.append(row)
        print(key,group,*(round(x,5) for x in (
            max(z["lag_mV"] for z in rows[-16:]),max(z["lead_mV"] for z in rows[-16:]),
            min(z["step_lower_bound_V"] for z in rows[-16:]),
            max(z["step_upper_bound_V"] for z in rows[-16:]),
            min(z["step_sample_low_V"] for z in rows[-16:]))),flush=True)
    return rows


def trim(records,emit):
    with (BASE/"monitor-spice-HOLD.csv").open() as stream:
        release=list(DictReader(stream))
    options=[]
    for value in (15,16,17,18,20):
        late=[r for r in records if r["group"]==f"high-{value}"]
        upper=max(float(r["end_pF"]) for r in late)
        ceiling=min(float(r["total_MON_pF"]) for r in release if float(r["total_MON_pF"])>=upper)
        aperture=[r for r in release if float(r["total_MON_pF"])==ceiling
                  and float(r["mid_pF"])<=1.5]
        for shunt in (.09,.10):
            early=[r for r in records if r["group"]==f"low-{value}" and float(r["shunt812_pF"])==shunt]
            require(len(late)==len(early)==16,"fitted all signs")
            lag=max(float(r["lag_mV"]) for r in early)
            lead=max(float(r["lead_mV"]) for r in early)
            options.append(dict(C811_pF=value,shunt812_pF=shunt,shunt819_pF=float(early[0]["shunt819_pF"]),
                   low_pF=float(early[0]["end_pF"]),high_pF=upper,upper_margin_pF=25.-upper,
                   SPICE_bin_pF=ceiling,request_spare_ns=1300.-1.e3*max(float(r["requested_us"]) for r in aperture),
                   race_spare_ns=2200.-1.e3*max(float(r["race_us"]) for r in aperture),
                   lag_mV=lag,lead_mV=lead,late_spare_mV=40.-lag,early_spare_mV=42.-lead,
                   at_8V_spare_mV=(8.-7.92211146032)*1000.-8.-lead))
    selected=[x for x in options if x["C811_pF"]==16 and x["shunt812_pF"]==.09]
    require(len(selected)==1 and min(selected[0][k] for k in
            ("upper_margin_pF","request_spare_ns","race_spare_ns","late_spare_mV","early_spare_mV"))>0.,
            "carrier trade")
    require(any(r["upper_margin_pF"]<0 for r in options) and any(r["request_spare_ns"]<0 for r in options),
            "oversize monitor controls")
    emit("input-feedthrough-trim",options)


def readback(emit):
    with (BASE/"input-feedthrough-HOLD.csv").open() as stream:
        rows=list(DictReader(stream))
    indexed=list(networks())
    require(len(rows)==16*len(indexed),"feedthrough coverage")
    for key,(group,ok,coord) in enumerate(indexed):
        group_rows=rows[16*key:16*key+16]
        for row,sign in zip(group_rows,product((-1,1),repeat=4),strict=True):
            require(row["sign"]=="".join("+" if v>0 else "-" for v in sign),"signs")
            a=float(row["lag_mV"])
            b=float(row["lead_mV"])
            v=6.78010997951-.008-.001*a
            require(a>0. and b>0. and abs(40.-a-float(row["late_spare_mV"]))<1.e-6 and
                abs(42.-b-float(row["early_spare_mV"]))<1.e-6 and
                abs(v-float(row["warning_V"]))<1.e-6 and
                abs((v-6.)/.25-2.2-float(row["at6V_spare_us"]))<1.e-6 and
                abs(69.88853968-b-float(row["eight_spare_mV"]))<1.e-6,"carrier marginals")
            require(int(row["index"])==key and row["group"]==group and int(row["count"])==1008
                    and row["selected"]==str(ok),"feedthrough coordinates")
            names="mid_pF end_pF return_pF shunt812_pF shunt819_pF direct_pF R812 R819 R813 R821"
            require(all(abs(float(row[k])-target)<1.e-6 for k,target in
                     zip(names.split(),(*coord,*resistors(sign)),strict=True)),"feedthrough components")
    # Use the independent radial solve as the reference with the new
    # capacitances removed, including all sixteen signs in every check.
    with (BASE.parent/"buck"/"watch-pickup-HOLD.csv").open() as stream:
        ref={(r["sign"],r["direction"]):float(r["bound_mV"]) for r in DictReader(stream)
             if (float(r["mid_pF"]),float(r["sense_pF"]),float(r["return_pF"]))==(.3,16.,0.)}
    for r in rows[:16]:
        for col,name in (("lag_mV","late"),("lead_mV","early")):
            require(abs(float(r[col])-ref[(r["sign"],name)])<1.e-5,"tap impedance independent replay")
    used=[r for r in rows if r["selected"]=="True"]
    require(used and all(float(r["lag_mV"])<40. and float(r["lead_mV"])<42. and
          float(r["extra_delay_ns"])<1.e-6 and float(r["step_lower_bound_V"])>=-1.e-9 and
          float(r["step_upper_bound_V"])<5.50 for r in used),"feedthrough screening box")
    require(any(float(r["lag_mV"])>40. for r in rows) and
            any(float(r["lead_mV"])>42. for r in rows),"feedthrough omitted adversity")
    trim(rows,emit)
    print("Admitted terminal cases",len(used),"largest mV lag / lead",
          *(max(float(r[k]) for r in used) for k in ("lag_mV","lead_mV")))


if __name__=="__main__":
    ap=ArgumentParser(description=__doc__)
    ap.add_argument("--write",action="store_true")
    ap.add_argument("--readback",action="store_true")
    args=ap.parse_args()
    require(not(args.write and args.readback),"mode")
    if not args.readback:
        import numpy as np
        sys.path.insert(0,str(BASE.parent/"buck"))
        import input_edges as e
        save("input-feedthrough",solve(),args.write)
    readback(lambda n,d:save(n,d,args.write))
