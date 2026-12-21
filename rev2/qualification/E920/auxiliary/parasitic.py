"""Additional COMP and VSENSE capacitance on the issued regulator.

These stress witnesses supplement, and never truncate, the full solver grid.
"""
from argparse import ArgumentParser
from concurrent.futures import ProcessPoolExecutor
from csv import DictReader
from hashlib import sha256
from math import dist
import sys
from tempfile import TemporaryDirectory

from board_readback import native,E
from report import HERE,require,table
from crossed import batches
from b_sweep import digest
import retune as t
import switching as s
import balance

sys.path.append(str(E/"interlock"))
from copper import cf

NETS=("3V3_COMP","/Power_3V3/3V3_COMP_ZERO","3V3_FB_ADJ")


def board():
    return sha256((E/"cad/GR86_Rev1.kicad_pcb").read_bytes()).hexdigest()


def sample_board():
    d=native()
    rows=[]
    stamp=board()
    for net in NETS:
        wires=[x for x in d["t"] if x["n"]==net]
        pads=[x for x in d["p"] if x["n"]==net]
        vias=[x for x in d["v"] if x["n"]==net]
        require(pads and wires and not vias and all(x["l"]==5 for x in wires),
                ("compensation routing",net))
        span=sum(dist(w["a"],w["b"]) for w in wires)
        line=sum(dist(w["a"],w["b"])*cf(w["w"],w["l"]) for w in wires)
        plate=.00885419*4.4/.203*sum(x["size"][0]*x["size"][1] for x in pads)
        rows.append(dict(board=stamp,net=net,tracks=len(wires),length_mm=span,
                 pads=" ".join(sorted(p["ref"]+"."+p["num"] for p in pads)),vias=len(vias),
                 line_pF=line,pad_pF=plate,screen_pF=1.5*(line+plate)))
    return rows


def tracks():
    with (HERE/"comp-wire-HOLD.csv").open() as f:
        records=list(DictReader(f))
    require(tuple(x["net"] for x in records)==NETS and
            all(r["board"]==board() and 0.<float(r["screen_pF"])<=5. for r in records),
            "compensation readback")
    return tuple(float(r["screen_pF"]) for r in records)


def shifted(inputs,setting,values):
    cp,cz,cg=values
    for name,arguments in t.adjust(inputs,setting,1800.):
        rc,z,p,c=arguments["setting"]
        info,cmd=s.sample(name,**(arguments|dict(setting=(rc,z+cz,p+cp,c))))
        # C170 feeds forward from a separate terminal. The shunt on VSENSE
        # changes only its beta denominator. With d=1+Rtop/Rbottom, replace
        # d by d*C170/(C170+Csh) only in the dynamic multiplier. DC gain,
        # individual pickup voltages and error-amplifier clamps stay intact.
        original=info["feedback_scale"]
        adjusted=original/(1.+cg/c)
        vals=cmd.split()
        require(float(vals[180])==original and float(vals[181])==info["R155_ohm"]
                and adjusted>2.,"transfer signature")
        vals[180]=str(adjusted)
        info["feedback_scale"]=adjusted
        yield info," ".join(vals)


def job(item):
    exe,cases=item
    return s.motion(exe,cases)


def settings(actual):
    return (("retired",16500.,(0.,0.,0.)),("no-extra",19100.,(0.,0.,0.)),
            ("wire",19100.,actual),("wire+2",19100.,tuple(x+2 for x in actual)),
            ("wire+5",19100.,tuple(x+5 for x in actual)),
            ("instrument",19100.,(10.,2.,20.)),("heavy",19100.,(25.,10.,40.)))


def banks():
    cases=[]
    balance.inventory(lambda name,rows:cases.extend(rows))
    # The stress is hypothetical because no guaranteed end-of-life DC
    # bias curve is supplied. The 53/38 and 12 uF gates stay unchanged.
    chosen=[(.90,.95,1.,.95),(.90,.90,.8,.60),(.85,.90,.8,.60),
            (.90,.75,.8,.60),(.70,.75,.4,.60)]
    for qr in chosen:
        yield next(r for r in cases if r["years"]==10 and r["reference_h"]==1 and
                (r["age_factor_others"],r["bias22"],r["bias801"],r["bias_small"])==qr)


def solve(jobs):
    dynamic,ac=t.select(False),t.select(True)
    actual=tracks()
    results={"comp-pressure":[],"bank-pressure":[]}
    grid=[(label,rc,values,None) for label,rc,values in settings(actual)]
    grid.extend(("wire+5",19100.,tuple(x+5. for x in actual),bank) for bank in banks())
    with ProcessPoolExecutor(jobs) as pool,TemporaryDirectory() as tmp:
        exe=s.build(tmp,s.pulsed())
        for label,rc,values,bank in grid:
            load={} if bank is None else dict(cs=bank["local_uF"],cb=bank["remote_uF"],
                                               bank=bank["SD_board_uF"])
            def inputs(deck):
                return shifted([(key,cfg|load) for key,cfg in deck],rc,values)
            waves=[r for part in pool.map(job,((exe,q) for q in batches(inputs(dynamic),4))) for r in part]
            loops=list(pool.map(s.ac,(info for info,cmd in inputs(ac))))
            row=dict(trial=label,R183_ohm=rc,COMP_added_pF=values[0],ZERO_added_pF=values[1],
                     VSENSE_added_pF=values[2],drift_ppm=2000)
            if bank is not None:
                row.update(bank)
            for tag,sub,flag,metrics in (("step",waves,"all_pads",t.DYNAMIC),("ac",loops,"ac",t.LOOP)):
                row[tag+"_sha256"]=digest(sub)
                row[tag+"_count"]=len(sub)
                row[tag+"_misses"]=sum(not r[flag] for r in sub)
                for k in metrics:
                    low=min(sub,key=lambda z:z[k])
                    row[k]=low[k]
                    row[k+"_case"]=low["id"]
            results["bank-pressure" if bank is not None else "comp-pressure"].append(row)
    return results


def main():
    p=ArgumentParser(description=__doc__)
    p.add_argument("--write",action="store_true")
    p.add_argument("--readback",action="store_true")
    p.add_argument("--jobs",type=int,choices=range(1,6),default=3)
    args=p.parse_args()
    require(not (args.write and args.readback),"reading compensation")
    if not args.readback:
        table("comp-wire",sample_board(),args.write)
        for name,rows in solve(args.jobs).items():
            table(name,rows,args.write)
    with (HERE/"comp-pressure-HOLD.csv").open() as f:
        data=list(DictReader(f))
    require([x["trial"] for x in data]==[x[0] for x in settings(tracks())],"parasitic grid")
    with (HERE/"bank-pressure-HOLD.csv").open() as f:
        stress=list(DictReader(f))
    for r,expected in zip(stress,banks(),strict=True):
        require(all(abs(float(r[k])-v)<1e-6 for k,v in expected.items()),"installed bank stress")
    require(int(stress[0]["step_misses"])==int(stress[0]["ac_misses"])==0 and
            int(stress[-1]["step_misses"])>0 and int(stress[-1]["ac_misses"])>0,"aging controls")
    for tname,ac in (("step",False),("ac",True)):
        expected=len(t.select(ac))
        require(expected and all(int(x[tname+"_count"])==expected for x in data+stress),"extrema count")
    require(int(data[0]["step_misses"])>0,"retired compensation")
    selected=data[1:5]
    require(all(int(x["step_misses"])==int(x["ac_misses"])==0 and
            min(float(x[k]) for k in t.LOOP+t.DYNAMIC)>0 for x in selected),"added parasitics")
    print("Compensation wire and extra 5 pF, minimum low/high mV, PM and GM reserve",
          *(min(float(x[k]) for x in selected) for k in ("low_mV","high_mV",*t.LOOP)))


if __name__=="__main__":
    main()
