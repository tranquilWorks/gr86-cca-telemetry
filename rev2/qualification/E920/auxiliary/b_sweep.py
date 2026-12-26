"""Cross TPS57112C-Q1 service and stress corners on extracted copper.

Every sample has a stable ID. Save every miss, the worst sample per metric,
the digest of every result in each group and convergence trials. Use --only
to reproduce one trajectory independently of the rest of the deck.
"""
from argparse import ArgumentParser
from concurrent.futures import ProcessPoolExecutor
from collections import defaultdict,Counter
from csv import DictReader
from hashlib import sha256
from itertools import product
from math import isfinite
from random import Random
from tempfile import TemporaryDirectory
from crossed import batches
from report import HERE,require,table
import switching as s
from switching import FITTED,compile_and_run,characterize,pickup

SW=("low_mV","high_mV","lower_guard_mV","upper_guard_mV","sensor_hold_mV","U202_hold_mV",
    "unity_recovery_mV","steady_ripple_mV","initial_offset_mV","settled_floor_mV","FB_low_reserve_pct",
    "FB_high_reserve_pct","RCB_threshold_margin_A","peak_headroom_A","valley_headroom_A")
LOOP=("sample_reserve","Ton_margin_us","Toff_margin_us","phase_reserve_deg","gain_reserve_dB")
CORNERS=(.035,.02,.02,.02)
OLD_FREQ={450.:385.,490.:394.,500.:400.,550.:450.,575.55:500.,618.431372549:540.,700.:600.,775.:625.,385.:385.}

FREQ=OLD_FREQ if s.FLO==385. else {
        450.:570.,490.:575.,500.:580.,550.:625.,575.55:700.,618.431372549:750.,700.:1075.,775.:1090.,385.:570.}


def trim(signs,settings=FITTED):
    return tuple(c*(1.+a*t) for c,a,t in zip(settings,signs,CORNERS,strict=True))

def carrier(ac):
    # Repeat the path, phasing and load experiments from the 117 matrix
    # using the new clock envelope. The entire earlier configuration and
    # its adverse spreading trials are retained in controls/117.
    for source,opts,mode,k,copper in (pickup.curves() if ac else pickup.motions()):
        controls=source=="bypass" or k>(2. if mode=="sheet" else .2)
        family=(source+"-"+mode if not controls else source+"-"+mode+str(k))
        x=dict(temp=opts["temperature"],sg=opts["level"],v=opts["vin"],f=FREQ[opts["freq"]],
               L=opts["L"],bank=opts["card"],link=opts["link"],esr=opts["esr"],esl=opts["esl"],
               phase=opts["phase"],cb=opts.get("cb",38.),shape=mode,k=k,copper=copper,
               added_A=.003,profile=opts["kind"])
        yield "0AF",family,not controls,x

def independent(ac):
    # Voltage, inductor and temperature are independent, including random
    # component signs and decoupling endpoints. A saved seed and the
    # input generator are part of the replay identity.
    r=Random(3135)
    for i in range(3600 if not ac else 1800):
        st=trim([r.choice((-1,1)) for _ in range(4)])
        hp=1 if r.random()>.35 else -1
        t=r.choice((-40,125))
        bank=r.choice((0.,8.,12.,34.788))
        dc=1 if r.random()>.5 else -1
        q=(i%5!=0)
        name=("N" if q else "0")+chr(65+r.randrange(12))
        clk=r.choice((400.,600.,500.) if s.FLO==385. else (580.,1075.,750.))
        name+=r.choice("FS")
        x=dict(temp=t,sg=dc,setting=st,
            L=r.choice((4.352,5.44,6.8,8.16)),v=r.choice((4.55,5.10)),f=clk if q else r.choice((s.FLO,s.FHI)),
            bank=bank,phase=r.randrange(20)/20.,link=r.choice((.120,.146)),
            cs=r.choice((53.,53.,78.,137.28)),cb=r.choice((38.,94.848)),
            esl=r.choice((.00025,.002)),esr=r.choice((.001,.010)),
            gm=.8 if hp>0 else 1.2,slope=r.choice((.325,.35,.50,.65)),
            shape=r.choice(("sheet","line")),copper=r.choice((.4,1.1)),added_A=.004,step=.0125)
        x["k"]=2. if x["shape"]=="sheet" else .2
        yield "0AF" if ac else name,"independent",True,x

def variation(ac):
    for t,sg,L,v,clock,gm,ma in product((-40,125),(-1,1),(4.352,8.16),
                  (4.55,5.1),(s.FLO,s.FHI),(.8,1.2),(.325,.65)):
        # Preserve the simultaneous load, the 1-ms persistence and reference
        # reserve when checking all endpoints, including compensation signs.
        for i,st in enumerate(((1,-1,1,-1),(-1,1,-1,1))):
            x=dict(temp=t,sg=sg,L=L,f=clock,v=v,gm=gm,slope=ma,setting=trim(st),
                phase=.05 if i else .5,added_A=.004)
            yield "0AF","cross",True,x
            # Retain the prior 137.28 / 94.848 tests and also assign
            # peak dQ/dV independently to every small bypass and CT.
            for cs,cb in ((s.CSMIN,s.CBMAX),(s.CSMAX,s.CBMIN),(s.CSMAX,s.CBMAX)):
                yield "0AF","full-capacitance",True,x|dict(cs=cs,cb=cb,bank=34.788)
            for case,override in (
                    ("FB-extension",dict(vref=.788 if sg<0 else .812)),
                    ("aging",dict(age=.002)),
                    ("Cc-3n3",dict(setting=(15000.,3300.,75.,220.))),
                    ("slow-ramp",dict(slope=.25)),
                    ("sheet-x4",dict(k=4.)),
                    ("gain",dict(gm=.6 if i else 1.4))):
                yield "0AF",case,False,x|override
    if ac:return
    for t,sg,L,v,shape,gm,stage in product((-40,125),(-1,1),(4.352,8.16),(4.55,5.10),
                  ("sheet","line"),(.8,1.2),("0","N","J","W")):
        for mode in ("AF","GS","IF","LF"):
            yield stage+mode,"clock-"+stage,stage in ("0","N"),dict(temp=t,sg=sg,
                L=L,v=v,f=FREQ[500.],bank=34.788,gm=gm,copper=.4 if t<0 else 1.1,
                esr=.010,added_A=.004,shape=shape,k=2. if shape=="sheet" else .2,
                cb=38.,phase=.55,pulses=3,hold=1000.)
    for t,sg,bank,v,mode,instant in product((-40,125),(-1,1),(8.,34.788),(4.55,5.10),
               ("simultaneous","sd","standby","application"),(True,False)):
        x=dict(temp=t,sg=sg,v=v,f=s.FLO,bank=bank,added_A=.004,
            profile=mode,pulses=3,hold=1000.,base_add=instant)
        yield "0AF","retry",True,x
        yield "0AF","full-overlap",True,x|dict(added_A=.0042)
        if s.FLO!=385.:
            for clock in (385.,625.):
                yield "0AF","400k-control",False,x|dict(f=clock)
        yield "0AF","repartition",True,x|dict(cs=78.,cap_split=(.17,.17,.33,.33))
        yield "0AF","extra-current",False,x|dict(added_A=.010)
        yield "0AF","low-storage",False,x|dict(cs=30.8,cb=21.14)

def deck(ac,aged=False):
    out={}
    for src,run in zip("CID",(carrier,independent,variation)):
        for i,(prefix,family,active,x) in enumerate(run(ac)):
            tag=f"{prefix}{'A' if ac else 'T'}{src}{i:05d}"
            if aged:
                if active:
                    out[tag]=(family,active,x|dict(age=.002))
            else:
                out[tag]=(family,active,x)
                if family=="aging":
                    prev=tuple(k*(16500./19100. if j==0 else 1.) for j,k in enumerate(x["setting"]))
                    out[tag+"P"]=("R183-16k5",False,x|dict(setting=prev))
    # Keep the earlier socket maxima and oppose higher energy cards
    # against C803/C804/C812 and the full additional C806. The last
    # three values exceed the 34.788 uF released analysis envelope.
    # Score every case, including miss identity and the exact rows.
    if not aged:
        for i,(cap,t,sign,v,f,l,esr) in enumerate(product(
             (7.77,34.476,34.632,34.788,35.247,39.788,44.788),(-40,125),(-1,1),
             (4.55,5.1),(s.FLO,s.FHI),(4.352,8.16),(.001,.01))):
            x=dict(temp=t,sg=sign,v=v,f=f,L=l,bank=cap,age=.002,added_A=.004,
                cs=s.CSMIN,cb=s.CBMIN,esr=esr,esl=.002,pulses=3,hold=1000.,
                profile="simultaneous",gm=.8 if sign<0 else 1.2,
                k=2.,shape="sheet",copper=.4 if t<0 else 1.1)
            out[f"0AF{'A' if ac else 'T'}S{i:05d}"]=("media-"+str(cap),cap<=34.788,x)
    return out

def digest(rows):
    d=sha256()
    for row in rows:
        d.update((",".join(format(v,".9g") if isinstance(v,float) else str(v)
               for v in row.values())+"\n").encode())
    return d.hexdigest()

def subset(items):
    for tag,(family,active,x) in items.items():
        yield tag,x

def key(r,k):
    return float(r[k]) if r[k]!="" else -1e30

def reduce(rows,deck,ac,write,prefix):
    metrics=LOOP if ac else SW
    field="ac" if ac else "all_pads"
    kind="ac" if ac else "step"
    require([r["id"] for r in rows]==list(deck),"ordered output")
    groups=defaultdict(list)
    for row in rows:
        family,active,_=deck[row["id"]]
        groups[family,active].append(row)
    extrema=[];stats=[];refine=set()
    for (family,active),part in sorted(groups.items()):
        nfail=sum(not r[field] for r in part)
        common=dict(family=family,required=active)
        detail=dict(**common,count=len(part),misses=nfail,output_sha256=digest(part))
        # Failures remain in the record even when numerically refined.
        for metric in metrics:
            bad=min(part,key=lambda r:key(r,metric))
            extrema.append(dict(**common,metric=metric,**bad))
            detail[metric]=bad[metric]
            if active:
                refine.add(bad["id"])
        for r in part:
            if not r[field]:
                extrema.append(dict(**common,metric="FAIL",**r))
                if active:refine.add(r["id"])
        stats.append(detail)
    table(prefix+kind,stats,write)
    table(prefix+kind+"-extrema",extrema,write)
    print(kind,"trials",len(rows),"admitted",sum(r["count"] for r in stats if r["required"]),
          "failures",[(r["family"],r["misses"]) for r in stats if r["misses"]], flush=True)
    return [(t,deck[t][2]) for t in sorted(refine)]

def readback(aged=False):
    prefix="extended-" if aged else "forced-"
    def read(name):
        with (HERE/(prefix+name+"-HOLD.csv")).open() as f:
            return list(DictReader(f))
    for kind,flag,metrics in (("step","all_pads",SW),("ac","ac",LOOP)):
        summary=read(kind);raw=read(kind+"-extrema");fine=read(kind+"-fine")
        coverage=Counter((k,str(a)) for k,a,v in deck(kind=="ac",aged).values())
        require({(r["family"],r["required"]):int(r["count"]) for r in summary}==coverage,"coverage")
        for group in summary:
            bad=[r for r in raw if r["family"]==group["family"] and r["required"]==group["required"]]
            require(len(bad)==len(metrics)+int(group["misses"]),"missing cases")
            require(all(sum(r["metric"]==k and r[k]==group[k] for r in bad)==1 for k in metrics),"extrema")
        if aged:
            require(all(float(r["drift_ppm"])==2000. for r in raw+fine),"extended service drift")
        elif kind=="step":
            require(any(r["family"]=="R183-16k5" and int(r["misses"])>0 for r in summary),
                    "lost prior 16.5k counterexample")
        active=[r for r in summary if r["required"]=="True"]
        print(kind,"required",sum(int(r["count"]) for r in active),"refined",len(fine),
              "failures",sum(int(r["misses"]) for r in active),
              "minima",[(k,min(key(r,k) for r in active+fine)) for k in metrics],flush=True)
        require(all(int(r["misses"])==0 for r in active),kind+" service misses")
        require(all(r[flag]=="True" for r in fine) and len(fine)>10,kind+" convergence")
        require(all(isfinite(key(r,k)) and key(r,k)>0 for r in active+fine for k in metrics),kind+" margins")
    print("Conditional service envelope only. Hardware and both lots on HOLD.")

def main():
    cli=ArgumentParser(description=__doc__)
    cli.add_argument("--jobs",type=int,default=3,choices=range(1,6))
    cli.add_argument("--write",action="store_true")
    cli.add_argument("--readback",action="store_true")
    cli.add_argument("--only")
    cli.add_argument("--extended",action="store_true")
    args=cli.parse_args()
    prefix="extended-" if args.extended else "forced-"
    if args.readback:
        require(not args.write,"readback cannot overwrite")
        return readback(args.extended)
    with TemporaryDirectory() as tmp:
        exe=s.build(tmp,s.pulsed())
        if args.only:
            tag=args.only
            items=deck(tag[3]=="A",args.extended)
            one=tag,items[tag][2]
            return print(characterize(one) if tag[3]=="A" else compile_and_run((exe,[one]))[0])
        with ProcessPoolExecutor(args.jobs) as pool:
            for ac in (True,False):
                options=deck(ac,args.extended)
                if ac:
                    rows=list(pool.map(characterize,subset(options),chunksize=8))
                    chosen=reduce(rows,options,ac,args.write,prefix)
                    fine=[s.ac(s.sample(t,**x)[0],2800) for t,x in chosen]
                else:
                    def solve(pairs):
                        rows=[]
                        for chunk in pool.map(compile_and_run,((exe,d) for d in batches(pairs,12))):
                            rows.extend(chunk)
                            if len(rows)%480==0:print("switched",len(rows),flush=True)
                        return rows
                    rows=solve(subset(options))
                    chosen=reduce(rows,options,ac,args.write,prefix)
                    fine=solve((t,dict(x,step=.0025)) for t,x in chosen)
                table(prefix+("ac" if ac else "step")+"-fine",fine,args.write)
    readback(args.extended)

if __name__=="__main__":
    main()
