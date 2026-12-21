"""Routed U151 AC screening independent of transient waveforms and oscillator phase."""
from argparse import ArgumentParser
from collections import defaultdict
from concurrent.futures import ProcessPoolExecutor
from itertools import product
from hashlib import sha256
from limits import LINK_MIN, LINK_MAX
from synchronize import NOM
from pickup import command,run_ac
from report import table,require

def select():
    # Dither/jitter changes may or may not be reflected in internal slope
    # compensation. Explicitly bracket the measured ±1% qualification gate.
    for f,sg,temp,v,l,(name,factor),esr,(copper,bank),ramp in product(
            (548.8,554.4,560.,NOM,690.,696.9,703.8),(-1,1),(-40,125),(4.55,5.1),
            (4.352,5.44,6.8,8.16),(("sheet",2.),("line",.2)),(.001,.010),
            ((.40,8.),(1.1,34.632)),(.3465,.35,.3535)):
        opts=command(temp,sg,v=v,f=f,coil=l,bank=bank,r=LINK_MAX,esr=esr,
               esl=.002 if temp>0 else .00025,cf=336.6,ramp=ramp)
        yield (name,f,ramp),(opts,name,factor,copper,.00025*sg,.04,"mesh")
    for f,ramp,cf,bank,r,temp,sg in product((554.4,696.9),(.20,.30,.35,.5),
                (323.4,336.6),(0.,8.,34.632),(LINK_MIN,LINK_MAX),(-40,125),(-1,1)):
        opts=command(temp,sg,v=4.55,f=f,coil=4.352,bank=bank,r=r,esr=.001,
               cf=cf,ramp=ramp)
        yield ("gain",f,ramp),(opts,"sheet",2.,1.10,.00025*sg,.04,"mesh")

def calc(args):
    tag,group,params=args
    return run_ac(tag,group,params)

def metric(row,col):
    return float(row[col] if row[col]!="" else -1.)

def test(jobs,write):
    allcases=list(select())
    keys=[("ac"+str(i),k[0],v) for i,(k,v) in enumerate(allcases)]
    lookup={r[0]:r for r in keys}
    per=defaultdict(list)
    with ProcessPoolExecutor(jobs) as pool:
        for (key,_),entry,result in zip(allcases,keys,pool.map(calc,keys,chunksize=12),strict=True):
            require(result["id"]==entry[0],"clock AC index")
            per[key].append(result)
    out=[]
    sharp={}
    limits=("phase_margin_deg","gain_margin_dB","sample_reserve","Ton_margin_us","Toff_margin_us")
    for (name,f,ramp),group in per.items():
        digest=sha256()
        for r in group:
            digest.update((",".join(format(v,".10g") if isinstance(v,float) else str(v)
                               for v in r.values())+"\n").encode())
        row=dict(shape=name,kHz=f,slope=ramp,cases=len(group),missing_gain=sum(r["gain_margin_dB"]=="" for r in group),
              failures=sum(not r["all_pads"] for r in group),hash=digest.hexdigest())
        for col in limits:
            worst=min(group,key=lambda x:metric(x,col))
            row[col],row[col+"_id"]=metric(worst,col),worst["id"]
            key=name,col,"variation" if ramp not in (.3465,.35,.3535) else "qualified"
            if key not in sharp or metric(worst,col)<metric(sharp[key],col):
                sharp[key]=worst
        out.append(row)
    fit=[r for r in out if r["slope"] in (.3465,.35,.3535)]
    fine=[]
    for (name,col,kind),d in sharp.items():
        resolved=run_ac(*lookup[d["id"]],resolution=2800)
        fine.append(dict(coarse=metric(d,col),refined=metric(resolved,col),metric=col,classification=kind,**resolved))
    table("sync-loop",out,write)
    table("sync-loop-refined",fine,write)
    print("Lock AC",sum(r["cases"] for r in fit),sum(r["failures"] for r in fit),
                 *(min(r[c] for r in fit) for c in limits),flush=True)
    require(all(not r["failures"] for r in fit) and
             all(r["all_pads"] for r in fine if r["classification"]=="qualified") and
             any(r["failures"] for r in out),"locked AC screening")

if __name__=="__main__":
    a=ArgumentParser(description=__doc__)
    a.add_argument("--write",action="store_true")
    a.add_argument("--jobs",type=int,default=2,choices=range(1,6))
    opts=a.parse_args()
    test(opts.jobs,opts.write)
