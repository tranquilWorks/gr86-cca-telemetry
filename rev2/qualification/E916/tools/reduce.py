"""Seal focused traces, recount all raw intervals, and verify comparisons offline."""
import csv
from hashlib import sha256
import io
import json
from itertools import groupby
from pathlib import Path
import math
import sys
import zipfile

from physical import NAMES

E=Path(__file__).resolve().parents[1]
P=E/"power"
R=E.parents[1]/"reviews/B3-E9/f4c8288"
SOURCE=R/"switching-HOLD.zip"
PRIOR=R.parent/"66abbcd/controlled-replay-HOLD.json"
CTRL={"control-1.25":"ctrl","low-reserve-0.3125":"reserve-0.3125","low-slow-soft-0.625":"slow-0.625"}
ARCHIVE={"orig-0.625","balanced-0.625","orig-1.25","balanced-1.25"}
TAGS=sorted(ARCHIVE|set(CTRL))+list(NAMES)


def require(test,reason):
    if not test:
        raise ValueError(reason)


def csvdata(rows):
    out=io.StringIO()
    w=csv.DictWriter(out,list(rows[0]),lineterminator="\n")
    w.writeheader()
    w.writerows(rows)
    return out.getvalue().encode()


def records(raw):
    return list(csv.DictReader(io.StringIO(raw.decode())))


def hash16(raw):
    return sha256(raw).hexdigest()


def write(path, content, flag):
    if flag:
        path.parent.mkdir(exist_ok=True)
        path.write_bytes(content)
    require(path.read_bytes()==content,path)


def envelope(path, blobs):
    with zipfile.ZipFile(path,"w") as z:
        for key,b in sorted(blobs.items()):
            z.writestr(zipfile.ZipInfo(key,(2026,12,20,0,0,0)),b,compress_type=zipfile.ZIP_DEFLATED,compresslevel=7)


def path16(tag,folder=P):
    return folder/"pulses"/(tag+".zip")


def pack(tag,work,folder=P):
    reference=tag not in NAMES
    root=work/("reference" if reference else "c-"+tag)
    data=json.loads((root/"solver-HOLD.json").read_text())
    require(data["solver"]==hash16((root/"power/meter16.cpp").read_bytes())==data["build"]["source"],tag)
    n,= [i for i,r in enumerate(data["cases"]) if (r["env"]["EDGE16"]==tag if reference else r["case"]==tag)]
    sim=data["cases"][n]
    data["cases"]=[sim]
    if not reference:
        sim["settings"]="C162 from zero, U152 state law, no fixed precharge"
    case=records((root/"cases-HOLD.csv").read_bytes())[n]
    dt=float(case["dt_ns"])
    phases=[r for r in records((root/"phases-HOLD.csv").read_bytes()) if r["case"]==case["case"] and float(r["dt_ns"])==dt]
    require(len(phases)==(6 if not case["sag_V"] else 8),tag)
    stem=sim["env"]["EDGE16"]
    lag=round(float(sim["env"].get("LAG16",0))*1e9/dt)
    one=round(1e6/dt)
    write0,write1=lag+7*one,lag+8*one
    a,b=lag+24*one,lag+29*one
    total=short=guard=cut=blocked=0
    min_period=min_off=1e20
    last=None
    h=sha256()
    output=io.BytesIO()
    # Walk every pair, including the settling tails. Keep every violation,
    # startup detail, every write, complete 24-29 ms window and transitions.
    with (root/(stem+".csv")).open("rb") as stream:
        header=next(stream)
        h.update(header)
        output.write(header)
        previous=-1
        for line in stream:
            h.update(line)
            cols=line.split(b",")
            i,j=int(cols[0]),int(cols[1])
            period=(j-i)*dt
            end,off=float(cols[3]),float(cols[4])
            state=int(cols[17])
            require(last in (None,i) and j>i and abs(period-end-off)<.001,(tag,i,j))
            last=j
            free=off-(250 if end<300 else 50)
            min_period=min(period,min_period)
            min_off=min(free,min_off)
            total+=1
            short+=period<1000
            guard+=period<1001+2*dt
            cut+=int(cols[5])
            blocked+=int(cols[8])
            if (i<one*1.2 or i<=write1 and j>=write0 or a<i<j<b
                or cols[5:8]!=[b"0"]*3 or int(cols[8]) or free<-.0001
                or period<1001+2*dt or state!=previous or total%10000==0):
                output.write(line)
            previous=state
    require(total+1==sum(float(r["starts"]) for r in phases),("starts",tag,total))
    metrics=dict(pairs=total,short=short,project_failures=guard,min_period_ns=min_period,
                 min_free_ns=round(min_off,6),cuts=cut,blocked_ns=blocked*dt,all_edges_sha256=h.hexdigest())
    blobs={"pairs.csv":output.getvalue(),"audit.csv":(root/(stem+".audit")).read_bytes(),
           "phases.csv":csvdata(phases),"case.csv":csvdata([case]),
           "solver.json":(json.dumps(data,indent=1,allow_nan=False)+"\n").encode(),
           "totals.json":(json.dumps(metrics,indent=1)+"\n").encode()}
    if not reference:
        blobs["states.csv"]=(root/(stem+".states")).read_bytes()
    path16(tag,folder).parent.mkdir(exist_ok=True)
    envelope(path16(tag,folder),blobs)
    print("sealed",tag,total,path16(tag,folder).stat().st_size,flush=True)


def close(a,b):
    try:
        return math.isclose(float(a),float(b),rel_tol=1e-8,abs_tol=1e-9)
    except ValueError:
        return a==b


def check(tag,truth,summary,z0,folder=P):
    reference=tag not in NAMES
    with zipfile.ZipFile(path16(tag,folder)) as z:
        stock={"pairs.csv","audit.csv","phases.csv","case.csv","solver.json","totals.json"}
        if not reference:
            stock.add("states.csv")
        require(sorted(z.namelist())==sorted(stock),tag)
        files={k:z.read(k) for k in stock}
    case,=records(files["case.csv"])
    phases=records(files["phases.csv"])
    data=json.loads(files["solver.json"])
    totals=json.loads(files["totals.json"])
    sim,=data["cases"]
    require(data["inputs"]==json.loads(PRIOR.read_bytes())["inputs"] and
            data["status"]==case["status"]=="HOLD" and sim["case"]==case["case"],"solver inputs")
    require(data["build"]["source"]==data["solver"] and
            data["build"]["flags"]==["g++","-std=c++17","-O3","-ffp-contract=off"],"build")
    if reference:
        expected=truth[CTRL.get(tag,tag)]
        require(set(case)==set(expected)-{"test"},(tag,set(case)^set(expected)))
        for key,val in case.items():
            if key=="case" and tag in ARCHIVE:
                require(val==tag.split("-")[0] and expected[key]=="high-short-crank",tag)
                continue
            require(close(val,expected[key]),(tag,key,val,expected[key]))
    dt=float(case["dt_ns"])
    lag=float(sim["env"].get("LAG16",0))*1e6
    audit={k:float(v) for k,v in csv.reader(io.StringIO(files["audit.csv"].decode()))}
    require(audit["KCL_A"]<1e-7 and all(math.isfinite(v) for v in audit.values()),"balance")
    ph={row["phase"]:row for row in phases}
    require(len(ph)==len(phases)==(8 if case["sag_V"] else 6),"phase coverage")
    require(totals["pairs"]+1==sum(float(r["starts"]) for r in phases) and
            totals["cuts"]==sum(float(r["early"]) for r in phases) and
            abs(totals["blocked_ns"]-sum(float(r["blocked_ns"]) for r in phases))<.001,
            ("cut/inhibit coverage",tag,totals))
    pairs=records(files["pairs.csv"])
    intervals=[]
    write_edges=[]
    req=1001+2*dt
    early=late=below=0
    blocked=0
    last=-1
    first=[]
    for r in pairs:
        i,j=int(r["tick"]),int(r["next"])
        t=i*dt/1e3
        u=j*dt/1e3
        if len(first)<2:first.append(t)
        ns=(j-i)*dt
        on=float(r["end_ns"])
        cmd=float(r["planned_ns"])
        off=float(r["off_ns"])
        require(0<=i<j and i>=last and abs(ns-off-on)<.001 and 0<=on<=cmd+.0001 and off>=-.0001,(tag,i))
        last=j
        if int(r["cut"]):
            require(int(r["detect"]) and on<=cmd,(tag,"undetected cut"))
        early+=int(r["cut"])
        blocked+=int(r["blocked_ticks"])
        late+=ns<req
        below+=ns<1000
        if not reference:
            require(min(float(r[k]) for k in ("T_A","oil_A","digital_A","GPS_A"))>=0,"sink")
        if lag+7000<=t<u<lag+8000:
            write_edges.append((i,j,r))
        if lag+24000<t<u<lag+29000:
            intervals.append((i,j,ns,t,u,r))
    require(below==totals["short"] and early==totals["cuts"] and late==totals["project_failures"] and blocked*dt==totals["blocked_ns"],"event filter")
    require(len(write_edges)==int(float(case["periods"])) and
            all(a[1]==b[0] for a,b in zip(write_edges,write_edges[1:])),(tag,"write pair coverage"))
    require(all(a[1]==b[0] for a,b in zip(intervals,intervals[1:])),"adjacent coverage")
    pg=guard=-1.
    if "sag" in ph:
        pg=float(ph["sag"]["pg5_last_us"])
        guard=float(ph["sag"]["guard_from_us"])
    short=[r for r in intervals if r[2]<1000]
    after_pg=sum(t>pg and int(r["PG5"]) for _,_,_,t,u,r in short)
    after_guard=sum(t>guard for _,_,_,t,u,r in short)
    after_core=sum(int(r["state"])>=0 and bool(int(r["state"])&16) for *_,r in short)
    longest=max((len(list(g)) for flag,g in groupby(intervals,key=lambda row:row[2]<1000) if flag),default=0)
    if tag in ARCHIVE:
        src=summary[tag]
        for key,value in dict(intervals=len(intervals),sub_1us=len(short),longest_run=longest,
                sub_1us_after_PG5=after_pg,sub_1us_after_guard=after_guard,min_ns=min(x[2] for x in intervals),
                min_sensor_A=audit["min2_A"],PG5_us=pg,guard_us=guard,cuts_9_38ms=ph["sag"]["early"]).items():
            require(close(src[key],value),(tag,key,src[key],value))
        for (i,j,ns,t,u,r),a in zip(intervals,records(z0.read(tag+".csv")),strict=True):
            require(abs(float(a["start_us"])-t)<1e-6 and abs(float(a["next_start_us"])-u)<1e-6 and
                    abs(float(a["prior_on_to_timer_end_ns"])-float(r["end_ns"]))<.001 and
                    float(a["prior_early"])==int(r["cut"]),(tag,"paired trace",i))
    first_pg=float(ph["startup"]["pg5_first_us"])
    recovery={k:None for k in ("RUN","PG3","CORE","CPU","ready")}
    at_boot={k:None for k in recovery}
    if not reference:
        require(min(audit["min%d_A"%k] for k in range(1,5))>=0 and
                audit["max_C206_KCL_A"]<1e-7 and audit["U152_en_clamp_A"]<1e-7 and
                audit["ready_misses"]==0,("state KCL or write",tag))
        last=old=-1
        for r in records(files["states.csv"]):
            tick=int(r["tick"])
            mask=int(r["state"])
            time=tick*dt/1e3
            require(tick>last and (not mask&16 or mask&8 and mask&1024) and
                    (not mask&512 or mask&16 and mask&32 and mask&64),("sequencing",tag))
            for key,bit in zip(at_boot,(4,8,16,32,512)):
                if mask&bit and not old&bit:
                    (at_boot if time<lag else recovery)[key]=round(time,6)
            last,old=tick,mask
        require(first_pg<at_boot["RUN"]<at_boot["PG3"]<=at_boot["CORE"]<at_boot["CPU"]<=at_boot["ready"]<lag+6000,
                ("initial",tag,at_boot))
        if case["sag_V"]=="5.0":
            require(audit["resets16"]>=1 and recovery["RUN"]<recovery["PG3"]<=recovery["CORE"]<
                    recovery["CPU"]<=recovery["ready"],("restart",tag,recovery))
        if case["sag_V"]=="8.0":
            require(audit["resets16"]==0 and all(v is None for v in recovery.values()),"dip reset")
    ramp=ph["startup"]
    final=ph.get("recovered",ph["settled"])
    row=dict(case=tag,model="reference" if reference else "stateful",dt_ns=dt,origin_us=lag,first_us=first[0],
        second_us=first[1],PG5_us=first_pg,first_guard_us=ramp["guard_from_us"],
        **{"cold_"+k+"_us":v for k,v in at_boot.items()},fall_mV=ramp["rise_drawdown_mV"],
        start_mA=ramp["min_to_1250_mA"],step_mA=ph["step"]["min_to_1250_mA"],write_mA=ph["write"]["min_to_1250_mA"],
        write_cuts=ph["write"]["early"],write_periods=len(write_edges),after_PG5_us=pg,guard_us=guard,
        **{"restored_"+k+"_us":v for k,v in recovery.items()},intervals=len(intervals),sub_1us=len(short),
        longest_run=longest,pre_or_at_PG5=len(short)-after_pg,post_PG5=after_pg,pre_or_at_guard=len(short)-after_guard,
        post_guard=after_guard,core_on=after_core if not reference else None,
        last_short_end_after_guard_us=round(short[-1][4]-guard,6) if short else None,
        interval_min_ns=min((x[2] for x in intervals),default=None),min_sensor_A=audit["min2_A"],
        total_min_slack_ns=totals["min_period_ns"]-req,final_load_A=final["external_A"],
        final_min_V=final["min4_V"],final_max_V=final["max4_V"],**totals,status="HOLD")
    return row,case,phases,audit


def main():
    require(__debug__,"disable optimization")
    if sys.argv[1:2]==["pack"]:
        root=Path(sys.argv[2]).resolve()
        require(not root.is_relative_to(E.parents[2]),"use scratch")
        for tag in sys.argv[3:] or TAGS:
            require(tag in TAGS,tag)
            pack(tag,root)
        return
    save=sys.argv[1:]==["--write"]
    table=[];scenarios=[];windows=[];audits=[]
    with zipfile.ZipFile(SOURCE) as z:
        truth={r["test"]:r for r in records(z.read("inputs-results.csv"))}
        summary={r["case"]:r for r in records(z.read("summary.csv"))}
        for tag in TAGS:
            row,case,ph,a=check(tag,truth,summary,z)
            table.append(row);scenarios.append(dict(tag=tag,**case))
            windows.extend(dict(tag=tag,**r) for r in ph)
            if tag in NAMES:audits.append(dict(tag=tag,**a))
    for name,rows in (("decision",table),("inputs",scenarios),("phases",windows),("balance",audits)):
        write(P/(name+"-HOLD.csv"),csvdata(rows),save)
    print("PASS",len(table),"simulations,",sum(r["pairs"] for r in table),"adjacent pairs indexed,",
          len(windows),"windows, 7 native comparisons and 4 complete edge-window replays. HOLD.")


if __name__=="__main__":
    main()
