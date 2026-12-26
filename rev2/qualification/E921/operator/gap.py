"""Re-decode original GR1 inputs and check one reset pair against independent boot and UTC observations."""
from pathlib import Path
import argparse
import json
import re
import subprocess
import sys
import tempfile

DECODE=Path(__file__).resolve().parents[2]/"E9/desktop/reconstruct.py"


def require(ok,reason):
    if not ok:
        raise ValueError(reason)


def parse(raw):
    def checked(items):
        require(len(items)==len(dict(items)),"duplicate field")
        return dict(items)
    return json.loads(raw,object_pairs_hook=checked)


def clock_envelope(points, at):
    """Bound a local event, including a counter origin, without asserting a fix.

    Each PPS anchor constrains it independently under the decoder's 250 ppm
    in-boot limit. Use integer outward rounding in microseconds.
    """
    low=high=None
    for p in points:
        delta=at-p["boot_us"]
        center=p["utc_us"]+delta
        err=p["uncertainty_us"]+(abs(delta)+3999)//4000
        low=max(low,center-err) if low is not None else center-err
        high=min(high,center+err) if high is not None else center+err
    require(low is not None and low<=high,"unresolved or conflicting PPS clock")
    return [low,high]


def decoded_spans(root,ordered):
    """Use the verified family order, including remounts on a single boot.

    The common-clock map has strictly positive slope on BOTH uncertainty
    bounds. Therefore the extrema of all local stamps enclose every sample,
    including queued data outside the interval with absolute GNSS fixes.
    """
    boots={}
    for row in ordered:
        folder=root/row["folder"]
        report=parse((folder/"manifest.json").read_bytes())
        identity=report["identity"]
        boot=identity["boot"].lower()
        require(boot==row["boot"].lower(),"wrong session boot")
        span=boots.setdefault(boot,dict(families=[],points=[],min_us=None,max_us=None))
        span["points"].extend(report["clock_points"])
        lo=hi=None
        count=0
        first=last=None
        def include(t):
            nonlocal lo,hi
            require(type(t) is int and t>=0,"invalid session clock")
            lo=t if lo is None else min(lo,t)
            hi=t if hi is None else max(hi,t)
        with (folder/"timeline.jsonl").open() as decoded:
            for line in decoded:
                obs=parse(line)
                stamp=obs.get("boot_us")
                include(stamp)
                first=stamp if first is None else min(first,stamp)
                last=stamp if last is None else max(last,stamp)
                for part in obs.get("timing",{}).values():
                    if part.get("boot_us") is not None:
                        include(part["boot_us"])
                count+=1
        require(count and first==report["boot_min"] and last==report["boot_max"],
                "decoder session bounds")
        # The decoder checks every rollover against the common GH2 mount
        # clock and validates the chain. GB1 carries an identity token.
        require("chain_seed" in report["header"],"expected GR1 header clock")
        include(report["header"]["mono_us"])
        if span["min_us"] is None:
            span["min_us"],span["max_us"]=lo,hi
        span["min_us"]=min(span["min_us"],lo)
        span["max_us"]=max(span["max_us"],hi)
        span["families"].append(dict(folder=row["folder"],records=count,
                                     first_us=first,last_us=last,min_us=lo,max_us=hi))
    for span in boots.values():
        for tag,t in (("zero",0),("first",span["min_us"]),("last",span["max_us"])):
            span[tag+"_bounds"]=clock_envelope(span["points"],t)
    return boots


def check(card,trip,unit,before,after,edge_us,utc_start,utc_end,*,decoded=None):
    # The interval is an independently bounded UTC window on the outage.
    # Do not attribute the entire missing-data interval to loss of power.
    ids=[x.lower() for x in (unit,before,after)]
    require(all(re.fullmatch("[0-9a-f]{16}",x) and int(x,16) for x in ids)
            and ids[1]!=ids[2],"identity or unchanged boot")
    require(0<utc_start<utc_end and edge_us>0,"independent time observations")
    require(card.is_dir() and not card.is_symlink() and not any(p.is_symlink() for p in card.rglob("*"))
            and trip.is_file() and not trip.is_symlink(),"source custody")
    original=trip.read_bytes()
    doc=parse(original)
    ordered=doc["sessions"]
    names=[x["folder"] for x in ordered]
    require(doc["unit"].lower()==ids[0] and len(set(names))==len(names) and
            all(re.fullmatch("[0-9]{3,}-[a-fA-F0-9]{8}",n) for n in names),"wrong unit or manifest")
    matches=[i for i,(x,y) in enumerate(zip(ordered,ordered[1:]))
             if [x["boot"].lower(),y["boot"].lower()]==ids[1:]]
    require(len(matches)==1,"expected exactly one adjacent reset")
    i=matches[0]
    with tempfile.TemporaryDirectory() as td:
        p=Path(td)
        root=p/"decode"
        plan=p/"trip.json"
        plan.write_bytes(original)
        run=subprocess.run([sys.executable,"-B",DECODE,card,root,"--verified-edge-bound-us",str(edge_us),
                            "--trip",plan],capture_output=True,timeout=120)
        require(run.returncode==0,"fresh decode or clock join rejected")
        index=parse((root/"index.json").read_bytes())
        require(sorted(x["folder"] for x in index)==sorted(names),"missing or extra session")
        coverage=parse((root/"coverage.json").read_bytes())
        rows=coverage["intervals"]
        require(coverage["trip"]==doc["trip"] and coverage["unit"]==doc["unit"]
                and len(rows)+1==len(names),"coverage identity")
        gap=rows[i]
        require(gap["kind"]=="missing coverage" and gap["review"] is None and
                [gap["before"],gap["after"]]==names[i:i+2],"disputed gap")
        left,right=gap["last_verified"],gap["first_verified"]
        spans=decoded_spans(root,ordered)
        prior,restored=(spans[k] for k in ids[1:])
        require(utc_start<=restored["zero_bounds"][1],"outage too late for restored boot")
        diff=right["utc_us"]-left["utc_us"]
        error=left["uncertainty_us"]+right["uncertainty_us"]
        require(gap["duration_us"]==diff and diff>error==gap["uncertainty_us"] and
                left["utc_us"]+left["uncertainty_us"]<=utc_start<=utc_end<=right["utc_us"]-right["uncertainty_us"],
                "outage outside verified gap")
        require(prior["last_bounds"][1]<utc_start,
                "prior boot records overlap outage or reset")
        require(utc_end<restored["zero_bounds"][0],
                "outage not guarded before restored boot")
        require(utc_end<restored["first_bounds"][0],
                "restored records overlap outage")
        if decoded is not None:
            decoded.update(spans)
        bounds={boot:{k:v for k,v in span.items() if k!="points"}
                for boot,span in spans.items()}
        return dict(unit=unit,before_boot=before,after_boot=after,trip=doc["trip"],gap=gap,
                    scope_utc_us=[utc_start,utc_end],boot_ranges=bounds,
                    attribution="UNRESOLVED without independent powered reset and F1 evidence",
                    automatic_release=False,status="REVIEW ONLY")


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("card",type=Path)
    p.add_argument("trip",type=Path)
    for field in ("unit","before","after"):
        p.add_argument("--"+field,required=True)
    for field in ("edge-us","utc-start","utc-end"):
        p.add_argument("--"+field,required=True,type=int)
    try:
        print(json.dumps(check(**vars(p.parse_args())),indent=2))
    except (ValueError,OSError,KeyError,TypeError,AttributeError,IndexError,subprocess.TimeoutExpired) as exc:
        sys.exit("REJECT "+str(exc))
