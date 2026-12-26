"""A01 supply survey against unedited scope objects. Physical HOLD."""
from pathlib import Path

from interlock import BIND,digest,read,vault

PRIMARY={"F1":1800000,"F101":800000,"F1101":900000}
HOT={"F1":1800000,"F101":600000,"F1101":750000}
PROFILES=("cold_service","hot_service","touch_ble","repeated_dips","ripple")
FIELDS=("first_ns last_ns time_error_ns voltage_error_uv raw_low_uv raw_high_uv "
        "local_low_uv local_high_uv box_low_uv box_high_uv ambient_mc ambient_error_mc "
        "supported_cold_mc supported_hot_mc raw_pp_uv local_pp_uv box_pp_uv "
        "box_peak_ua box_rms_ua box_ripple_pp_ua box_error_ua "
        "dips loss clips resets missed_gaps unqualified").split()
BRANCH=("peak_ua rms_ua hot_rms_ua roll100_ua ripple_pp_ua error_ua "
        "hot_limit_ua i2t_a2ns pulse_a2ns pulse_error_a2ns pulse_limit_a2ns").split()
FLAGS=("common_trigger input_impedance actual_harness simultaneous physical_box "
       "profile_logged calibration hot_derating hot_repetition cooling "
       "approved_envelope settled_temperature load_step display_current trigger_verified "
       "source_excursions raw_no_gaps full_power_window scoped_overload ").split()


def check(ok,why):
    if not ok:
        raise ValueError("A01 load "+why)


def unsigned(value):
    return type(value) is int and 0<value<=10**15


def identity(meta,token,boots):
    return dict({k:meta[k] for k in (*BIND,"display_sha","harness")},
                acquisition_id=token,step="A01",sku="28141",boots=boots,
                clock=meta["channels"]["reset_and_rail"])


def inspect_window(raw,doc,phase,seen):
    check(type(doc) is dict and set(doc)=={"scope","phase","samples","branches","checks"}
          and doc["phase"]==phase,"scope order")
    checks=doc["checks"]
    check(type(checks) is dict and set(checks)==set(FLAGS) and all(x is True for x in checks.values()),
          "coverage")
    key=doc["scope"]
    check(digest(key) and key not in seen,"duplicate or empty waveform")
    seen.add(key)
    read(raw,key+".scope",key,True)
    d=doc["samples"]
    check(type(d) is dict and set(d)==set(FIELDS) and
          all(type(x)is int and abs(x)<=10**15 for x in d.values()),"sample fields")
    t,u=d["time_error_ns"],d["voltage_error_uv"]
    span=d["last_ns"]-d["first_ns"]
    check(t>0 and u>0 and span>=100000000+2*t and
          not any(d[k] for k in ("loss","clips","missed_gaps","unqualified")),"coverage")
    cycle=phase.startswith("cycle/")
    check(d["dips"]>=0 and d["resets"]>=0 and d["resets"]<=d["dips"] and
          (d["dips"]>=2 if phase=="repeated_dips" else cycle or d["dips"]==0) and
          (cycle or d["resets"]==0),"dip coverage")
    # Qualify the steady segments under the actual load. Keep the full
    # cold/crank trajectory, including its outage and recovery, separately.
    check(12000000+u<=d["raw_low_uv"]<=d["raw_high_uv"]<=16000000-u and
          10000000+u<=d["local_low_uv"]<=d["local_high_uv"]<=d["raw_high_uv"]+2*u and
          7000000+u<=d["box_low_uv"]<=d["box_high_uv"]<=36000000-u,"service voltage")
    temp,delta,lo,hi=(d[k+"_mc"]for k in("ambient","ambient_error","supported_cold","supported_hot"))
    check(-55000<=lo<hi<=150000 and 0<delta and -55000+delta<=temp<=150000-delta
          and (phase!="hot_service" or temp-delta>=max(60000,hi))
          and (phase!="cold_service" or temp+delta<=min(0,lo)),"temperature")
    for node in ("raw","local","box"):
        check(0<d[node+"_pp_uv"]<=d[node+"_high_uv"]-d[node+"_low_uv"]+2*u,"voltage ripple")
    b,h,j,e=(d["box_"+k+"_ua"] for k in ("peak","rms","ripple_pp","error"))
    check(10000<=e<h<=b and 0<j<=2*b,"remote display current")
    current=doc["branches"]
    check(type(current) is dict and current.keys()==PRIMARY.keys(),"simultaneous branches")
    for name,limit in PRIMARY.items():
        v=current[name]
        check(type(v) is dict and set(v)==set(BRANCH) and all(map(unsigned,v.values())),"current fields")
        p,r,h,w,e=(v[k+"_ua"] for k in ("peak","rms","hot_rms","roll100","error"))
        check(10000<=e<min(p,r,h,w) and max(r,h,w)<=p and p+e<=limit and
              v["ripple_pp_ua"]<=2*p,"current peak or ripple "+name)
        check(max(r,h)+e<=v["hot_limit_ua"]<=HOT[name],"hot RMS "+name)
        # Same raw integral and endpoints for the complete-cycle true RMS.
        # Allow one last integer count of rounding on each derived result.
        total=v["i2t_a2ns"]
        check((r-1)**2*span<=(total+1)*10**12 and (total-1)*10**12<=(r+1)**2*span,
              "integral or RMS "+name)
        # Require the hottest pulse/train to have a derated budget. The
        # positive error includes current, duration and threshold uncertainty.
        pulse,err,allowed=(v[k] for k in ("pulse_a2ns","pulse_error_a2ns","pulse_limit_a2ns"))
        # A uniform worst-case current shift of e gives a relative
        # squared-current error >= ((p+e)^2-p^2)/p^2 at all |i|<=p.
        # Compare exact integers. Retain the independent trace review
        # for timing, endpoint and waveform-specific excess error.
        check(pulse<=total and pulse+err<=allowed and
              err*p*p >= pulse*e*(2*p+e),"pulse energy "+name)
    # Current at the source bounds both fuse branches after the two
    # positive uncertainties. Retain the actual voltage and current probes,
    # including the return, rather than inferring BOX current from F1101.
    def upper(row,quantity):
        return row[quantity+"_ua"]+row["error_ua"]
    for k in ("peak","rms"):
        check(all(current[n][k+"_ua"]-current[n]["error_ua"]<=upper(current["F1"],k)
                  for n in ("F101","F1101")),"branch balance")
    # RAW_12V feeds only F101 and F1101. An absolute peak and each
    # synchronized RMS are norms, so even anti-correlated loads cannot
    # produce a source reading above both branch maxima added together.
    # Apply the same bound to maxima over a common set of hot and 100 ms
    # intervals without assuming that either maximum occurs at the same time.
    for k in ("peak","rms","hot_rms","roll100"):
        lower=current["F1"][k+"_ua"]-current["F1"]["error_ua"]
        check(lower<=upper(current["F101"],k)+upper(current["F1101"],k),
              "source exceeds branches "+k)
    return d


def verify(folder,meta,token,boots,index,spans,available_us):
    check(digest(index),"index")
    root=vault(Path(folder).resolve())
    return verify_files(root,meta,token,boots,index,spans,available_us)


def verify_files(root,meta,token,boots,index,spans=None,available_us=None):
    data=read(root,index+".json",index)
    check(type(data) is dict and set(data)=={"identity","windows"} and
          data["identity"]==identity(meta,token,boots),"binding")
    windows=data["windows"]
    expected=["cycle/"+k for k in meta["cycle_ids"]]+list(PROFILES)
    check(type(windows)is list and len(windows)==len(expected),"window count")
    previous=None
    begin=None
    seen=set()
    deployment=set()
    for label,w in zip(expected,windows):
        d=inspect_window(root,w,label,seen)
        first,last,t=(d[k]for k in ("first_ns","last_ns","time_error_ns"))
        deployment.add((d["supported_cold_mc"],d["supported_hot_mc"]))
        if label.startswith("cycle/") and spans is not None:
            start,finish=spans[label[6:]]
            check(first+t<=start*1000 and finish*1000<=last-t,"cycle coverage")
            begin=first-t if begin is None else min(first-t,begin)
            previous=last+t if previous is None else max(last+t,previous)
        else:
            # A ripple or touch profile may coincide with a loaded
            # interval. Keep separate raw evidence of each stimulus.
            begin=first-t if begin is None else min(first-t,begin)
            previous=last+t if previous is None else max(last+t,previous)
    check(len(deployment)==1,"deployment envelope")
    if available_us is not None:
        check(previous-begin<=available_us*1000,"survey duration")
    # Verify ownership last so a changed summary still has to pass every
    # physical check before it can be recognized as an unregistered edit.
    for slot,w in enumerate(windows):
        owner=read(root,w["scope"]+".owner.json")
        check(type(owner) is dict and type(owner.get("slot")) is int and
              owner==dict(step="A01",index=index,slot=slot),"scope owner")


def draft(cycles):
    return dict(windows=[dict(raw="",phase=k,samples=dict.fromkeys(FIELDS),
              branches={f:dict.fromkeys(BRANCH)for f in PRIMARY},checks=dict.fromkeys(FLAGS))
              for k in ["cycle/"+k for k in cycles]+list(PROFILES)])


def stage(run,postflash,summary,output):
    """Package original files in fresh escrow. No station or release updates."""
    import json
    import re
    import tempfile
    from hashlib import sha256
    from interlock import unique
    from interlock_prepare import copy_raw,dump,write
    def public(path):
        check(path.is_file() and not path.is_symlink(),"external form")
        return json.loads(path.read_text(),object_pairs_hook=unique)
    check(output.is_absolute() and output.resolve()==output and not output.exists()
          and output.parent.is_dir() and not output.is_relative_to(Path(__file__).resolve().parents[4])
          and all(not output.is_relative_to(f.resolve().parent)for f in (run,postflash,summary)),
          "fresh separate staging directory")
    meta=public(run)
    post=public(postflash)
    summary_data=public(summary)
    token=post["acquisition_id"]
    boots=post["boots"]
    check(type(token)is str and re.fullmatch(r"[0-9a-f]{32}",token) and int(token,16)
          and all(meta[k]for k in (*BIND,"display_sha","harness"))
          and all(meta[k]==post[k]for k in ("serial","lot","unit","harness"))
          and post["load_index"]is None,"station identity")
    check(type(boots)is dict and len(boots)>=2 and set(boots)==set(meta["cycle_ids"])
          and len(set(boots.values()))==len(boots)==len(meta["cycle_ids"])
          and all(type(v)is str and re.fullmatch("[0-9A-F]{16}",v) and int(v,16) for v in boots.values()),
          "boot evidence")
    check(type(summary_data)is dict and set(summary_data)=={"windows"} and
          type(summary_data["windows"])is list,"survey fields")
    with tempfile.TemporaryDirectory(dir=output.parent)as td:
        root=Path(td)
        for entry in summary_data["windows"]:
            check(type(entry)is dict and "raw"in entry and "scope"not in entry,"survey record")
            name=entry.pop("raw")
            check(type(name)is str and re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.-]*",name),"scope name")
            entry["scope"]=copy_raw(summary.parent/name,root)
        data=dump(dict(identity=identity(meta,token,boots),windows=summary_data["windows"]))
        index=sha256(data).hexdigest()
        write(root,index+".json",data)
        for slot,w in enumerate(summary_data["windows"]):
            write(root,w["scope"]+".owner.json",dump(dict(index=index,step="A01",slot=slot)))
        verify_files(root,meta,token,boots,index)
        output.mkdir(mode=0o700)
        for path in root.iterdir():
            path.rename(output/path.name)
        write(output,"load_index.json",dump(dict(load_index=index)))
    return index


if __name__=="__main__":
    import argparse
    parser=argparse.ArgumentParser(description=__doc__)
    for key in ("run","postflash","summary","output"):
        parser.add_argument(key,type=Path)
    args=parser.parse_args()
    print(stage(args.run,args.postflash,args.summary,args.output))
