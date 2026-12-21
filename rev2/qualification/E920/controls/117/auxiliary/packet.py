"""Routed minimum PFM packet stress before the end of U151 soft start."""
from pathlib import Path
from itertools import product
from tempfile import TemporaryDirectory
from subprocess import run
from concurrent.futures import ProcessPoolExecutor
from argparse import ArgumentParser
from collections import defaultdict
from hashlib import sha256
import io,csv
from pickup import cpp,stimulus,command
from experiment import divider
from crossed import batches
from report import HERE,require,table
from limits import LINK_MAX,LINK_MIN

def source():
    src=cpp().split("    void run(")[0]
    marker='z.i[j]+=inv[j][k]*w[k];'
    require(src.count(marker)==1 and src.count("struct Model{")==1,"packet anchors")
    return src.replace("struct Model{","struct Model{bool hold_zero=false;").replace(marker,
        marker+'''
        if(hold_zero){
            double source=-z.i[0]/inv[0][0];
            for(int j=0;j<n;++j)z.i[j]+=inv[j][0]*source;
        }''')+(HERE/"packet.inc").read_text()


def one(data):
    exe,tasks=data
    stream="\n".join(s for _,s in tasks)+"\n"
    res=run([exe],input=stream,text=True,capture_output=True)
    require(res.returncode==0,res.stderr)
    out=[]
    for (metadata,_),record in zip(tasks,csv.DictReader(io.StringIO(res.stdout)),strict=True):
        require(record.pop('id')==metadata["id"],"packet order")
        d={k:float(v) for k,v in record.items()}
        require(abs(d["peak_A"]-metadata["minimum_peak_A"])<2.e-5,"winding stimulus")
        out.append(dict(**metadata,**d,local_guard_mV=(3.455-d["local_peak_V"])*1e3,
                        remote_guard_mV=(3.455-d["remote_peak_V"])*1e3,
                        local_excursion_mV=(d["local_peak_V"]-d["initial_pick"])*1e3))
    return out


def stimulus_packet(idx,t=125,vin=4.55,clock=490.,coil=8.16,esr=.001,esl=.00025,packet=1.,
                  base=.004,offset=0.,cs=40.,cb=38.,dt=.005,shape="sheet"):
    tag="B"+str(idx)
    opts=command(t,1,v=vin,f=clock,coil=coil,bank=0.,r=LINK_MAX,esr=esr,esl=esl,cs=cs,cb=cb,dt=dt)
    _,line=stimulus(tag,opts,shape,2. if shape=="sheet" else .2,
                      1.1 if t>0 else .4,.00025,.04,"mesh")
    start=divider(1)+offset+.00025
    metadata=dict(id=tag,t=t,Vin=vin,kHz=clock,L=coil,ESR=esr,ESL=esl,
                  minimum_peak_A=packet,load_A=base,trigger_V=start,offset_mV=offset*1e3,
                  source_uF=cs,remote_uF=cb,step_us=dt,shape=shape)
    return metadata,f"{base} {packet} {start} {line}"


def cases():
    idx=0
    for t,vin,clock,coil,esr,esl,peak,load,offset in product(
            (-40,125),(4.55,5.10),(490.,775.),(4.352,8.16),(.001,.010),(.00025,.002),
            (.122,.373,.375,.65,.7,1.),(.004,.023,.253),
            (-.100,-.075,-.050,-.025,0.,.034)):
        yield stimulus_packet(idx,t,vin,clock,coil,esr,esl,peak,load,offset)
        idx+=1
    for shape,cap,esr,pk,base,f in product(("sheet","line"),(40.,60.,83.65,103.12),(.001,.010),
                      (.375,.65,.7,1.),(.004,.023,.253),(490.,775.)):
        yield stimulus_packet(idx,cs=cap,cb=38.,esr=esr,esl=.002,packet=pk,base=base,shape=shape,clock=f)
        idx+=1


def analyze(exe,jobs,write):
    stimuli=list(cases())
    with ProcessPoolExecutor(jobs) as pool:
        results=[r for block in pool.map(one,((exe,b) for b in batches(stimuli,60))) for r in block]
    groups=defaultdict(list)
    for r in results:
        groups[r["minimum_peak_A"],r["load_A"],r["offset_mV"],r["source_uF"]].append(r)
    summary=[]
    refined=[]
    for (peak,load,offset,cs),data in groups.items():
        worst=min(data,key=lambda d:d["local_guard_mV"])
        remote=min(r["remote_guard_mV"] for r in data)
        digest=sha256()
        for r in data:
            digest.update((",".join(format(v,".10g") if isinstance(v,float) else str(v)
                                for v in r.values())+"\n").encode())
        summary.append(dict(count=len(data),failures=sum(min(d["local_guard_mV"],d["remote_guard_mV"])<0 for d in data),
                       worst_remote_mV=remote,hash=digest.hexdigest(),**worst))
        if offset==0. and cs==40.:
            d=worst
            q=stimulus_packet(int(d['id'][1:]),d['t'],d['Vin'],d['kHz'],d['L'],d['ESR'],d['ESL'],
                    peak,load,0.,cs,d['remote_uF'],.001,d["shape"])
            fine=one((exe,[q]))[0]
            refined.append(dict(coarse_local=d["local_guard_mV"],change=fine["local_guard_mV"]-d["local_guard_mV"],**fine))
    table("sync-packet",summary,write)
    table("sync-packet-refined",refined,write)
    for p in (.122,.373,.375,.65,.7,1.):
        selected=[r for r in summary if r["minimum_peak_A"]==p and r["offset_mV"]==0 and r["source_uF"]==40.]
        print("Threshold packet",p,sum(r["count"] for r in selected),sum(r["failures"] for r in selected),
            *(round(min(d[col] for d in selected),4) for col in ("local_guard_mV","worst_remote_mV")))
    require(all(not d["failures"] for d in summary if d["minimum_peak_A"]<=.375 and d["offset_mV"]<=0.) and
            any(r["failures"] for r in summary if r["minimum_peak_A"]==1.),"packet adverse")


if __name__=="__main__":
    cli=ArgumentParser(description=__doc__)
    cli.add_argument("--jobs",type=int,default=2,choices=range(1,6))
    cli.add_argument("--write",action="store_true")
    args=cli.parse_args()
    with TemporaryDirectory() as d:
        exe=Path(d)/"packet"
        src=exe.with_suffix(".cpp")
        src.write_text(source())
        run(["g++","-O3","-std=c++17","-ffp-contract=off",src,"-o",exe],check=True)
        analyze(exe,args.jobs,args.write)
