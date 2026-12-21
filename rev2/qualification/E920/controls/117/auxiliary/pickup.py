"""Seven branch current model. Reference-point transformation of extracted copper."""
from pathlib import Path
from itertools import product
import csv
from functools import lru_cache
from hashlib import sha256
from collections import defaultdict
from concurrent.futures import ProcessPoolExecutor
from argparse import ArgumentParser
from report import HERE,require,table
from limits import LINK_MIN,LINK_MAX,FMIN,FMAX,FSW_KHZ
from tempfile import TemporaryDirectory
import subprocess,sys

from experiment import trial,network
from witness import solve,loop_ok
from crossed import batches
from frequency import linearize

def cpp():
    # Keep the historical controller exactly equal. Add local current
    # branches C156 and C157, C155 as the reference, R155 pickup and
    # the physical endpoints. This overlay fails if an anchor changes.
    src=(HERE/'pcmc.cpp').read_text()
    def patch(s,t):
        nonlocal src
        assert src.count(s)==1,s
        src=src.replace(s,t)
    patch('constexpr int N=6;', 'constexpr int N=7;')
    patch('double feedback_scale=', 'Vec pre{},preL{},post{},postL{},pick{},pickL{};double bias=0;double feedback_scale=')
    patch('throw runtime_error("invalid divider");','''throw runtime_error("invalid divider");
            for(auto *v:{&pre,&preL,&post,&postL,&pick,&pickL})for(auto &a:*v) extra_columns>>a;
            if(!(extra_columns>>bias))throw runtime_error("missing tap");''')
    patch('n=old?6:(c[4]>0?5:4);','if(old)throw runtime_error("unexpected legacy model");n=7;')
    patch('H[0][0]=coil;', 'H[0][0]+=coil;')
    patch('es*(j==0?.4:1.)','es*((j==0 || j>=5)?1.2:1.)')
    patch('el*(j==0?.4:1.)','el*((j==0 || j>=5)?1.2:1.)')
    patch('double ib=0,charging=0;', 'double ib=0,charging=0,pre=0,post=0,pick=0;')
    patch('if(c[j]<=0)throw runtime_error("nonpositive bank");','''if(j==4 && !c[j]){
                if(base[j] || delta[j])throw runtime_error("off-state load");
                c[j]=1;inv[j][j]=1;
                continue;
            }
            if(c[j]<=0)throw runtime_error("nonpositive bank");''')
    patch('double e=ref-m.u[0];','''m.pre=m.u[0];
        m.post=m.u[0];
        m.pick=m.u[0]-bias;
        for (int k=0;k<n;++k) {
            m.pre+=pre[k]*x.i[k]+preL[k]*z.i[k];
            m.post+=post[k]*x.i[k]+postL[k]*z.i[k];
            m.pick+=pick[k]*x.i[k]+pickL[k]*z.i[k];
        }
        double e=ref-m.pick;''')
    patch('x.v.fill(ref);','''double initial=ref+bias;
            for(int k=0;k<n;++k)initial-=pick[k]*x.i[k];
            x.v.fill(initial);''')
    patch('double hhi=', 'double prelo=9,prehi=-9,postlo=9,posthi=-9,picklo=9,pickhi=-9;double hhi=')
    patch('if(t>=first-25.){','''if(t>=first-25.){
                    prelo=min({prelo,startv.pre,endv.pre});
                    prehi=max({prehi,startv.pre,endv.pre});
                    postlo=min({postlo,startv.post,endv.post});
                    posthi=max({posthi,startv.post,endv.post});
                    picklo=min({picklo,startv.pick,endv.pick});
                    pickhi=max({pickhi,startv.pick,endv.pick});''')
    patch('double fb=startv.u[0]/ref;', 'double fb=startv.pick/ref;')
    patch('fb-=2.3547*(ref-startv.u[0]-x.feed)/ref;', 'fb-=(feedback_scale-1.)*(ref-startv.pick-x.feed)/ref;')
    patch('<<plateau_high<<', """<<plateau_high<<','<<prelo<<','<<prehi<<','<<postlo<<','<<posthi<<','<<picklo<<','<<pickhi
        <<','<<lo[5]<<','<<hi[5]<<','<<lo[6]<<','<<hi[6]<<""")
    patch('plateau_high_V','plateau_high_V,prelo,prehi,postlo,posthi,picklo,pickhi,c156lo,c156hi,c157lo,c157hi')
    return src


SOURCE="R153.1 C155.1 C156.1 C157.1 C158.1 R155.1".split()
REMOTE="C201.1 C204.1 C801.1".split()
TERMINALS=("pre","source","c156","c157","post")
BRANCH=(-1,0,0,0,-1,2,3)
SIGN=(1,-1,-1,-1,0,-1,-1)


@lru_cache(maxsize=1)
def mesh():
    out={}
    with (HERE/'source-mesh-HOLD.csv').open() as f:
        for r in csv.DictReader(f):
            k=r["net"],r["port1"],r["port2"],float(r["mesh_mm"])
            require(k not in out,k)
            out[k]=r
    for (n,i,j,h),record in out.items():
        rev=out[n,j,i,h]
        for field in ("mOhm","sheet_nH"):
            require(record[field]==rev[field],"reciprocity")
    return out


def read(net,ports,h,field):
    rows=mesh()
    return [[float(rows[net,i,j,h][field]) for j in ports] for i in ports]


def centered(z,p,scale):
    # The finite-volume source is L151.2. Re-reference all voltage
    # differences to C155.1. A branch injects +I at L151.2, -I at
    # R153.1, -I at C156/C157 or no current for a downstream branch.
    def val(i,j):
        return z[i][j]*scale*.001 if i>=0 and j>=0 else 0.
    return [SIGN[k]*(val(p,b)-val(1,b)-val(p,1)+val(1,1)) for k,b in enumerate(BRANCH)]


def addmatrix(z,scale):
    return [[SIGN[j]*v for v in centered(z,branch,scale)] for j,branch in enumerate(BRANCH)]


def model(info,mode,factor,copper,grid=.04,remote="historic"):
    # Copper, °C, ESR and ACR are separate knobs. Coarse line stress is
    # independent of the planar proxy. No charge or impedance credit from
    # local 100 nF C158. The very light divider is a transfer measurement.
    r=read("3V3_SOURCE",SOURCE,grid,"mOhm")
    if mode=="line":
        lengths=[21.25,5.46,10.56,15.66,18.2,20.15]
        h=[[min(a,b) for b in lengths] for a in lengths]
    else:
        require(mode=="sheet",mode)
        h=read("3V3_SOURCE",SOURCE,grid,"sheet_nH")
    R=addmatrix(r,copper)
    H=addmatrix(h,factor)
    rp=[centered(r,i,copper) for i in (-1,0,5)]
    lp=[centered(h,i,factor) for i in (-1,0,5)]
    series=info["series_mOhm"]*.001
    oldr,oldh=network(info["T_path_C"],info["source"],series)
    if remote=="mesh":
        remote_factor=factor if mode=="sheet" else 2.
        rx=read("+3V3",REMOTE,.05,"mOhm")
        lx=read("+3V3",REMOTE,.05,"sheet_nH")
    bridge=read("3V3_SERIES",["R177.1"],.04,"sheet_nH")[0][0]
    for i,j in product(range(1,4),repeat=2):
        if remote=="mesh":
            R[i][j]+=series+.001*rx[i-1][j-1]*copper
            H[i][j]+=.001*(lx[i-1][j-1]+bridge)*remote_factor
        else:
            R[i][j]+=oldr[i][j]
            H[i][j]+=oldh[i][j]+.001*bridge
    return R,H,rp,lp


def stimulus(label,params,mode="sheet",factor=1.,copper=1.,bias=.000025,grid=.04,remote="historic"):
    info,line=trial(label,shaped=True,fitted=True,**params)
    R,H,rp,lp=model(info,mode,factor,copper,grid,remote)
    values=line.split()
    require(len(values)==120 and info["old"]==0,"parameter signature")
    output=values[:28]
    for block in range(3):
        n=28+6*block
        arr=[float(x) for x in values[n:n+5]]+[0.,0.]
        if block==0:
            arr[0]=arr[5]=arr[6]=arr[0]/3.
        output.extend(arr)
    for z in (R,H):
        for row in z:
            output.extend(row)
    output.extend(values[-2:])
    for i in range(3):
        output.extend(rp[i])
        output.extend(lp[i])
    output.append(bias)
    info.update(shape=mode,sheet_scale_or_line_nH_mm=factor,copper_scale=copper,
                FB_error_V=bias,source_mesh_mm=grid,remote=remote)
    return info," ".join(map(str,output))


def guards(rows):
    for row in rows:
        for side,key,limit,sign in (("lo","low",3.25,1.),("hi","high",3.46,-1.)):
            worst,tap=min((sign*(row[pad+("_" if pad=="source" else "")+side]-limit)*1.e3-5.,pad)
                          for pad in TERMINALS)
            row[key+"_pad"]=tap
            row[key+"_mV"]=worst
        row["all_pads"]=min(row["low_mV"],row["high_mV"])>0 and row["admitted"]


def transfers(info,matrices):
    # Independently solve all branch voltages using complex impedances.
    # C155 voltage is the current residual after charging each branch.
    # Solve v(k)=Zk*Ik by eliminating five currents at unit input drive.
    r,h,rp,lp=matrices
    cs=info["local_uF"]/3.
    remote=info["remote_uF"]/60.4
    cap=[28.4*remote,22.*remote,10.*remote,cs,cs]
    ports=(1,2,3,5,6)
    def response(s):
        common=(info["ESR_mOhm"]+s*info["ESL_nH"])*.001
        local=1.2*common+1/(s*cs)
        z=[(1.2 if k>=5 else 1.)*common+1/(s*c) for k,c in zip(ports,cap)]
        if info["SD_uF"]:
            card=info["series_SD_ohm"]+s*.005+common+1/(s*info["SD_uF"])
            z[2]=1/(1/z[2]+1/card)
        # Matrix = line impedances plus differential local capacitor
        # currents K.T @ Zcaps @ K. Independent of the time solver.
        a=[[r[j][k]+s*h[j][k]+local+(z[i] if k==j else 0.) for k in ports]
            +[local-r[j][0]-s*h[j][0]] for i,j in enumerate(ports)]
        for i in range(len(ports)):
            pivot=a[i][i]
            require(abs(pivot)>1e-13,"AC pivot")
            a[i]=[v/pivot for v in a[i]]
            for j in range(len(ports)):
                if i!=j:
                    k=a[j][i]
                    a[j]=[u-k*v for u,v in zip(a[j],a[i])]
        x=[1.,a[0][-1],a[1][-1],a[2][-1],0.,a[3][-1],a[4][-1]]
        v=local*(1.-sum(x[1:]))
        def readout(k):
            return v+sum(q*(a+s*b) for q,a,b in zip(x,rp[k],lp[k]))
        return readout(0),readout(2)
    return response


def groups():
    # A disconnected or stale terminal set cannot silently fall back
    # to the historic surrogate and still admit a candidate.
    for key in ("mOhm","sheet_nH"):
        require(min(q for row in read("+3V3",REMOTE,.05,key) for q in row)>0,"open remote")
    return ["historic","mesh"]


def settings():
    # Actual narrow and wide mesh. Extra L and the independent line
    # approximation stay visible even when a clock candidate fails.
    return (("sheet",1.),("sheet",2.),("sheet",4.),
            ("line",.05),("line",.2),("line",.4),("line",.75))


def command(t,sign,v=5.1,f=FMIN,coil=4.352,bank=8.,r=LINK_MIN,
            esr=.001,esl=.00025,p=.55,cf=323.4,dt=.010,**kwargs):
    return dict(temperature=t,vin=v,level=sign,freq=f,L=coil,card=bank,
                cff=cf,esr=esr,esl=esl,link=r,dt=dt,
                kind="simultaneous" if bank else "standby",source="C157.1",phase=p,
                pulses=1,hold=1000.,**kwargs)


def motions():
    # Worst low storage. R177 bypass retained as direct control. Cross
    # card load, copper, clock, temperature, ESL, ESR and step phasing.
    for (mode,k),link,clock,dc,esr,esl,phase,bank in product(
            settings(),(.092,LINK_MIN),(450.,490.,500.,550.,700.,775.),(-1,1),
            (.001,.01),(.00025,.002),(.10,.55),(8.,34.476)):
        label="bypass" if link<LINK_MIN else "cold"
        opts=command(-40,dc,f=clock,bank=bank,r=link,esr=esr,esl=esl,p=phase)
        yield label,opts,mode,k,.542
    for (mode,k),t,v,L,link,bank,dc,copper in product(
            (("sheet",1.),("sheet",2.),("line",.2),("line",.4)),
            (-40,125),(4.55,5.1),(4.352,8.16),(LINK_MIN,LINK_MAX),
            (0.,8.,12.,34.476),(-1,1),(.4,1.1)):
        opts=command(t,dc,v=v,coil=L,bank=bank,r=link,esr=.001 if dc<0 else .010,p=.55 if dc<0 else .1)
        yield "corners",opts,mode,k,copper
    for (mode,k),clock,dc,phase,esr in product(
            (("sheet",2.),("line",.2),("line",.4)),(450.,490.,500.,575.55,618.431372549,700.,775.),
            (-1,1),range(20),(.001,.010)):
        opts=command(-40,dc,f=clock,esr=esr,p=phase/20.)
        yield "phase",opts,mode,k,.542


    # Disturbances at U801 inrush and prior to an actual card insertion.
    # Entire 244 mA upstream current demand is applied in 100 ns. No
    # capacitor credit for the isolated side until power is established.
    for (mode,k),t,link,clock,dc,esr,phase,cb in product(
            (("sheet",2.),("line",.2),("line",.4)),(-40,125),(LINK_MIN,LINK_MAX),
            (450.,490.,500.,775.),(-1,1),(.001,.010),(.1,.5),(38.,94.848)):
        opts=command(t,dc,f=clock,r=link,esr=esr,p=phase,bank=0.,cb=cb)
        yield "inrush",dict(opts,kind="start-peak"),mode,k,.542 if t<0 else 1.


def curves():
    for (mode,k),t,link,bank,f,L,sign in product(
             settings(),(-40,125),(LINK_MIN,LINK_MAX),(0.,12.,34.476),
             (450.,490.,500.,700.,775.),(4.352,5.44,8.16),(-1,1)):
        opts=command(t,sign,v=4.55,f=f,coil=L,bank=bank,r=link,cf=336.6)
        yield "AC",opts,mode,k,1. if t>0 else .542


def emit_rows(source,remote):
    for i,(kind,opts,mode,k,copper) in enumerate(source):
        tag=kind+str(i)
        # Independently add hostile reference offsets to both polarity tests.
        bias=.000250*opts["level"]
        yield tag,kind,(opts,mode,k,copper,bias,.04,remote)


def run_step(job):
    exe,items=job
    samples=[]
    for tag,kind,parameters in items:
        info,line=stimulus(tag,*parameters)
        info["family"]=kind
        samples.append((info,line))
    values=solve(exe,samples)
    guards(values)
    return values


def run_ac(tag,kind,parameters,resolution=350):
    opts,mode,k,copper,bias,grid,remote=parameters
    info,_=trial(tag,shaped=True,fitted=True,**opts)
    mats=model(info,mode,k,copper,grid,remote)
    load=info["high_A"]
    # DC loss raises the winding voltage above the divider takeoff.
    delta=read("3V3_SOURCE",SOURCE,grid,"mOhm")[0][5]*copper*.001*load+bias
    resp,_=linearize(dict(info,ref_V=info["ref_V"]+delta),load,resolution,ports=transfers(info,mats))
    return dict(info,shape=mode,sheet_scale_or_line_nH_mm=k,copper_scale=copper,
                FB_error_V=bias,source_mesh_mm=grid,remote=remote,family=kind,
                winding_correction_mV=1000*delta,**resp,all_pads=loop_ok(resp))


def consistency(exe):
    from frequency import total_y
    from witness import simulator
    rows=[]
    for card in (0.,8.,34.476):
        opts=command(-40,1,bank=card)
        info,base=trial("control",shaped=True,fitted=True,**opts)
        r,h,rp,lp=model(info,"sheet",0.,0.)
        distributed,line=stimulus("control",opts,"sheet",0.,0.,0.)
        # Eliminate the short additional R177 join's inductance only
        # for this algebraic limit case.
        x=line.split()
        for j,k in product((1,2,3),repeat=2):
            h[j][k]=network(-40,"C157.1",LINK_MIN)[1][j][k]
            x[28+21+49+7*j+k]=str(h[j][k])
        with TemporaryDirectory() as tmp:
            single=solve(simulator(Path(tmp)),[(info,base)])[0]
        split=solve(exe,[(distributed," ".join(x))])[0]
        du=max(abs(single[name]-split[name]) for name in ("source_lo","source_hi","C801_lo","C801_hi"))
        probe=transfers(info,(r,h,rp,lp))
        dz=max(abs(v-1/total_y(info,s)) for s in (.001j,.01j,.1j,1j) for v in probe(s))
        require(dz<1e-10 and du<1e-6,"distributed zero-foil reduction")
        rows.append(dict(card_uF=card,delta_V=du,delta_ohm=dz))
    return rows


def summarize(records,domain,write):
    strata=defaultdict(list)
    for r in records:
        key=r["family"],r["remote"],r["shape"],r["sheet_scale_or_line_nH_mm"],r["f_kHz"]
        strata[key].append(r)
    limits={}
    worst={}
    summary=[]
    metrics=("low_mV","high_mV","U202_hold_mV","lower_guard_mV","upper_guard_mV") if domain=="step" else (
             "phase_margin_deg","gain_margin_dB","sample_reserve")
    for key,group in sorted(strata.items()):
        family,remote,shape,k,clock=key
        fitted=(family!="bypass" and FMIN<=clock<=FMAX and k<=(2. if shape=="sheet" else .2))
        digest=sha256()
        for r in group:
            digest.update((",".join(format(v,".10g") if isinstance(v,float) else str(v)
                           for v in r.values())+"\n").encode())
        count=sum(not r["all_pads"] for r in group)
        row=dict(group=family,remote=remote,shape=shape,sheet_scale_or_line_nH_mm=k,f_kHz=clock,
                 fitted=fitted,cases=len(group),misses=count,sha256=digest.hexdigest())
        for metric in metrics:
            valid=[r for r in group if r[metric]!=""]
            if not valid:
                row[metric]=row[metric+"_id"]=""
                continue
            low=min(valid,key=lambda x:x[metric])
            row[metric]=low[metric]
            row[metric+"_id"]=low["id"]
            if fitted and (metric not in worst or low[metric]<worst[metric][metric]):
                worst[metric]=low
            if metric in metrics[:2] or (fitted and count):
                limits[low["remote"],low["id"]]=low
        summary.append(row)
    fitted=[r for r in summary if r["fitted"]]
    for w in worst.values():
        limits[w["remote"],w["id"]]=w
    table("pickup-"+domain+"-limits",list(limits.values()),write)
    table("pickup-"+domain,summary,write)
    print(domain,len(records),"fitted",sum(d["cases"] for d in fitted),"unresolved",
          sum(d["misses"] for d in fitted),
          [(m,r[m],r["id"],r["remote"]) for m,r in worst.items()],flush=True)
    return worst,summary


def readback():
    def load(name):
        with (HERE/("pickup-"+name+"-HOLD.csv")).open() as f:
            return list(csv.DictReader(f))
    for domain,factory in (("step",motions),("ac",curves)):
        counters=defaultdict(int)
        for remote in groups():
            for mode,opt,shape,k,_ in factory():
                counters[mode,remote,shape,k,round(opt["freq"],5)]+=1
        refs={(row["remote"],row["id"]):row for row in load(domain+"-limits")}
        rows=load(domain)
        for d in rows:
            shape=d["shape"]
            k=float(d["sheet_scale_or_line_nH_mm"])
            clk=float(d["f_kHz"])
            key=d["group"],d["remote"],shape,k,round(clk,5)
            require(counters.pop(key)==int(d["cases"]) and len(bytes.fromhex(d["sha256"]))==32,key)
            selected=d["group"]!="bypass" and FMIN<=clk<=FMAX and k<=(2. if shape=="sheet" else .2)
            require((d["fitted"]=="True")==selected,"exclusion "+str(key))
            if selected:
                require(int(d["misses"])==0,key)
                columns=(("low_mV",0.),("high_mV",0.)) if domain=="step" else (
                    ("phase_margin_deg",45.),("gain_margin_dB",6.))
                for col,cut in columns:
                    rid=d[col+"_id"]
                    r=refs[d["remote"],rid]
                    require(d[col]==r[col] and float(d[col])>=cut and r["all_pads"]=="True",key)
        require(not counters,"missing groups")
        print("Routed",domain,"required",
               sum(int(d["cases"]) for d in rows if d["fitted"]=="True"),"of",sum(int(d["cases"]) for d in rows))
        if domain=="step":
            require(any(int(d["misses"]) for d in rows if d["group"]=="bypass")
                 and any(int(d["misses"]) for d in rows if d["shape"]=="line"
                         and float(d["sheet_scale_or_line_nH_mm"])==.75),"foil adversaries")
    tests=load("resolution")
    require(len(tests)==8 and all(d["passed"]=="True" and abs(float(d["delta"]))<.08 for d in tests),
            "resolution")
    require(len(load("reduction"))==3 and all(abs(float(d["delta_V"]))<1e-6 and
             abs(float(d["delta_ohm"]))<1e-10 for d in load("reduction")),"zero-foil limit")


def main():
    p=ArgumentParser(description=__doc__)
    p.add_argument("--write",action="store_true")
    p.add_argument("--jobs",type=int,default=3,choices=range(1,6))
    p.add_argument("--readback",action="store_true",help="coverage, row and margin checks only")
    args=p.parse_args()
    if args.readback:
        require(not args.write,"writing requires fresh calculations")
        readback()
        return
    with TemporaryDirectory() as tmp:
        w=Path(tmp)
        (w/"split.cpp").write_text(cpp())
        exe=w/"split"
        subprocess.run(["g++","-O3","-std=c++17","-ffp-contract=off",str(w/"split.cpp"),"-o",exe],check=True)
        table("pickup-reduction",consistency(exe),args.write)
        detail=[]
        all_rows=[]
        for domain,factory in (("step",motions),("ac",curves)):
            stimuli=[v for remote in groups() for v in emit_rows(factory(),remote)]
            if domain=="step":
                with ProcessPoolExecutor(args.jobs) as pool:
                    records=[r for part in pool.map(run_step,((exe,g) for g in batches(stimuli,16))) for r in part]
            else:
                records=[run_ac(*stim) for stim in stimuli]
            require(len(records)==len(stimuli),"missing stimuli")
            worst,summary=summarize(records,domain,args.write)
            all_rows.extend(summary)
            by_key={(stim[2][-1],stim[0]):stim for stim in stimuli}
            for col,row in worst.items():
                tag,kind,parameters=by_key[row["remote"],row["id"]]
                if domain=="step":
                    opts,*other=parameters
                    refined=run_step((exe,[(tag,kind,(dict(opts,dt=.0025),*other))]))[0]
                else:
                    refined=run_ac(tag,kind,parameters,2800)
                detail.append(dict(domain=domain,metric=col,id=tag,remote=row["remote"],
                        coarse=row[col],refined=refined[col],delta=refined[col]-row[col],passed=refined["all_pads"]))
        table("pickup-resolution",detail,args.write)
        require(all(d["passed"] and abs(d["delta"])<.08 for d in detail),"refinement")
        require(all(r["misses"]==0 for r in all_rows if r["fitted"]),"routed screening")
        require(any(r["misses"] for r in all_rows if r["shape"]=="line" and r["sheet_scale_or_line_nH_mm"]==.75),
                "severe inductance control")
        readback()
        print("Conditional copper estimates only. Retain all bench gates and both holds.")


if __name__=="__main__":
    main()
