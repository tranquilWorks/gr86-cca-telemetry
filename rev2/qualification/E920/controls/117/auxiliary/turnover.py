"""Last source-only packet through the externally clocked FPWM transition."""
from packet import (source as burst,stimulus_packet,command,stimulus,divider,HERE,
    require,table,ArgumentParser,TemporaryDirectory,run,Path,product,batches,io,csv,
    defaultdict,sha256,ProcessPoolExecutor)
from synchronize import NOM
from limits import LINK_MAX,LINK_MIN

def source():
    text=burst()
    def patch(old,new):
        nonlocal text
        require(text.count(old)==1,"handover anchor "+old)
        text=text.replace(old,new)
    patch("double trigger,ostream& out","double trigger,double final_clock,double memory,ostream& out")
    patch("double initial=.0;",'''double initial=.0;
    // Bracket a cold integrator and the equivalent stationary PCMC
    // operating point. This is done once, before the pending packet.
    double ton=(1000./final_clock)*(ref+(rs+.061*hot)*load)/(vin-.032*hot*load);
    double ripple=ton*(vin-ref-(rs+.093*hot)*load)/coil;
    x.integ=memory*(load+.5*ripple+ton*slope);
    x.feed=ref-trigger;''')
    patch("if(zero>0 && t>zero+12.)break;","if(zero>0)break;")
    patch("if(met && !hs && x.i[0]<=1.e-9 && !zero)zero=t;",
          "if(met && !hs && x.i[0]<=1.e-9 && !zero){zero=t;x.i[0]=0;break;}")
    return text.split("    out<<name<<','<<initial")[0]+(HERE/"turnover.inc").read_text()


def cases():
    out=[]
    for (temp,v,L),peak,amps,sg,f,clk,phase,offset,state in product(
        ((-40,5.1,4.352),(125,4.55,8.16),(125,4.75,8.16)),
        (.373,.65,.7,1.),(.004,.023,.253),(-1,1),
        (490.,775.),(554.4,696.9),(.05,.95),(-.025,0.),(0.,1.)):
        tag=f"T{len(out)}"
        params=command(temp,sg,v=v,f=f,coil=L,bank=0.,r=LINK_MIN if temp<0 else LINK_MAX,
                esr=.001,p=phase,cf=336.6 if sg>0 else 323.4)
        _,stim=stimulus(tag,params,"sheet",2.,.542 if temp<0 else 1.1,.00025*sg,.04,"mesh")
        start=divider(sg)+offset+.00025*sg
        out.append((dict(id=tag,temp=temp,Y_V=v,L_uH=L,f_pre=f,f_lock=clk,peak_A=peak,load_A=amps,
                    trigger_offset_mV=1000.*offset,sign=sg,phase=phase,memory=state),
                    f"{amps} {peak} {start} {clk} {state} {stim}"))
    return out


def solve(task):
    exe,samples=task
    proc=run([exe],input="\n".join(s for _,s in samples)+"\n",capture_output=True,text=True)
    require(proc.returncode==0,proc.stderr[-500:])
    results=[]
    for (header,_),row in zip(samples,csv.DictReader(io.StringIO(proc.stdout)),strict=True):
        require(row.pop("id")==header["id"],"handover index")
        d={k:float(v) for k,v in row.items()}
        high=1000.*(3.455-max(d["local_max_V"],d["remote_max_V"]))
        low=1000.*(min(d["local_min_V"]-3.255,d["remote_min_V"]-3.005))
        peak=1000.*(3.455-max(d["packet_peak"],d["remote_packet"]))
        carry=1000.*(d["min_A"]+.75)
        tail=1000.*(.005-d["error_V"])
        ok=min(low,high,carry,tail)>0. and d["max_A"]<3.18 and not(d["saturated"]+d["clamps"])
        results.append(dict(**header,**d,high_mV=high,low_mV=low,pending_mV=peak,
                    valley_mA=carry,tail_mV=tail,clean_rollover=ok,full_ok=ok and peak>0.))
    return results

def assess(exe,jobs,write):
    allcases=cases()
    with ProcessPoolExecutor(jobs) as pool:
        records=[r for block in pool.map(solve,((exe,b) for b in batches(allcases,32))) for r in block]
    groups=defaultdict(list)
    for r in records:
        groups[r["peak_A"],r["Y_V"],r["load_A"],r["memory"],r["trigger_offset_mV"]].append(r)
    summary=[]
    worst={}
    for (peak,y,load,state,offset),data in groups.items():
        digest=sha256()
        for r in data:
            digest.update((",".join(f"{x:.10g}" if isinstance(x,float) else str(x) for x in r.values())+"\n").encode())
        d=dict(peak=peak,y=y,load=load,memory=state,trigger_mV=offset,
          cases=len(data),pending_miss=sum(r["pending_mV"]<0. for r in data),
          after_miss=sum(not r["clean_rollover"] for r in data),
          total_miss=sum(not r["full_ok"] for r in data),
          clamp=sum(bool(r["clamps"]) for r in data),sha256=digest.hexdigest())
        for k in ("low_mV","high_mV","pending_mV","valley_mA","tail_mV"):
            w=min(data,key=lambda r:r[k]);d[k]=w[k];d[k+"_id"]=w["id"]
            if (peak,k) not in worst or worst[peak,k][k]>w[k]:worst[peak,k]=w
        summary.append(d)
    table("sync-turnover",summary,write)
    table("sync-turnover-limits",[dict(metric=m,**w) for (_,m),w in worst.items()],write)
    for p in (.373,.65,.70,1.):
        fit=[r for r in summary if r["peak"]==p]
        print("Final packet to FPWM",p,*(sum(d[k] for d in fit) for k in ("cases","pending_miss","after_miss","clamp","total_miss")),
            *(min(d[k] for d in fit) for k in ("low_mV","high_mV","pending_mV","valley_mA","tail_mV")))
    require(any(r["full_ok"] for r in records) and any(not r["full_ok"] for r in records),"rollover controls")


if __name__=="__main__":
    a=ArgumentParser(description=__doc__)
    a.add_argument("--jobs",type=int,choices=range(1,6),default=2)
    a.add_argument("--write",action="store_true")
    cfg=a.parse_args()
    with TemporaryDirectory() as d:
        exe=Path(d)/"roll"
        src=exe.with_suffix(".cpp")
        src.write_text(source())
        run(["g++","-O3","-std=c++17","-ffp-contract=off",src,"-o",exe],check=True)
        assess(exe,cfg.jobs,cfg.write)
