"""TPS57112C-Q1 soft-start and foldback sensitivity on the fitted circuit."""
import argparse
import csv
from concurrent.futures import ProcessPoolExecutor
from hashlib import sha256
from itertools import product
from pathlib import Path
from subprocess import run
from tempfile import TemporaryDirectory
from report import HERE,require,table
from switching import sample,build,cpp,divider,network,FLO,FHI
from limits import C_MAX,C_STRESS


def code():
    head=cpp().split('    void run(ostream')[0]
    def patch(a,b):
        nonlocal head
        require(head.count(a)==1,a)
        head=head.replace(a,b)
    patch("    bool read(istream",'''    double gain_ratio=1.,prebias,iss,css,handoff,resid,offset,fbset,fold1,fold2,hysteresis,vload;
    bool defer,tracking,handoff_gm;
    bool read(istream''')
    patch('throw runtime_error("missing tap");','''throw runtime_error("missing tap");
            if(!(extra_columns>>prebias>>iss>>css>>handoff>>resid>>offset>>fbset
                               >>fold1>>fold2>>hysteresis>>vload>>defer>>tracking>>handoff_gm))
                throw runtime_error("missing startup data");''')
    # Store the physical C170 state instead of an error referred to the
    # fixed reference. The derivative of SS must not enter the lead branch.
    patch('double errorC=(ref-m.tap)/beta;','double errorC=ref-m.tap/beta;')
    patch('clamp(e,-emax,emax)','clamp(e*gain_ratio,-emax,emax)')
    return head+(HERE/'launch.cpp').read_text()


def case(name,t,sign,L,f,V,load,*,css=9.4,iss=3.,initial=0.,prebias=0.,offset=.054,handover=1.10,
         fold=(.2,.4),hys=.02,vload=3.,wait=True,tracking=False,hard=False,
         cap='min',ton=.135,step=.0125,slope=.35,gm=1.,trace=False,age=.001):
    near,far={'min':(53.,38.),'rated':(88.1,60.9),'max':(111.476,C_MAX-111.476),
         'high':(112.5,207.682-112.5),'installed':(112.5,208.618-112.5),
         'stress':(137.436,C_STRESS-137.436)}[cap]
    cfg,line=sample(name,t,sign,L=L,f=f,v=V,bank=0.,cs=near,cb=far,slope=slope,
                 gm=gm,age=age,esr=.001 if t<0 else .010,esl=.00025,step=step,trace=int(trace))
    fb={-1:.790,1:.811}[sign]
    a=line.split()
    a[16]=ton
    a[36:44]=[0.]*8
    a[44:52]=[0.,.52*load,.48*load,0.,0.,0.,0.,0.]
    a.extend((prebias,iss,css,handover,initial,offset,fb,*fold,hys,vload,int(wait),int(tracking),int(hard)))
    return dict(id=name,drift_ppm=age*1.e6,temp_C=t,dc_sign=sign,VIN_V=V,source_V=cfg["ref_V"],load_A=load,L_uH=L,
            f_kHz=f,local_uF=near,remote_uF=far,slope_A_us=slope,gain_scale=gm,
            C153_nF=css,I_SS_uA=iss,initial_SS_V=initial,prebias_V=prebias,offset_V=offset,
            transfer_V=handover,quarter_V=fold[0],half_V=fold[1],hysteresis_V=hys,
            load_full_V=vload,min_on_ns=ton*1000.,wait_prebias=wait,scaled_ramp=tracking,step_gm=hard,
            step_ns=step*1000)," ".join(map(str,a))


def solve(job):
    exe,cfg=job
    row,line=cfg
    with TemporaryDirectory(dir=exe.parent) as folder:
        d=Path(folder)
        (d/"trial").write_text(line+"\n")
        run([exe,"trial","out.csv","trace.csv"],cwd=d,check=True,timeout=180)
        with (d/"out.csv").open() as f:
            out=list(csv.DictReader(f))
        data=out[0]
        require(len(out)==1 and data.pop("id")==row["id"],"trial readback")
        r=row|{k:float(v) for k,v in data.items()}
    r.update(upper_guard_mV=1000*(3.455-r["max_all_V"]),lower_after_mV=1000*(r["steady_min_V"]-3.255),
             reset_acquire_mV=1000*(r["bus_min_V"]-.005-3.19395),
             FB_max_spare_pct=100.*(1.07-r["FB_max_ratio"]),
             PG_hold_pct=100.*(r["FB_min_after93"]-.91),peak_spare_A=2.9-r["peak_A"],
             old_reverse_A=.75+r["valley_A"],typ_reverse_A=4.5+r["valley_A"],
             fixed_reverse_A=.75+r["steady_valley_A"],negative_guard_mV=1000.*(r["min_all_V"]+.3),
             mean_floor_mV=1000.*(r["mean_V"]-3.28))
    r["screen"]=min(r[k] for k in ("upper_guard_mV","lower_after_mV","reset_acquire_mV",
                     "FB_max_spare_pct","PG_hold_pct","peak_spare_A","old_reverse_A",
                     "fixed_reverse_A","negative_guard_mV","mean_floor_mV"))>0 and not (
                      r["late_clamps"]+r["limit_hits"])
    return r


def campaigns():
    # Exact start timing from C153 and the assumed current. Explore both
    # possible internal ramp conventions and fresh and incomplete restarts.
    for t,L,rate,y,sign,burden,cap,rate_ss in product((-40,125),(4.352,8.16),
               (FLO,FHI),(4.55,5.10),(-1,1),(.004,.253),("min","stress"),(1.,3.)):
        yield "cross",dict(t=t,sign=sign,L=L,f=rate,V=y,load=burden,
                cap=cap,css=10.6 if rate_ss<2. else 9.4,iss=rate_ss)
    for rate,sg,burden,prebias,c in product((FLO,FHI),(-1,1),(.004,.020,.068,.253),
               (.0,.11,.30),("max","high","installed")):
        yield "restart",dict(t=125,sign=sg,L=4.352,f=rate,V=5.1,load=burden,
                prebias=prebias,initial=.060,cap=c,tracking=True)
    for sg,sign,prebias,load,scale in product((-1,1),(-1,1),(.0,.30),(.004,.253),(True,False)):
        for label,kw in (
              ("fold-early",dict(fold=(.10,.30))),
              ("fold-late",dict(fold=(.30,.55))),
              ("no-wait",dict(wait=False)),
              ("fixed-offset-1",dict(offset=.0,handover=.9)),
              ("fixed-offset-2",dict(offset=.09,handover=1.30)),
              ("high-loop",dict(gm=1.2,slope=.65)),
              ("low-loop",dict(gm=.8,slope=.325)),
              ("hard-gm",dict(hard=True)),
              ("residual",dict(initial=.120,offset=.0,hys=.0)),
              ("early-load",dict(vload=.5))):
            yield label,dict(t=-40 if sign<0 else 125,sign=sg,L=4.352,f=FLO,V=5.1,load=load,
                  prebias=prebias,tracking=scale,**kw)


def baseline():
    for family,x in campaigns():
        yield family,x
        if family in ("cross","fold-late","restart","no-wait","low-loop","high-loop"):
            yield "400k-"+family,dict(x,f=385. if x["f"]==FLO else 625.)
        if x.get("prebias")==.3:
            yield "limit-"+family,dict(x,prebias=.10)
    for q in product((FLO,FHI),(4.352,8.16),(4.55,5.10),(.0,.10,.18),(-40,125),
                     (-1,1),(.004,.253),(True,False)):
        rate,L,y,pre,t,sign,current,wait=q
        yield "slow-fold",dict(t=t,sign=sign,L=L,f=rate,V=y,load=current,css=10.6,iss=1.,
                               wait=wait,prebias=pre,fold=(.30,.55))
    for t,v,f,ton,pre,cap in product((-40,125),(4.55,5.10),(FLO,FHI),(.001,.075,.120,.135),
                                     (.10,.12,.14,.16,.18,.30),("stress","min")):
        yield "minimum-pulse",dict(t=t,sign=1,L=4.352,f=f,V=v,load=.004,ton=ton,css=10.6,
                iss=1.,prebias=pre,wait=False,fold=(.30,.55),cap=cap)

def deck():
    yield from baseline()
    for group,kw in baseline():
        if admitted(group,kw):
            yield "extended-"+group,dict(kw,age=.002)


def admitted(k,kw):
    return not k.startswith("400k-") and kw.get("prebias",0.)<=.10


def readback():
    with (HERE/"ramp-HOLD.csv").open() as f:
        rows=list(csv.DictReader(f))
    n=len(list(deck()))
    require(len(rows)==n and len(set(r["id"] for r in rows))==n,"start coverage")
    passed=[]
    for j,(k,kw) in enumerate(deck()):
        r=rows[j]
        require(r["id"]=="S%04d"%j and r["family"]==k and float(r["drift_ppm"])==kw.get("age",.001)*1.e6 and float(r["f_kHz"])==kw["f"]
                and float(r["prebias_V"])==kw.get("prebias",0.) and r["required"]==str(admitted(k,kw))
                and float(r["min_on_ns"])==1000.*kw.get("ton",.135),"ramp coverage")
        if admitted(k,kw):passed.append(r)
    for label in sorted(set(r["family"] for r in rows)):
        group=[r for r in rows if r["family"]==label]
        low=lambda k:min(float(r[k]) for r in group)
        print("soft start",label,len(group),"misses",sum(r["screen"]!="True" for r in group),
              "spare high mV / peak A / old reverse A / PG percentage",
              *(round(low(k),5) for k in ("upper_guard_mV","peak_spare_A","old_reverse_A","PG_hold_pct")))
    require(min(float(r["steady_min_V"]) for r in rows)>3.255 and
            max(float(r["steady_max_V"]) for r in rows)<3.455 and
            max(float(r["peak_A"]) for r in rows)<2.90,"start settled guard or HS current")
    require(any(r["screen"]=="False" and r["family"]=="400k-cross" for r in rows) and
            any(r["screen"]=="False" and r["family"]=="minimum-pulse" for r in rows),"lost control")
    with (HERE/"ramp-fine-HOLD.csv").open() as f:
        fine=list(csv.DictReader(f))
    require(len(fine)>5 and len(fine)==len({r["id"] for r in fine})
            and all(float(q["step_ns"])==2.5 for q in fine),"fine grid coverage")
    chosen=passed+[r for r in fine if admitted(*list(deck())[int(r["id"][1:])])]
    for item in chosen:
        require(item["screen"]=="True",("startup guard",item["id"]))
    print("launch admitted",len(passed),"fine",len(fine),"min spares",
          [(k,min(float(q[k]) for q in chosen)) for k in ("old_reverse_A","upper_guard_mV",
            "peak_spare_A","FB_max_spare_pct","PG_hold_pct","lower_after_mV","reset_acquire_mV")])
    return rows


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--write",action="store_true")
    p.add_argument("--readback",action="store_true")
    p.add_argument("--jobs",type=int,choices=range(1,6),default=3)
    p.add_argument("--wave",type=int,help="emit a selected waveform to stdout")
    args=p.parse_args()
    if args.readback:
        require(not args.write,"no overwrite")
        readback()
        return
    entries=list(deck())
    with TemporaryDirectory() as d:
        e=build(d,code())
        if args.wave is not None:
            row,cmd=case("S%04d"%args.wave,**entries[args.wave][1],trace=True)
            root=Path(d)
            (root/"trial").write_text(cmd+"\n")
            run([e,"trial","out.csv","trace.csv"],cwd=d,check=True)
            return print((root/"trace.csv").read_text(),end="")
        with ProcessPoolExecutor(args.jobs) as pool:
            trials=[case("S%04d"%j,**kw) for j,(k,kw) in enumerate(entries)]
            rows=[]
            for j,result in enumerate(pool.map(solve,((e,q) for q in trials))):
                rows.append(dict(family=entries[j][0],required=admitted(*entries[j]),**result))
                if len(rows)%32==0:print("completed",len(rows),flush=True)
            table("ramp",rows,args.write)
            ids=set()
            for k in ("upper_guard_mV","lower_after_mV","peak_spare_A","old_reverse_A",
                      "FB_max_spare_pct","PG_hold_pct","negative_guard_mV","reset_acquire_mV"):
                ids.add(min((r for r in rows if r["required"]),key=lambda r:r[k])["id"])
                for cls in ("cross","restart","stress"):
                    ids.add(min((r for r in rows if (r["family"]==cls or
                             cls=="stress" and r["family"] not in ("cross","restart"))),
                             key=lambda r:r[k])["id"])
            tests=[case(t,**entries[int(t[1:])][1],step=.0025) for t in sorted(ids)]
            refined=list(pool.map(solve,((e,q) for q in tests)))
            table("ramp-fine",refined,args.write)
    readback()


if __name__=="__main__":
    main()
