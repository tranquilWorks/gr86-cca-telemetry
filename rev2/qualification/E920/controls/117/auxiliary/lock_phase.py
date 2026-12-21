"""U151 external lock stress at simultaneous hot, cold and retry corners."""
from argparse import ArgumentParser
from itertools import product
from pathlib import Path
from collections import defaultdict
from hashlib import sha256
from subprocess import run
from tempfile import TemporaryDirectory
from concurrent.futures import ProcessPoolExecutor
from limits import LINK_MIN,LINK_MAX,PROTECTION_A
from synchronize import source,NOM,KEYS
from pickup import command,run_step
from crossed import batches
from report import require,table


def targets():
    # Symmetric sign tests, both DC and distributed inputs, three memory-
    # continuous attempts. Include overlap and overrun separately.
    for tag,shape,t,sg,f,esr,p,field in product(
          ("N","J"),("sheet","line"),(-40,125),(-1,1),(560.,NOM,690.),
          (.001,.010),(.05,.55),("F","S")):
        for n in (1,7,9,11):
            params=command(t,sg,f=f,r=LINK_MIN if t<0 else LINK_MAX,
                  p=p,esr=esr,added_A=PROTECTION_A+.001)
            yield "overlap",tag,shape,n,field,params
    for t,sg,clk,L,R,bank,p in product((-40,125),(-1,1),(560.,690.),
                (4.352,8.16),(LINK_MIN,LINK_MAX),(0.,8.,34.632),(.05,.55)):
        for n in (7,9):
            params=command(t,sg,v=4.55,f=clk,coil=L,r=R,bank=bank,
                   p=p,esr=.001 if sg<0 else .010,esl=.002,cf=336.6)
            yield "drop","N","sheet",n,"F",params
    for t,sg,clk,esr,bank,n,shape in product((-40,125),(-1,1),(560.,690.),
                (.001,.010),(8.,34.632),(7,9,11),("sheet","line")):
        params=command(t,sg,f=clk,r=LINK_MIN if t<0 else LINK_MAX,bank=bank,esr=esr)
        params.update(pulses=3,hold=75.)
        yield "retry","N",shape,n,"F",params
    # Independent clock-to-edge phasing with full 1 ms load.
    for shape,f,t,sg,n,p in product(("sheet","line"),(560.,690.),(-40,125),(-1,1),(4,7,9),range(20)):
        params=command(t,sg,f=f,r=LINK_MIN if t<0 else LINK_MAX,p=p/20.,
                   esr=.001 if sg<0 else .01)
        yield "phase","N",shape,n,"F",params


def screen(exe,jobs,write):
    data=[]
    groups=defaultdict(list)
    for i,(group,tag,shape,n,s,opt) in enumerate(targets()):
        idx=tag+chr(65+n)+s+'0_P'+str(i)
        params=(opt,shape,2. if shape=="sheet" else .2,.542 if opt["temperature"]<0 else 1.1,
                   .00025*opt["level"],.04,"mesh")
        data.append((idx,group,params))
    lookup={k:(g,v) for k,g,v in data}
    with ProcessPoolExecutor(jobs) as pool:
        values=[r for block in pool.map(run_step,((exe,b) for b in batches(data,16))) for r in block]
    for (idx,g,(opt,shape,*_)),r in zip(data,values,strict=True):
        require(idx==r["id"],"phase index")
        groups[g,idx[0],shape,opt["freq"],idx[2]].append(r)
    summary=[]
    worst={}
    for (g,q,shape,f,s),samples in groups.items():
        digest=sha256()
        for r in samples:
            digest.update((",".join(format(v,".10g") if isinstance(v,float) else str(v)
                                for v in r.values())+"\n").encode())
        row=dict(group=g,jitter_pct=1 if q=="N" else 2,geometry=shape,center_kHz=f,
              slope="fixed" if s=="F" else "scaled",cases=len(samples),
              failures=sum(not r["all_pads"] for r in samples),hash=digest.hexdigest())
        for k in KEYS:
            r=min(samples,key=lambda a:a[k])
            row[k],row[k+"_id"]=r[k],r["id"]
            if (g,q,k) not in worst or worst[g,q,k][k]>r[k]:worst[g,q,k]=r
        summary.append(row)
    check=[]
    for (group,q,col),row in worst.items():
        tag=row["id"]
        g,(opt,*rest)=lookup[tag]
        fine=run_step((exe,[(tag,g,(dict(opt,dt=.0025),*rest))]))[0]
        check.append(dict(group=group,jitter_pct=1 if q=="N" else 2,metric=col,coarse=row[col],fine=fine[col],
                          change=fine[col]-row[col],**fine))
    table("sync-phase",summary,write)
    table("sync-phase-refined",check,write)
    for g,stress in (("overlap",1),("drop",1),("retry",1),("phase",1),("overlap",2)):
        rows=[d for d in summary if d["group"]==g and d["jitter_pct"]==stress]
        print(g,stress,sum(d["cases"] for d in rows),sum(d["failures"] for d in rows),
             *(min(d[col] for d in rows) for col in KEYS))
    require(all(not d["failures"] for d in summary if d["jitter_pct"]==1) and
            all(d["all_pads"] for d in check if d["jitter_pct"]==1),"clock phase and retry")


if __name__=="__main__":
    a=ArgumentParser(description=__doc__)
    a.add_argument("--jobs",type=int,choices=range(1,6),default=2)
    a.add_argument("--write",action="store_true")
    opts=a.parse_args()
    with TemporaryDirectory() as d:
        exe=Path(d)/"lock"
        src=exe.with_suffix(".cpp");src.write_text(source())
        run(["g++","-O3","-std=c++17","-ffp-contract=off",src,"-o",exe],check=True)
        screen(exe,opts.jobs,opts.write)
