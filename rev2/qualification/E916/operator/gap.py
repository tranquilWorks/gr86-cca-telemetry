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


def check(card,trip,unit,before,after,edge_us,utc_start,utc_end):
    # The interval is an independently bounded UTC window on the outage.
    # Do not attribute the entire missing-data interval to loss of power.
    ids=[x.lower() for x in (unit,before,after)]
    require(all(re.fullmatch("[0-9a-f]{16}",x) and int(x,16) for x in ids)
            and ids[1]!=ids[2],"identity or unchanged boot")
    require(0<utc_start<=utc_end and edge_us>0,"independent time observations")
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
        diff=right["utc_us"]-left["utc_us"]
        error=left["uncertainty_us"]+right["uncertainty_us"]
        require(gap["duration_us"]==diff and diff>error==gap["uncertainty_us"] and
                left["utc_us"]+left["uncertainty_us"]<=utc_start<=utc_end<=right["utc_us"]-right["uncertainty_us"],
                "outage outside verified gap")
        return dict(unit=unit,before_boot=before,after_boot=after,trip=doc["trip"],gap=gap,
                    scope_utc_us=[utc_start,utc_end],status="REVIEW ONLY")


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("card",type=Path)
    p.add_argument("trip",type=Path)
    for field in ("unit","before","after"):
        p.add_argument("--"+field,required=True)
    for field in ("edge-us","utc-start","utc-end"):
        p.add_argument("--"+field,required=True,type=int)
    print(json.dumps(check(**vars(p.parse_args())),indent=2))
