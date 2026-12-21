"""Seal dedicated A01 GR1 captures. The inspector independently replays the archive."""
import argparse
import datetime as dt
from decimal import Decimal
from hashlib import sha256
import json
from pathlib import Path
import re
import sys
import subprocess
import tempfile
import zipfile
from itertools import groupby

import gap
from gap import require

SEGMENT=re.compile(r"[0-9a-fA-F]{8}\.(?:[Gg][Rr]1|[0-9a-fA-F]{3})")
FILES={"trip.json","scope.json"}
EPOCH=dt.datetime(1970,1,1,tzinfo=dt.timezone.utc)


def draft(cycles):
    return dict(serial="",acquisition_id="",clock="",zero_utc_us=None,alignment_error_us=None,
                edge_us=None,windows={k:dict(boot="",mapping=None,reset_release_us=None,
                                            powered_through_us=None,edge_error_us=None) for k in cycles},
                outages=[dict(before=a,after=b,utc_start=None,utc_end=None)
                                       for a,b in zip(cycles,cycles[1:])])


def inputs(archive,root):
    """Only plain stored GR1 files and the two JSON records. Never trust ZIP paths."""
    card=root/"card"
    card.mkdir()
    with zipfile.ZipFile(archive) as z:
        names=z.namelist()
        require(len(set(n.upper() for n in names))==len(names) and FILES<set(names),"gap archive members")
        for entry in z.infolist():
            name=entry.filename
            require(entry.compress_type==zipfile.ZIP_STORED and not entry.flag_bits&1
                    and entry.file_size==entry.compress_size and entry.orig_filename==name and
                    (name in FILES or SEGMENT.fullmatch(name)), "gap archive format")
            path=(root if name in FILES else card)/name
            with z.open(entry) as f,path.open("xb") as dest:
                while chunk:=f.read(1048576):
                    dest.write(chunk)
            require(path.stat().st_size==entry.file_size and entry.file_size>0,"gap archive length")
    return card,root/"trip.json",gap.parse((root/"scope.json").read_bytes())


def clock(value):
    """Decimal arithmetic only. Keep the full absolute UTC precision."""
    require(type(value) in (int,float,str) and re.fullmatch(r"-?\d+(?:\.\d+)?",str(value)),
            "invalid capture time")
    return Decimal(str(value))


def span_checks(w,keys,boots,spans):
    """Bind all decoded times to the independently witnessed live spans."""
    windows=w["windows"]
    require(type(windows) is dict and set(windows)==set(keys),"missing powered reset windows")
    origin=w["zero_utc_us"]
    lower,upper=-w["alignment_error_us"],w["alignment_error_us"]
    for i,(k,boot) in enumerate(zip(keys,boots,strict=True)):
        v=windows[k]
        require(set(v)==set(draft([k])["windows"][k]) and isinstance(v["boot"],str) and v["boot"].lower()==boot,
                "gap window identity")
        tick=clock(v["edge_error_us"])
        start=clock(v["reset_release_us"])
        stop=clock(v["powered_through_us"])
        require(0<tick<=1000 and start+2*tick<stop,"invalid powered reset window")
        m=v["mapping"]
        require(set(m)=={"epoch_us","ppm","rate_error_ppm","residual_us"},"gap clock fields")
        epoch,ppm,rate,residual=(clock(m[x]) for x in ("epoch_us","ppm","rate_error_ppm","residual_us"))
        require(rate>0 and abs(ppm)+rate<=250 and residual>0,"gap clock drift or alignment")
        def mapped(t):
            # Same calibrated epoch and residual convention as sd_start.Clock,
            # retaining elapsed drift through every last observation.
            age=Decimal(t)/1000000
            return epoch+age*(1000000+ppm),Decimal("1.501")+residual+age*rate
        span=spans[boot]
        for pt in span["points"]:
            t,e=mapped(pt["boot_us"])
            require(abs(origin+t-pt["utc_us"])<=e+pt["uncertainty_us"]+w["alignment_error_us"],
                    "gap GPS and scope clock disagreement")
            # All boots share one UTC-zero calibration. Opposite errors at
            # the two ends cannot each consume the full alignment budget.
            difference=pt["utc_us"]-origin-t
            margin=e+pt["uncertainty_us"]
            lower=max(lower,difference-margin)
            upper=min(upper,difference+margin)
            require(lower<=upper,"no shared UTC alignment")
        # An affine clock with strictly positive lower and upper slopes
        # reaches both extrema at the decoded extrema, regardless of queue order.
        zero,e=mapped(0)
        require(zero-e>=start+tick,"boot before guarded reset release")
        for family in span["families"]:
            lo,le=mapped(family["min_us"])
            hi,he=mapped(family["max_us"])
            require(lo-le>=start+tick,"session precedes guarded reset release")
            require(hi+he<=stop-tick,"session exceeds powered reset window")
        # UTC constraints use *additional* alignment error. Common-clock
        # comparisons above cancel the shared UTC-zero offset.
        if i:
            require(origin+start-tick-w["alignment_error_us"]>=w["outages"][i-1]["utc_end"],
                    "outage overlaps restored reset release")
        if i+1<len(keys):
            require(origin+stop+tick+w["alignment_error_us"]<=w["outages"][i]["utc_start"],
                    "powered span crosses interruption")


def replay(card,trip,w):
    positive=lambda t:type(t) is int and t>0
    require(set(w) in (set(draft([])),set(draft([]))-{"windows"}) and all(positive(w[k]) for k in ("edge_us","zero_utc_us","alignment_error_us"))
            and all(isinstance(w[k],str) and w[k].strip() for k in ("serial","clock","acquisition_id"))
            and isinstance(w["outages"],list) and w["outages"],"gap scope fields")
    plan=gap.parse(trip.read_bytes())
    sessions=plan["sessions"]
    boots=[k for k,g in groupby(x["boot"].lower() for x in sessions)]
    require(len(boots)==len(w["outages"])+1==len(set(boots)),"gap boot coverage")
    # The signed join already verifies per-family file digests. Require all
    # input families and all outage intervals, including the interior ones.
    result=[]
    spans={}
    last=0
    for i,window in enumerate(w["outages"]):
        require(set(window)=={"before","after","utc_start","utc_end"} and
                positive(window["utc_start"]) and positive(window["utc_end"]) and
                last<window["utc_start"]<window["utc_end"], "gap bounds or order")
        last=window["utc_end"]
        result.append(gap.check(card,trip,plan["unit"],boots[i],boots[i+1],w["edge_us"],
                                window["utc_start"],window["utc_end"],decoded=spans))
    if "windows" in w:
        keys=[w["outages"][0]["before"]]+[outage["after"] for outage in w["outages"]]
        require(len(set(keys))==len(keys) and all(out["before"]==k for out,k in zip(w["outages"],keys)),
                "gap cycle order")
        span_checks(w,keys,boots,spans)
    return plan,boots,result


def seal(card,trip,witness,output):
    require(card.is_dir() and not card.is_symlink() and
            all(p.is_file() and not p.is_symlink() for p in (trip,witness)), "gap source custody")
    parts=sorted(card.iterdir())
    require(parts and all(p.is_file() and not p.is_symlink() and SEGMENT.fullmatch(p.name)
                          for p in parts),"use a dedicated flat GR1 capture")
    require(not output.exists() and not output.is_symlink()
            and not output.resolve().is_relative_to(Path(__file__).resolve().parents[4])
            and output.resolve().parent!=card.resolve(),"unused external output required")
    with tempfile.TemporaryDirectory() as td:
        root=Path(td)
        path=root/"capture.zip"
        with zipfile.ZipFile(path,"x") as z:
            z.write(trip,"trip.json")
            z.write(witness,"scope.json")
            for p in parts:
                z.write(p,p.name)
        plan,boots,result=replay(*inputs(path,root))
        def hashcopy(file,sink=None):
            h=sha256()
            with file.open("rb") as f:
                while chunk:=f.read(1048576):
                    h.update(chunk)
                    if sink:
                        sink.write(chunk)
            return h.hexdigest()
        with output.open("xb") as out:
            expected=hashcopy(path,out)
        require(expected==hashcopy(output),"gap archive copy")
        return dict(sha256=expected,intervals=result,status="REVIEW ONLY",automatic_release=False)


def microseconds(value,upper=False):
    # Use the end of a coarse timestamp when establishing a lower bound.
    t=dt.datetime.fromisoformat(value.replace("Z","+00:00"))
    decimals=len(value.partition(".")[2].rstrip("Z"))
    return (t-EPOCH)//dt.timedelta(microseconds=1)+(10**(6-decimals) if upper else 0)


def verify(archive,meta,row,proof,packets,good,released,ended):
    try:
        with tempfile.TemporaryDirectory() as td:
            card,trip,w=inputs(archive,Path(td))
            keys=meta["cycle_ids"]
            require(w["serial"]==meta["serial"] and w["acquisition_id"]==row["acquisition_id"]
                    and all(w["clock"]==packets[k]["bus"]["clock"] for k in keys),"gap acquisition or clock")
            plan,boots,result=replay(card,trip,w)
            mac=int.from_bytes(bytes.fromhex(meta["unit"].replace(":","")),"little")
            require(plan["unit"].lower()==f"{mac:016x}" and
                    boots==[proof["boots"][k].lower() for k in keys],"gap MAC or UART boots")
            prefixes={}
            for p in card.iterdir():
                if p.suffix.upper()==".GR1":
                    with p.open("rb") as f:
                        prefixes[p.stem.upper()]=f.read(96)
            families=iter(plan["sessions"])
            first=[next(g)["folder"].split("-")[1] for _,g in groupby(families,lambda s:s["boot"])]
            for key,family in zip(keys,first,strict=True):
                require(prefixes.get(family.upper())==bytes.fromhex(packets[key]["bus"]["prefix_hex"]),
                        "gap GR1 does not match first SD bus bytes")
            origin=w["zero_utc_us"]
            uncertainty=w["alignment_error_us"]
            tick=clock(meta["measured_bounds"]["time_uncertainty_ms"])*1000
            require(tick>=clock(meta["time_error_us"])>0,"inconsistent gap timing errors")
            require("windows" in w,"missing powered reset windows")
            for key in keys:
                window=w["windows"][key]
                require(window["mapping"]==packets[key]["mapping"] and
                        clock(window["edge_error_us"])==tick and
                        clock(window["reset_release_us"])==released[key],"gap UART or reset alignment")
                stop=clock(window["powered_through_us"])
                require(max(ended[key],clock(packets[key]["closing_end_us"]))+2*tick<=stop,
                        "loss of power before UART or trace end")
                require(microseconds(proof["power_on_utc"],True)<=origin+released[key]-uncertainty-tick and
                        origin+stop+uncertainty+tick<=microseconds(proof["finished_utc"]),
                        "gap window outside powered acquisition")
                t=origin+good[key]
                require(microseconds(proof["power_on_utc"],True)<=t-uncertainty-tick and
                        t+uncertainty+tick<=microseconds(proof["finished_utc"]),
                        "gap F1 outside powered acquisition")
            for i,r in enumerate(result):
                a,b=keys[i:i+2]
                pair=w["outages"][i]
                require((pair["before"],pair["after"])==(a,b),"gap cycle order")
                lo,hi=r["scope_utc_us"]
                event=origin+good[b]
                require(lo<=event-uncertainty-tick and event+uncertainty+tick<=hi,
                        "gap does not contain guarded F1 recovery")
                for name,k in (("last_verified",a),("first_verified",b)):
                    endpoint=r["gap"][name]
                    stamp,bound=endpoint["utc_us"],endpoint["uncertainty_us"]
                    require(microseconds(proof["power_on_utc"],True)<=stamp-bound and
                            stamp+bound<microseconds(proof["finished_utc"]),"gap outside powered acquisition")
                    m=packets[k]["mapping"]
                    age=Decimal(endpoint["boot_us"])/1000000
                    aligned=origin+Decimal(str(m["epoch_us"]))+age*(1000000+Decimal(str(m["ppm"])))
                    err=Decimal("1.501")+Decimal(str(m["residual_us"]))+age*Decimal(str(m["rate_error_ppm"]))
                    require(abs(aligned-stamp)<=bound+uncertainty+err,"gap GPS and scope clock disagreement")
            return result
    except (zipfile.BadZipFile,RuntimeError,EOFError,subprocess.TimeoutExpired,KeyError,TypeError) as exc:
        raise ValueError("invalid gap archive") from exc


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    for name in ("card","trip","witness","output"):
        parser.add_argument(name,type=Path)
    try:
        print(json.dumps(seal(**vars(parser.parse_args())),indent=2))
    except (ValueError,OSError,KeyError,TypeError,AttributeError,IndexError,subprocess.TimeoutExpired) as exc:
        sys.exit("REJECT "+str(exc))
