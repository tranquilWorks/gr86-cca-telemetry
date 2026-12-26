"""Preserve divider self-response separately from undesired coupling."""
from pathlib import Path
import csv,subprocess,math
from argparse import ArgumentParser
from itertools import product
from tempfile import TemporaryDirectory
import native_tracking as nt
from check import BASE,require,save
from tracking import instrument


def modes():
    import numpy as np
    # Switch each resistance and each top capacitance independently.
    models=[]
    for top,second,bottom in product((-1,1),repeat=3):
        a=33200*(1.+.00625*top)+top*.30
        b=10000*(1.+.00235*second)+second*.05
        c=10000*(1.+.00235*bottom)+bottom*.05
        g,h,k=1./a,1./b,1./c
        G=np.array([[g+h,-h],[-h,h+k]])
        beta=c/(a+b+c)
        target=np.linalg.solve(G,np.array([g,0.]))
        require(abs(target[1]-beta)<1.e-10,"reference DC")
        for cm,ct,ca,cb in product((.3,1.5),(451.5,518.5),(0.,.12),(0.,.12)):
            # Terminal capacitances augment pin and routing loads.
            C=np.array([[cm+ca+cb,-cb],[-cb,ct+cb]])
            zero=np.linalg.solve(C,np.array([ca,0.]))
            eig,U=np.linalg.eig(np.linalg.solve(C,G)*1.e6)
            weights=U[1,:]*np.linalg.solve(U,target-zero)
            require(min(eig)>0. and abs(sum(weights)+zero[1]-beta)<1.e-9,'reference modes')
            models.append(dict(side="SD_REF",hi=top,mid=second,lo=bottom,mid_pF=cm,pin_pF=ct,top_pF=ca,inner_pF=cb,
               direct=zero[1],p=1./eig[0],q=1./eig[1],wp=weights[0],wq=weights[1],
               tau_us=sum(weights/eig)/beta,ratio=beta))
    for top,bottom,ct,body in product((-1,1),(-1,1),(5.,25.),(0.,.12)):
        a=40700*(1.+.00625*top)+.30*top
        c=10000*(1.+.00235*bottom)+bottom*.05
        beta=c/(a+c)
        direct=body/(body+ct)
        tau=1.e-6*(body+ct)/(1./a+1./c)
        models.append(dict(side="CARD_MON",hi=top,mid=0,lo=bottom,mid_pF=0.,pin_pF=ct,top_pF=body,inner_pF=0.,
              direct=direct,p=tau,q=1.,wp=beta-direct,wq=0.,tau_us=tau*(beta-direct)/beta,ratio=beta))
    return models


def source(models):
    # Exact linear-in-step solution at each terminal, including the
    # zero-time capacitor coupling and both exponential modes.
    code=instrument(nt.cpp())
    def group(side):
        return "{"+",".join("{"+",".join(format(m[k],".17g") for k in
             "direct p q wp wq ratio".split())+(",x.v[3],x.v[3]}" if side=="SD_REF" else ",x.v[4],x.v[4]}")
             for m in models if m["side"]==side)+"};"
    text="""
        struct M {
           double d,p,q,a,b,beta,y,z;
           static double lp(double &v,double x0,double x1,double s){
               double g=-expm1(-s);
               v+=(x0-v)*g+(x1-x0)*(1-g/s);
               return v;
           }
           double update(double x0,double x1,double h){
               return d*x1+a*lp(y,x0,x1,h/p)+b*lp(z,x0,x1,h/q);
           }
        };
        double bodylat=99,bodyoff=99,refmin=99,lagmax=-99,mint=0,offt=0;
        M refs[]="""+group("SD_REF")+"\n        M cards[]="+group("CARD_MON")
    assert code.count("double nextSample=first-10;")==1
    code=code.replace("double nextSample=first-10;",text+"\n        double nextSample=first-10;")
    text="""
        double rlo=99,rhi=-99,clo=99,cshift=-99,referred=99;
        for(auto &m:refs){
            double v=m.update(startv.u[3],endv.u[3],h);
            rlo=min(rlo,v);
            rhi=max(rhi,v);
            referred=min(referred,v/m.beta);
        }
        for(auto &m:cards){
            double v=m.update(startv.u[4],endv.u[4],h);
            clo=min(clo,v);
            cshift=max(cshift,v/m.beta-endv.u[4]);
        }
        if(t>=first-25.){
           const double bmin=1+(40700*.99375-.30)/(10000*1.00235+.05);
           double hold=clo-rhi-.005;
           double off=.30-endv.u[3]+(rlo-.005)*bmin-max(0.,cshift);
           if(hold<bodylat){bodylat=hold;mint=t;}
           if(off<bodyoff){bodyoff=off;offt=t;}
           refmin=min(refmin,referred);
           lagmax=max(lagmax,cshift);
        }
        """
    assert code.count("for(int z=0;z<13;++z)\n            trial")==1
    code=code.replace("for(int z=0;z<13;++z)\n            trial",text+"for(int z=0;z<13;++z)\n            trial")
    cols="bodylat,bodyoff,refmin,lagmax,mint,offt"
    code=code.replace('<<plateau_high<<',"<<plateau_high<<','<<"+"<<','<<".join(cols.split(","))+"<<")
    return code.replace('plateau_high_V','plateau_high_V,'+cols)


def cases():
    # L,W,T,D,E from body drawings, reduced cross-section with highest
    # plausible fringe and centered conductor position.
    for ref in ("R812","R819"):
        for high,mode,(step,extent) in product((False,True),(0,1,2),((.035,3.),(.020,4.))):
            p,w,l=(1.825,.825,1.4) if ref=="R812" else (1.65,.80,.95)
            h,t,er,body,lift=(.224,.080,4.6,9.8,.1) if high else (.203,.07,4.4,9.1,.060)
            if ref=="R812":
                parts=(1.8796,.6096,.508,.8382) if high else (2.032,.4064,.381,.6096)
            else:
                parts=(1.45,.50,.50,.55) if high else (1.55,.30,.30,.45)
            yield (ref,high),(p,w,l,h,t,*parts,lift,er,body,mode,step,extent)

def field(emit):
    from board_readback import native
    pads=native()["p"]
    points=list(cases())
    for name in ("R812","R819"):
        a,b=(p for p in pads if p["ref"]==name)
        pitch,w,d=next(params[:3] for (ref,high),params in points if ref==name)
        require(all(math.dist(p["size"],(w,d))<1.e-6 for p in (a,b)) and
                abs(math.dist(a["xy"],b["xy"])-pitch)<1.e-6,"end pad geometry")
    with TemporaryDirectory() as tmp:
        exe=Path(tmp)/"field"
        src=Path(__file__).parent/"terminals.cpp"
        subprocess.run(["g++","-O3","-std=c++17","-ffp-contract=off",str(src),"-o",str(exe)],check=True)
        args="".join(" ".join(map(str,param))+"\n" for (_,param) in points)
        raw=subprocess.run([str(exe)],text=True,check=True,input=args,capture_output=True).stdout
    rows=[]
    keys=("pitch_mm land_mm width_mm plane_mm copper_mm body_mm top_mm lower_mm height_mm "
          "lift_mm board substrate profile mesh_mm extent_mm").split()
    for ((name,high),params),line in zip(points,raw.splitlines(),strict=True):
        n,i,c,m,g=line.split()
        rows.append(dict(ref=name,upper=high,**dict(zip(keys,params,strict=True)),nodes=n,
                iterations=i,self_fF=float(c),mutual_fF=float(m),ground_fF=float(g)))
    emit("chip-field",rows)


def read(name):
    with (BASE/(name+"-HOLD.csv")).open() as f:
        return list(csv.DictReader(f))


def tracking(emit):
    models=modes()
    emit("mounted-poles",models)
    data=[]
    with TemporaryDirectory() as tmp:
        path=Path(tmp)
        exe=path/"test"
        src=path/"test.cpp"
        src.write_text(source(models))
        subprocess.run(["g++","-O3","-std=c++17","-ffp-contract=off",str(src),"-o",str(exe)],check=True)
        for key in ("native","extended"):
            refs={r["id"]:r for r in read("tracking-"+key)
                   if r["metric"] in ("lat7","lat8","off7","off8","ref_life")}
            rows=[]
            for batch in nt.batches((z for z in nt.grid(key=="extended") if z[0]["id"] in refs),8):
                rows.extend(nt.run((exe,list(batch))))
            cols=("bodylat","bodyoff","refmin","lagmax","mint","offt","lat7","lat8","off7","off8")
            for row in rows:
                require(row["all_pads"] and all(abs(float(refs[row["id"]][k])-row[k])<1.e-8
                      for k in cols[-4:]),"prior time-domain crossing")
                data.append(dict(trial=key,id=row["id"],**{k:row[k] for k in cols}))
            print(key,len(rows),*(min(r[k] for r in rows) for k in cols[:3]))
    emit("mounted-track",data)


def six(emit):
    from loaded_response import sweep
    rows=[]
    # PLTU, first RNCF, direct bypass. Last three entries are R814,
    # R820 and R816. Keep the R812-only pressure as a separate control.
    seen=((.0435,.030,.005,.030,.030,.030),(.09,.06,.005,.06,.06,.06),
          (.099,.0775,.005,.078,.078,.078),(.1,.12,.005,.1,.12,.10),
          (.156,.118,.005,.118,.118,.118),(.09,.06,.005,0.,0.,0.),(.10,.12,.005,0.,0.,0.))
    for index,body in enumerate(seen):
        data=sweep(body)
        for tag,treatment in product(("selected","socket","thick","bypass","full step"),
                                     ("self","isolated","matched","unloaded")):
            group=[r for r in data if r["mode"]==tag and r["comparison"]==treatment]
            require(len(group)==288,"four terminal loads x three midpoints x two card loads x two refs x six signs")
            low=min(group,key=lambda r:r["residual_mV"])
            args=dict(zip(("R812_pF","R819_pF","direct_pF","R814_pF","R820_pF","R816_pF"),body))
            rows.append(dict(index=index,**args,count=len(group),**low))
    emit("mounted-coupling",rows)

def timing(emit):
    import feedthrough as feed
    import numpy as np
    feed.np=np
    grid=np.arange(0.,12000.00001,.5)
    cases=read("input-feedthrough")
    data=[]
    # Compare complete monotone step responses, including the long tail.
    # A sampled 1/2 ns time gap conservatively encloses BOTH curves by
    # taking the later end of each passive interval and the first loaded
    # endpoint already at least as far, up to a part in 10^12.
    def sample(r,m,c,n,a,b,q):
        rho,v,tau=feed.step(r,m,c,n,a,b,q,modes=True)
        remain=v@np.exp(-np.outer(rho,grid))
        return remain,tau
    for row in cases:
        r=[float(row[k]) for k in ("R812","R819","R813","R821")]
        cp=[float(row[k]) for k in ("mid_pF","end_pF","return_pF","shunt812_pF","shunt819_pF","direct_pF")]
        fresh,tf=sample(r,*cp)
        base,t0=sample(r,*cp[:3],0.,0.,0.)
        # Passive delay of the same divider without any bridging.
        require(max(abs(base[-1]),abs(fresh[-1]))<1.e-14,"finite tail")
        monotone=(float(row["derivative"])>=-1.e-15 and np.min(np.diff(fresh))>=-1.e-14)
        require(monotone or row["selected"]=="False","time ordering")
        delays=[]
        for eps in (1.e-6,1.e-9,1.e-12):
            reach=np.searchsorted(fresh,base[1:]-eps)
            diff=.5*(reach-np.arange(len(reach)))
            delays.append(float(max(diff)))
        # Constant-slew settled lag shift. Integrating either normalized
        # step gives the exact piecewise-linear response. Compare both
        # ramps at the passive crossing and at the loaded crossing.
        shifts=[]
        for tracer in (False,True):
            ends=[]
            for cpv in (cp[:3]+[0.,0.,0.],cp):
                rho,v,_=feed.step(r,*cpv,modes=True)
                # 8V service down to latest warning or a 1mV near-target
                # start at the same fast rate. Work at normalized tap V.
                delta=.001 if tracer else 8.-6.78010997951
                lo,hi=0.,10000.
                for _ in range(40):
                    t=(lo+hi)*.5
                    trip=t-np.sum(v*np.expm1(-rho*t)/rho)
                    if trip*.00025<delta:
                        lo=t
                    else:
                        hi=t
                ends.append(hi)
            shifts.append(ends[1]-ends[0])
        data.append(dict(index=row["index"],sign=row["sign"],selected=row["selected"],
                       monotone=bool(monotone),steady_shift_ns=tf-t0,ramp_shift_ns=shifts[0],
                       near_shift_ns=shifts[1],tail_ppm_ns=delays[0],tail_ppb_ns=delays[1],
                       tail_ppt_ns=delays[2]))
    emit("mounted-lag",data)


def validate():
    field_rows=read("chip-field")
    require(len(field_rows)==24,"terminal body")
    for row,((ref,high),coords) in zip(field_rows,cases(),strict=True):
        require((row["ref"],row["upper"])==(ref,str(high)) and
                tuple(map(float,list(row.values())[2:17]))==coords and
                abs(float(row["self_fF"])-float(row["mutual_fF"])-float(row["ground_fF"]))<1.e-5,
                "electrode geometry and flux")
    for low,high in zip(field_rows[::2],field_rows[1::2],strict=True):
        require(abs(float(low["mutual_fF"])/float(high["mutual_fF"])-1.)<.025,"fF mesh")
    lag=read("mounted-lag")
    selected=[]
    for r,f in zip(lag,read("input-feedthrough"),strict=True):
        require(all(r[k]==f[k] for k in ("index","sign","selected")) and
                abs(float(r["steady_shift_ns"])-float(f["extra_delay_ns"]))<1.e-6,"transfer identity")
        if r["selected"]=="True":
            require(r["monotone"]=="True" and float(f["derivative"])>0. and
                    max(float(r[k]) for k in ("steady_shift_ns","near_shift_ns","ramp_shift_ns"))<0.,
                    "finite-slope monitor")
            selected.append(r)
    shift=max(float(r["tail_ppt_ns"]) for r in selected)+.5
    require(len(selected)==240 and 0.<shift<=11.,"minimum pulse crossing offset")
    for maximum in (4586.625,4643.25,4855.1):
        marker=[r for r in read("selector-load") if r["terminal"] in ("copper","added","fixed")
            and float(r["R811_ohm"])==maximum]
        timing=[min(float(r[k]) for r in marker)-shift for k in ("requested1p3_spare_ns","race2p2_spare_ns")]
        require(len(marker)==60 and ((min(timing)>0.)==(maximum!=4855.1)),"body and R811 timing")
        print("1 ppt tail plus grid, R811, marker and race reserve ns",shift,maximum,*timing)
    data=read("mounted-coupling")
    require(len(data)==140 and all(int(r["count"])==288 for r in data),"six-node scenarios")
    # Check the actual operating point on quick and full readback alike.
    # The terminal response is incremental. The independent installed DC
    # allocation must follow the current ground and comparator calculation.
    dc=max(float(r["DC_mV"]) for r in read("comparator-kick") if r["selected"]=="True")
    require(all(float(r["static_mV"])==dc and
                abs(float(r["residual_mV"])+float(r["dynamic_mV"])+dc-5.)<1.e-6
                for r in data),"stale six-node DC or residual")
    def minimum(tag,kind):
        rows=[r for r in data if r["mode"]==tag and r["comparison"]==kind]
        require([int(r["index"]) for r in rows]==list(range(7)),"terminal scenarios")
        return min(float(r["residual_mV"]) for r in rows)
    required=minimum("socket","self"),minimum("socket","isolated"),minimum("selected","self")
    failed=minimum("socket","matched"),minimum("bypass","self"),minimum("thick","self"),minimum("full step","self")
    require(min(required)>0. and max(failed)<0.,"coupled residual and controls")
    print("Six-node body cases and controls, mV",required,failed)
    poles=read("mounted-poles")
    ref=[float(r["tau_us"]) for r in poles if r["side"]=="SD_REF"]
    card=[float(r["tau_us"]) for r in poles if r["side"]=="CARD_MON"]
    require(len(ref)==128 and 3.60<min(ref)<=max(ref)<4.25 and
            len(card)==16 and .022<min(card)<=max(card)<.22,"bandwidth")
    rows=read("mounted-track")
    source={}
    for trial in ("native","extended"):
        for r in read("tracking-"+trial):
            if r["metric"] in ("lat7","lat8","off7","off8","ref_life"):
                source[trial,r["id"]]=r
        require(sum(key==trial for key,_ in source)==(75 if trial=="native" else 74),
                ("critical trajectories per age",trial))
    require(len(rows)==len(source)==149,"trajectory set")
    for r in rows:
        ref=source.pop((r["trial"],r["id"]))
        require(min(float(r["bodylat"]),float(r["bodyoff"]),float(r["refmin"])-3.11605)>0.
             and all(abs(float(ref[k])-float(r[k]))<1.e-8 for k in ("lat7","lat8","off7","off8")),
             "mounted transfer and original reference")
    print("Mounted rail hold/off and warning reference",*(min(float(r[k]) for r in rows)
            for k in ("bodylat","bodyoff","refmin")))


if __name__=="__main__":
    parser=ArgumentParser(description=__doc__)
    parser.add_argument("--write",action="store_true")
    parser.add_argument("--readback",action="store_true")
    args=parser.parse_args()
    require(not(args.write and args.readback),"mode")
    if not args.readback:
        for phase in (field,timing,six,tracking):
            phase(lambda name,rows:save(name,rows,args.write))
    validate()
