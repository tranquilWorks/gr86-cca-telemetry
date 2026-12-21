"""Challenge oscillator slew, controller uncertainty and practical passive changes.

The injected modulation is deliberately independent of TI's unpublished
sequence. This script does not modify the fixed-clock acceptance deck.
"""
from argparse import ArgumentParser
from collections import defaultdict
from concurrent.futures import ProcessPoolExecutor
from hashlib import sha256
from itertools import product
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory
from report import require,table
from limits import FSW_KHZ,LINK_MIN,LINK_MAX
from spread import pulsed
from pickup import run_step,run_ac,command
from crossed import batches

# The step-at-load profile is held high through equilibration, then changes
# target completely. Other tests retain the full ±5% command but limit the
# transition speed. No credit is taken for a smooth actual waveform.
SLEW=(.00125,.0025,.005,.01,.025,.05,.10)
PATTERNS={2:"flip2",4:"flip8",6:"flip32",7:"flip64",8:"uniform",9:"binary",11:"load-step"}


def source():
    original=pulsed()
    pivot='double relative=1.+amplitude*modulation;'
    require(original.count(pivot)==1 and original.count('int tick=0;')==1,"modulation anchors")
    return original.replace('int tick=0;', '''int tick=0;
        double applied=0.,slew=0.;
        double caps[]={.00125,.0025,.005,.01,.025,.05,.10};
        int option=name[3]-'0';
        if(option<0 || option>=7)throw runtime_error("invalid slew");
        ''').replace(pivot,'''double target=amplitude*modulation;
        if(tick==0)applied=target;
        double change=max(-caps[option],min(caps[option],target-applied));
        applied+=change;
        slew=max(slew,abs(change));
        double relative=1.+applied;''').replace("<<high_clock<<","<<high_clock<<','<<slew<<").replace(
                   "maximum_clock_kHz,prelo","maximum_clock_kHz,maximum_slew,prelo")


def variants():
    yield "fitted",{}
    for local,remote in ((42,38),(47,38),(50,38),(60,38),(44,34),(50,28),(40,42),(40,48)):
        yield f"bank-{local}-{remote}",dict(cs=float(local),cb=float(remote))
    for rr in (.135,.150,.180):
        yield f"link-{round(rr*1000)}",dict(r=rr)
    for life in (.0005,0.):
        yield f"aging-{round(life*1e6)}",dict(age=life)
    for edge in (1.,4.):
        yield f"edge-{edge:g}",dict(edge=edge)
    for coil in (5.44,6.8,8.16):
        yield f"coil-{coil:g}",dict(coil=coil)
    for gain,ramp in product((10.,12.,14.,16.),(.20,.35,.50)):
        yield f"controller-{gain:g}-{ramp:g}",dict(gain=gain,ramp=ramp)
    for c in (220.,270.,390.,560.):
        yield f"lead-{round(c)}",dict(cf=.98*c)


def plan():
    groups=[(label,terms,516.,6) for label,terms in variants()]
    groups.extend(("slew",{},f,k) for f,k in product((516.,FSW_KHZ,738.),range(7)))
    index=0
    for (label,terms,f,k),scale,profile,sg,es in product(
            groups,("F","S"),PATTERNS,(-1,1),(.001,.010)):
        params=command(-40,sg,**dict(dict(f=f,r=LINK_MIN,esr=es,esl=.00025,p=.5,
                       bank=8.,coil=4.352,cf=323.4),**terms))
        name="W"+chr(65+profile)+scale+str(k)+"_"+str(index)
        index+=1
        key=label,f,k,scale
        yield key,(name,label,(params,'sheet',2.,.542,.00025*sg,.04,'mesh'))


def summarize(exe,jobs,write):
    specs=list(plan())
    samples=[opt for _,opt in specs]
    by_id={r[0]:r for r in samples}
    with ProcessPoolExecutor(jobs) as pool:
        values=[r for block in pool.map(run_step,((exe,g) for g in batches(samples,16))) for r in block]
    groups=defaultdict(list)
    for (key,(name,_,_)),result in zip(specs,values,strict=True):
        require(result['id']==name and result['maximum_slew']<=SLEW[key[2]]+1e-9,"slew mapping")
        groups[key].append(result)
    out=[]
    critical={}
    for (name,f,k,scale),rows in sorted(groups.items()):
        require(len(rows)==28,"profile coverage")
        digest=sha256()
        for t in rows:
            digest.update((",".join(format(x,".10g") if isinstance(x,float) else str(x)
                                     for x in t.values())+"\n").encode())
        data=dict(trial=name,center_kHz=f,slew_limit_pct=SLEW[k]*100,
              ramp="scaled" if scale=="S" else "fixed",cases=len(rows),
              misses=sum(not r["all_pads"] for r in rows),sha256=digest.hexdigest(),
              fmin_kHz=min(r["minimum_clock_kHz"] for r in rows),
              fmax_kHz=max(r["maximum_clock_kHz"] for r in rows),
              achieved_pct=100*max(r["maximum_slew"] for r in rows))
        for metric in ("low_mV","high_mV","unity_recovery_mV","U202_hold_mV"):
            w=min(rows,key=lambda r:r[metric])
            data[metric],data[metric+"_id"]=w[metric],w["id"]
            code=("slew" if name=="slew" else name.split("-")[0],metric,scale)
            if code not in critical or critical[code][metric]>w[metric]:
                critical[code]=w
        out.append(data)
    limits=[]
    for (group,metric,scale),coarse in sorted(critical.items()):
        tag,kind,(params,*args)=by_id[coarse["id"]]
        fine=run_step((exe,[(tag,kind,(dict(params,dt=.0025),*args))]))[0]
        limits.append(dict(family_name=group,metric=metric,ramp=scale,coarse=coarse[metric],
                           refined=fine[metric],resolution_delta=fine[metric]-coarse[metric],**fine))
    table("modulation",out,write)
    table("modulation-refined",limits,write)
    for name in ("fitted","controller-14-0.35","slew"):
        selected=[d for d in out if d["trial"]==name]
        print(name,sum(d["cases"] for d in selected),sum(d["misses"] for d in selected),
              "worst mV",*(min(r[k] for r in selected) for k in ("low_mV","high_mV","unity_recovery_mV")))
    require(len(groups)==2*(len(list(variants()))+3*len(SLEW)),"candidate groups")
    require(any(r['misses'] for r in out if r['trial']=='fitted' and r['ramp']=='fixed'),
            "fitted discontinuity sensitivity")
    require(any(not r["misses"] for r in out if r["trial"]=="slew" and r["ramp"]=="scaled"),
            "absent slew control")
    print("Frequency histories remain hypothetical. No authority to qualify. HOLD.")


def loops(write):
    out=[]
    for name,terms in variants():
        rows=[]
        for t,f,v,sg,coil,rr,bank in product((-40,125),(490.,775.),(4.55,5.1),(-1,1),
                                         (4.352,8.16),(LINK_MIN,LINK_MAX),(8.,34.476)):
            opts=dict(dict(f=f,v=v,r=rr,esr=.001,esl=.00025,p=.5,bank=bank,coil=coil,
                           cf=336.6),**terms)
            if "cf" in terms:
                opts["cf"]=terms["cf"]*1.02/.98
            params=command(t,sg,**opts)
            data=run_ac("driver",name,(params,"sheet",2.,1. if t>0 else .542,.00025*sg,.04,"mesh"))
            rows.append(data)
        out.append(dict(trial=name,cases=len(rows),misses=sum(not d["all_pads"] for d in rows),
                        min_PM_deg=min(float(r["phase_margin_deg"] or 0) for r in rows),
                        min_GM_dB=min(float(r["gain_margin_dB"] or 0) for r in rows)))
    table("modulation-ac",out,write)
    require(out[0]["misses"]==0 and any(r["misses"] for r in out),"loop adverse controls")


if __name__=="__main__":
    p=ArgumentParser(description=__doc__)
    p.add_argument("--write",action="store_true")
    p.add_argument("--jobs",type=int,default=3,choices=range(1,6))
    args=p.parse_args()
    loops(args.write)
    with TemporaryDirectory() as tmp:
        cpp=Path(tmp)/"stress.cpp"
        exe=cpp.with_suffix('')
        cpp.write_text(source())
        subprocess.run(["g++","-O3","-std=c++17","-ffp-contract=off",str(cpp),"-o",exe],check=True)
        summarize(exe,args.jobs,args.write)
