"""Audit a held U801 open-path survey against an A08 run. Read only. See CARD_SAG.md."""
import argparse
import csv
from hashlib import sha256
import io
import json
from pathlib import Path
import re
import sys

E=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(E/"operator"))
import interlock as gate
import launch
import product

OFFSETS=(-15000,-10000,-7000,-5000,-4000,-3000,-2000,-1500,-1000,-750,-500,-250,
         -100,0,100,250,500,750,1000,1500,2000,4000,8000,15000,25000)
LOADS=(88000,183670,244000,248000)
HOST={"c201":(240000,10000),"c204":(233930,6000)}
REF=dict(source="C801.1-.2",card="J801.4-.6",trigger="U804.5-.6",
         contact="J801 seated",request="GPIO42",pg="CORE_RAILS_GOOD",
         path="U801 high-Z",mode="held",trigger_nv=-5000000,
         sign="U801 opening minus host release end",current="positive into load")
FLAGS=("timebase calibrated unclipped simultaneous fixture_only on_at_open "
       "isolated_sink no_early_crossing no_other_fault no_reset "
       "retained_veto authenticated_reader actual_worker").split()
VALUES=("steady_ns path_ns sink_ns level_before_uv level_after_uv bracket_ns "
        "observed_contact_errors pg_min_uv request_min_uv start_ua load_ua "
        "feed_peak_ua current_error_ua timing_error_ns ceff_pf ceff_error_pf").split()+[
    site+"_"+key for site in HOST for key in ("from_ua","to_ua","start_ns","end_ns")]
RAIL="start_ns end_ns source_min_uv source_max_uv card_min_uv card_max_uv delta_min_uv delta_max_uv".split()
EVENT=(*gate.MEASURE,*gate.veto.FIELDS)


def require(ok,why):
    if not ok:
        raise ValueError("U801 "+why)


def recipe():
    for speed in gate.SPEEDS:
        for draw in LOADS:
            for state,t in [("high",None),("low",None)]+[("release",x) for x in OFFSETS]:
                yield dict(speed_khz=speed,target_ua=draw,state=state,offset_ns=t)


def integers(d,names):
    require(type(d)is dict and d.keys()==set(names) and
            all(type(x)is int and abs(x)<=10**12 for x in d.values()),"integer fields")


def voltages(bands,d,s,opening,end):
    """Both rails use local returns. Check simultaneous differences, not unpaired peaks."""
    u=d["level_err_uv"]
    edge=d["edge_err_ns"]+d["skew_ns"]
    require(type(bands)is list and 3<=len(bands)<=256,"rail coverage")
    first=None
    peak=0
    delivery=0
    # Oppose path marker and acquisition boundary errors. A coarse
    # interval overlapping the latest possible break has to pass in full.
    # The comparator origin is common to these relative times.
    last_live=opening+s["timing_error_ns"]+edge
    stops=set()
    for band in bands:
        integers(band,RAIL)
        a,b,lo,hi,cl,ch,minus,plus=(band[k] for k in RAIL)
        require((a<=s["steady_ns"]-edge if first is None else a==first) and
                a<b and d["start_ns"]<=a and b<=d["through_ns"],"rail gap")
        require(3116050+u<lo<=hi<=3460000-u and
                2700000+u<=cl<=ch<=3460000-u,"local rail")
        # The four extrema share the very same time samples. At the
        # instant of each single-rail extreme, the signed difference
        # must still lie within the bounds stated for this interval.
        require(lo-ch<=minus<=min(lo-cl,hi-ch) and
                max(lo-cl,hi-ch)<=plus<=hi-cl,"impossible simultaneous delta")
        peak=max(peak,abs(minus),abs(plus))
        if a<=last_live:
            delivery=max(delivery,plus)
        first=b
        stops.add(b)
    require({opening,0}<=stops and first>=end+2*edge,"missing rail interval")
    require(peak+2*u<=300000,"absolute rail mismatch")
    require(delivery+2*u<=50000,"pre-cut delivery")
    return peak+2*u,delivery+2*u


def profile(c,d,s,bands):
    """Use signed times relative to the first actual falling comparator crossing."""
    integers(s,VALUES)
    gate.trial(d,"held","open")
    gate.active(d,c["speed_khz"],"mount","open")
    upper=101 if c["speed_khz"]==10000 else 201
    require(d["host_rises"]<=upper,"clock count")
    u=d["level_err_uv"]
    edge=d["edge_err_ns"]+d["skew_ns"]
    e=s["timing_error_ns"]
    a=s["current_error_ua"]
    origin=d["origin_err_ns"]
    require(0<u<=1000 and edge+origin<=20 and 0<2*e<=20 and a>0,"instrument errors")
    require(d["clock_supply_max_uv"]+u<=3460000,"socket ceiling")
    require(s["observed_contact_errors"]==0 and d["core75_ns"]>edge+origin and
            all(4*(s[k]-u)>=3*(d["logic_max_uv"]+u) and s[k]<=d["logic_max_uv"]+2*u
                for k in ("pg_min_uv","request_min_uv")),"held baseline")
    # Bound even the local secant with both endpoint voltages and
    # both bracket times opposed. The complete local minimum over
    # the trace (not just this secant) remains a metrology input.
    du=d["trigger_err_uv"]
    require(s["level_before_uv"]-du>-5000>s["level_after_uv"]+du and
            edge<s["bracket_ns"]<=origin-edge and
            (s["level_before_uv"]-s["level_after_uv"]-2*du)*1000>=
            d["slew_floor_uv_us"]*2*(s["bracket_ns"]+edge),"trigger bracket")
    opening,sink=s["path_ns"],s["sink_ns"]
    require(d["link_first_ns"]+edge<opening-e and
            opening+e<sink-e and sink+e<-origin and
            opening+e<d["clock_sel_ns"]-edge and
            opening-e<=d["switch_idle_ns"]+d["switch_err_ns"]<sink-e,"path order")
    require(0<s["feed_peak_ua"]<=244000-a and
            s["start_ua"]<=s["feed_peak_ua"]+2*a,"upstream load")
    # The independent delivery screen assumes 206.5 mOhm. Do not
    # round the inferred drop to mV or use it as the measured drop.
    feed=s["feed_peak_ua"]+a
    require(feed*413<=2*50000000,"206.5 mOhm delivery screen")
    def target(value,goal,err=a):
        return 100*(abs(value-goal)+err)<=goal
    load=c["target_ua"]
    require(target(s["start_ua"],183670) and target(s["load_ua"],load),"socket load")
    # Measure effective differential capacitance during the fall.
    # C806 is diode fed. Its full capacitance still counts for the
    # independent inrush and discharge ceilings in gate.trial().
    pf,pe=s["ceff_pf"],s["ceff_error_pf"]
    require(pe>0 and 8000000+pe<=pf<=8160000-pe and
            pf-pe<=d["base_pf"]+d["c812_pf"]+2*d["socket_cap_err_pf"],
            "effective capacitance")
    v,dv=d["gate_slew_uv_us"],d["gate_slew_err_uv_us"]
    low,high=v-dv,v+dv
    require(low*(pf-pe)<=10**6*(s["load_ua"]+a) and
            high*(pf+pe)>=10**6*(s["load_ua"]-a),"slew and charge disagree")
    if load in (88000,244000,248000):
        floor=10000 if load==88000 else 30000
        require(floor<=low<=high<=floor+1000,"socket slew")
        require(d["slew_floor_uv_us"]<=19*floor//100,"local slope credit")
    first=opening
    release=c["state"]=="release"
    edges=[]
    for name,(high,low) in HOST.items():
        before,after,start,finish=(s[name+"_"+k] for k in ("from_ua","to_ua","start_ns","end_ns"))
        if release:
            require(target(before,high) and target(after,low) and
                    target(before-after,high-low,2*a),"host step")
            require(90+2*e<=finish-start<=110-2*e and
                    finish+e<d["through_ns"]-edge,"host slew")
            require(abs(opening-finish-c["offset_ns"])+2*e<=20,"release offset")
            edges.append((start,finish))
            first=min(first,start)
        else:
            goal=high if c["state"]=="high" else low
            require(target(before,goal) and target(after,goal) and start==finish==0,
                    "stationary host")
    if release:
        require(all(abs(x-y)<=2*e for x,y in zip(*edges)),"host alignment")
    require(d["link_first_ns"]+e+edge<=s["steady_ns"]<=first-1000000-2*e,
            "settled prehistory")
    end=max(d[k] for k in ("clock_sel_ns","clock_open_ns","clock_vil_ns","bus_open_ns",
                           "last_pass_ns","sel4_ns","sel10_ns"))
    require(end+edge+origin<=800,"complete isolation")
    mismatch,delivery=voltages(bands,d,s,opening,end)
    return dict(delta_upper_uv=mismatch,delivery_upper_uv=delivery,break_upper_ns=end+edge+origin,
                feed_upper_ua=feed,screen_upper_nv=(feed*413+1)//2)


def parent(run):
    folder=run.parent
    require(run.is_absolute() and run.resolve()==run,"parent path")
    root=gate.vault(folder)
    digest=launch.hashed(folder,run.name)
    meta=gate.read(folder,run.name,digest)
    require(all(meta[k]==v for k,v in product.run_fields().items()) and
            all(meta[k] for k in gate.BIND),"parent identity")
    review=meta["artifacts"]["interruption_review"]
    token=review["acquisition_id"]
    require(type(token)is str and re.fullmatch("[0-9a-f]{32}",token) and int(token,16),
            "acquisition")
    require(review["sha256"]!=meta["artifacts"]["power_cuts"]["sha256"],"shared artifact")
    for key in ("interruption_review","power_cuts"):
        blob=meta["artifacts"][key]
        path=folder/blob["file"]
        require(path.is_relative_to(folder) and path.resolve()==path and path.stat().st_size>0 and
                gate.digest(blob["sha256"]) and launch.hashed(path.parent,path.name)==blob["sha256"],
                "parent artifact")
    data=path.read_bytes()
    require(sha256(data).hexdigest()==blob["sha256"],"changed cuts")
    rows=csv.DictReader(io.StringIO(data.decode("utf-8")),strict=True)
    require(len(set(rows.fieldnames))==len(rows.fieldnames),"duplicate cuts column")
    indices={}
    seen=set()
    for row in rows:
        require(None not in row and None not in row.values(),"malformed cuts")
        key=row["interlock_index"]
        if row["t_us"]=="0":
            phase=row["phase"]
            require([*indices,phase]==gate.CUTS[:len(indices)+1],"phase order")
            gate.bundle(root,gate.identify(meta,token,phase),key,seen)
            indices[phase]=key
        else:
            require(not key,"phase index")
    require(list(indices)==gate.CUTS and len(seen)==42,"original inventory")
    return root,seen,dict(run_sha256=digest,acquisition_id=token,phases=indices,
                          reference=REF,disposition="HOLD")


def audit(run,index=None):
    root,seen,base=parent(run)
    if index is None:
        return dict(base,cases=[dict(c,scope="",checks=dict.fromkeys(FLAGS),
                    event=dict.fromkeys(EVENT),measure=dict.fromkeys(VALUES),
                    bands=[dict.fromkeys(RAIL) for _ in range(3)]) for c in recipe()])
    require(index.parent==root and index.suffix==".json" and gate.digest(index.stem),
            "index path")
    doc=gate.read(root,index.name,index.stem)
    cases=doc["cases"]
    require(type(doc["reference"]["trigger_nv"])is int and
            doc==dict(base,cases=cases) and type(cases)is list and
            len(cases)==sum(1 for _ in recipe()),"parent or inventory")
    results=[]
    for slot,(c,w) in enumerate(zip(recipe(),cases,strict=True)):
        require(type(w)is dict and w.keys()==set(c)|{"scope","checks","event","measure","bands"}
                and all(w[k]==v and type(w[k])is type(v) for k,v in c.items()),"slot order")
        checks=w["checks"]
        require(type(checks)is dict and set(checks)==set(FLAGS)
                and all(v is True for v in checks.values()),"witnesses")
        raw=w["scope"]
        require(gate.digest(raw) and raw not in seen,"reused waveform")
        seen.add(raw)
        owner=gate.read(root,raw+".owner.json")
        require(type(owner.get("slot"))is int and owner==dict(slot=slot,index=index.stem,
                parent=base["run_sha256"],step="A08-U801"),"scope owner")
        gate.read(root,raw+".scope",raw,binary=True)
        results.append(profile(c,w["event"],w["measure"],w["bands"]))
    return dict(index=index.stem,cases=len(results),disposition="HOLD",
                maximum={k:max(r[k] for r in results) for k in results[0]})


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("run",type=Path)
    parser.add_argument("index",type=Path,nargs="?")
    args=parser.parse_args()
    print(json.dumps(audit(args.run,args.index),indent=2,sort_keys=True))
