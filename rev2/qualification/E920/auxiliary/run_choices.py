"""Independent U1404 divider comparison on the 253 routing.

Oppose the same signed offsets for all parts. Check the aperture at 3.001 V
and the higher measured 3.34 V separately. Include filtered pickup, weak
input bias, gate loading, short retention and the full late excursion.
"""
from hashlib import sha256
from itertools import product
from math import exp,sqrt
from pathlib import Path
import csv,os,re,subprocess,tempfile
from report import HERE,require,table
from run_recross import GEOMETRY,network,returns
from run_monitor import node

CANDIDATES=((68100,19600,470000),(68100,19100,470000),(68100,18700,470000),
            (68100,18200,470000),(64900,18200,470000),(64900,18400,470000),
            (64200,18200,470000),(63400,18200,470000),(63400,18000,470000),
            (63400,17800,470000),(63400,18200,464000),(63400,18000,464000),
            (61900,17400,470000))
TT=.0125
CAP=52.54


def ideal(corner,source,rising,hold):
    # V, kOhm, pF and us. Start the remote and local capacitances at the
    # opposite rail. The modal solution has at most one stationary point.
    a,b,c,d,i=corner
    supply=2.97 if rising else 3.49
    y=(source/(a+b)+supply/d+.001*i)/(1./(a+b)+1./c+1./d)
    u=(1./a+1./b)*1000./hold
    v=1000./(b*hold)
    w=1000./(b*CAP)
    z=(1./b+1./c+1./d)*1000./CAP
    fast=.5*(u+z+sqrt((u-z)**2+4.*v*w))
    slow=(u*z-v*w)/fast
    x0,y0,target=(0.,0.,.610) if rising else (5.18,1.5,.3704)
    initial=w*x0-z*y0+(supply/d+.001*i)*1000./CAP
    m=(initial+fast*(y0-y))/(fast-slow)
    n=y0-y-m
    sense=1. if rising else -1.
    require(sense*(y-target)>0.,"unreachable comparator threshold")
    lo,hi=0.,50.
    for _ in range(44):
        t=.5*(lo+hi)
        q=y+m*exp(-slow*t)+n*exp(-fast*t)
        if sense*(q-target)>0.:hi=t
        else:lo=t
    return hi


def dc(parts,age,fg,rg):
    t,b,r=parts
    h=1./(1./((t+1000.)*(1+TT))+1./(b*(1+TT))+1./(r*1.05))
    k=h/(b*(1.-TT))
    move=5.*h/((t+1000.)*(1.-TT))+50.*h/(r*.95)+.00005*h
    pickup={}
    for site,uart,esp,mr,rail,wire,other in GEOMETRY:
        panel=((uart+esp+mr)*3.49+other*5.10)/26.46
        # Include four .25 mV measurement debits even when the same signal
        # can only move once. Treat each source independently in pressure.
        reversal=2.*panel+2.*fg+rg*k+move+1.
        pickup[site+"_mV"]=reversal
        pickup[site+"_full_mV"]=reversal+2.*(rail*3.49+wire*5.18)/26.46
        if site=="air":unfavorable=panel+fg+rg*k
    step=[]
    limits=[]
    for sa,sb,sc,sd,i in product((-1,1),repeat=5):
        ra=1000.*(1+TT*sa)
        rt=t*(1+TT*sb)
        rb=b*(1+TT*sc)
        rw=r*(1+age*sd)
        corner=(ra*.001,rt*.001,rb*.001,rw*.001,i)
        step.append([max(ideal(corner,v,rise,q) for q in (5.,60.))
             for v,rise in ((2.921,True),(3.26,True),(.38,False))])
        for sg,v in product((-.08,.08),(1.57,1.60,2.97,3.49)):
            zz,drive,branch=node(ra+rt,rb,rw,v,sg,i*1.e-6)
            def comp(raw):
                return drive-sg+(raw-drive)*zz/branch
            for x,y,z in product((-1.,1.),repeat=3):
                p,q,u=1130.*(1+TT*x),619.*(1+TT*y),2320.*(1+TT*z)
                path=p+q+u
                oppose=10.e-6*u+2.e-6*(q+u)
                def draw(volts):
                    return (volts-drive)/branch+(volts+oppose)/path
                raw=(drive/branch-oppose/path)/(1./path+1./branch)
                limits.append((1.e6*draw(3.001),1.e6*draw(3.34),comp(3.001)-.61,
                               comp(3.34)-.61,comp(raw) if v>=1.60 else 1.,
                               .3704-comp(.30)))
    # The upward lag allowance uses both RC eigenvalues and the whole
    # 25 mV/us supply excursion. Keep all plate and resistor body corners.
    lg=[]
    for signs in product((-1,1),(-1,1),(-1,1),(-age/.025,age/.025)):
        for cs,cf,bridge,body in product((.2,60.),(26.46,CAP),(.021,.141),(0.,.142)):
            for p in network(t,b,r,signs,cs,cf,bridge,body):
                if p['source']=='logic':
                    require(p['monotone'],"nonmonotone supply pickup")
                    lg.append((p['slow_ns']+p['fast_ns'])*p['settled']*.025*1.001)
    c3,c34,at3,at34,off,low=zip(*limits)
    first,second,fall=(max(q) for q in zip(*step))
    reserve=min(off)*1000.-unfavorable
    with (HERE.parent/'interlock/monitor-burden-HOLD.csv').open() as stream:
        old=next(q for q in csv.DictReader(stream) if q["R831_drift"]=="0.05" and q["pin_V"]=="-0.3")
    spare=float(old["veto_uA"])+float(old["pull_uA"])-3.79e6/(r*(1.-age))
    return dict(R829=t,R830=b,R831=r,RT_fraction=age,load_3V001_uA=max(c3),
         load_3V340_uA=max(c34),veto_spare_uA=spare,**pickup,
         raw_3V001_mV=min(at3)*1000.,raw_3V340_mV=min(at34)*1000.,
         pickup_3V001_mV=min(at3)*1000.-pickup["air_full_mV"],
         pickup_3V340_mV=min(at34)*1000.-pickup["air_full_mV"],
         pickup20_425_mV=min(at3)*1000.-20.425,quiet_low_mV=min(low)*1000.,
         partial_mV=reserve,ramp_mV=reserve-max(lg),lag_mV=max(lg),
         rise_3V001_us=first,rise_3V340_us=second,fall_us=fall)


def text(point,load,cgd,tick):
    # Extract case 59 with the supervisor high-Z and +50 uA fault source.
    # Squeeze R164 to the opposite corner, extend the Q153 Miller term,
    # and subtract the complete excursion from the secure voltage.
    replacements={"Rmr59":str(point["R830"]*(1.+TT)),
        "R829x59":str(point['R829']*(1.-TT)),
        "R831x59":str(point['R831']*(1.-point['RT_fraction'])),
        "R164x59":str(4420.*(1.-TT)), "Cgd59":str(cgd)+"p",
        "Cextra59":str(load)+"p"}
    c=[]
    for line in (HERE/"RUN-buffer.cir").read_text().splitlines():
        tag=line.split()[0]
        if not (tag in ("E920","Vbias",".options") or re.search(r"\D59$",tag)):continue
        if tag in replacements:
            line=line.rsplit(" ",1)[0]+" "+replacements.pop(tag)
        c.append(line)
    require(not replacements and any(line.startswith("Iraw59 ") for line in c),
            "loaded 59 circuit")
    c.append(".meas tran anchor WHEN v(raw59)=2.523 FALL=1")
    for field,offset in [("plain",0.),("air",point["air_full_mV"]),
                 ("flood",point["flood_full_mV"]),("extra",point["extra_full_mV"])]:
        c.append(f".meas tran {field} WHEN v(input59)={.2904-offset*.001:.10f} FALL=LAST")
    return "\n".join(c)+f"\n.tran {tick}n 150u 0 {tick}n\n.end\n"


def proof(data,spice):
    name="RUN-divider-pulses"
    rows=[]
    if not spice:
        with (HERE/(name+"-HOLD.csv")).open() as stream:cached=iter(list(csv.DictReader(stream)))
    with tempfile.TemporaryDirectory() as folder:
        for index,load,cgd in product(range(len(data)),(52.54,78.5),(100,157)):
            q=data[index]
            for tick in ((10.,2.5) if cgd==157 and load==78.5 and
                         q["RT_fraction"]==.05 else (10.,)):
                deck=text(q,load,cgd,tick)
                if spice:
                    Path(folder,"rated.cir").write_text(deck)
                    result=subprocess.run([os.getenv("NGSPICE","ngspice"),"-n","-b","rated.cir"],
                                  cwd=folder,capture_output=True,text=True,timeout=45,check=True)
                    values={k:float(v)*1.e6 for k,v in re.findall(
                           r"^(anchor|plain|air|flood|extra)\s*=\s*([0-9.eE+\-]+)",result.stdout,re.M)}
                else:
                    hold=next(cached)
                    values={k:float(hold[k+"_us"]) for k in ("anchor","plain","air","flood","extra")}
                require(len(values)==5 and min(values.values())>85. and
                        values["plain"]<values["air"]<values["flood"]<values["extra"]<150.,
                        "falling threshold order")
                times={k+"_us":values[k] for k in ("anchor","plain","air","flood","extra")}
                margins={k+"_guard_us":13.9-(values[k]-values["anchor"])
                         for k in ("plain","air","flood","extra")}
                rows.append(dict(index=index,total_pF=load,Cgd_pF=cgd,dt_ns=tick,
                   deck=sha256(deck.encode()).hexdigest(),**times,**margins))
    return rows


def compare(emit,spice):
    fg,rg=returns(lambda *unused:None)
    results=[dc(p,a,fg,rg) for p,a in product(CANDIDATES,(.025,.05))]
    pulses=proof(results,spice)
    emit("RUN-divider-pulses",pulses)
    for i,r in enumerate(results):
        def head(field,cap):
            return min(s[field+"_guard_us"] for s in pulses if s["index"]==i and s["total_pF"]==cap)
        r.update(fitted_air_us=head("air",52.54),fitted_flood_us=head("flood",52.54),
                 extreme_air_us=head("air",78.5),extreme_flood_us=head("flood",78.5),
                 extreme_extra_us=head("extra",78.5))
    emit("RUN-divider-choice",results)
    current,alt=results[1],results[23]
    require(current["fitted_air_us"]>0.>current["extreme_flood_us"] and
            alt["extreme_flood_us"]>0.>alt["extreme_extra_us"] and
            min(current["ramp_mV"],alt["ramp_mV"])>0. and
            alt["pickup_3V001_mV"]<current["pickup_3V001_mV"] and
            alt["veto_spare_uA"]>20. and
            max(current["rise_3V001_us"],alt["rise_3V001_us"])<1.75 and
            any(r["rise_3V001_us"]>1.75 for r in results) and
            any(r["ramp_mV"]<0 for r in results),"RUN choice coverage")
    print("RUN alternatives, guard us / partial ramp mV / pickup mV / veto spare uA",
          [(x["extreme_flood_us"],x["ramp_mV"],x["pickup_3V001_mV"],x["veto_spare_uA"])
           for x in (current,alt)])


if __name__=="__main__":
    import argparse
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--write",action="store_true")
    parser.add_argument("--spice",action="store_true")
    args=parser.parse_args()
    compare(lambda n,data:table(n,data,args.write),args.spice or args.write)
