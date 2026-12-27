"""Offline evidence stationery and provision ZIP. No device communication or signatures."""
import argparse
import hashlib
import io
import json
from pathlib import Path
import sys
import tempfile
import zipfile

E=Path(__file__).resolve().parents[1]
S=E.with_name("E9")
sys.path[:0]=[str(E/"images"),str(S/"bench"),str(S/"station")]
from flash_check import PROFILES, read_bundle, validate, check, ROOT
from prewrite import DESIGN, record, proof, raw_file, initial, available, digest
from sequence import BLANK, LOADED, LIMITS, TARGETS, FLAGS, FUNCTIONS, unpack_verified, read, loads


def fresh(p):
    p=p.absolute()
    check(not p.exists() and not p.is_symlink() and not p.resolve().is_relative_to(E.parents[2]),
          "use an unused external destination")
    return p


def draft(folder,cycles):
    check(len(set(cycles))==len(cycles) and all(k.strip() for k in cycles)
          and (cycles==["functional"] or len(cycles)>=2 and "functional" not in cycles),"cycle names")
    fresh(folder).mkdir()
    base=dict(lot="",serial="",acquisition_id="")
    blank=dict(base,checks=dict.fromkeys(BLANK),upper=dict.fromkeys(LIMITS),trace_id="",off_utc="")
    targets={k:dict(identity="",capacity_MiB=None,mac="",app_sha256="",probe_id="",
               first_read_utc="",claim_sha256="",write_utc="",readback_utc="",verified_utc="",released_utc="",
               checks=dict.fromkeys(FLAGS)) for k in TARGETS}
    journal=dict(base,design_sha256=DESIGN,unit="",after_i04="",i04_utc="",logger_power_removed_utc="",targets=targets,power_removed_utc="")
    post=dict(base,unit="",media="",harness="",after_i05="",display_mac="",trigger_utc="",power_on_utc="",
              finished_utc="",boots=dict.fromkeys(cycles),sd_off={k:dict(max_V=None,error_V=None) for k in cycles},checks=dict.fromkeys(LOADED),observations=dict.fromkeys(FUNCTIONS))
    import vbus_screen
    post["usb_screen"]=vbus_screen.blank()
    forms=[("blank_currents",blank),("journal.json",journal),("postflash",post)]
    if cycles!=["functional"]:
        import gap_archive
        import fuse_sweep
        post["load_index"]=None
        forms.append(("load_survey.json",fuse_sweep.draft(cycles)))
        forms.append(("scope.json",gap_archive.draft(cycles)))
    for k,data in forms:
        with (folder/k).open("x") as stream:
            json.dump(data,stream,indent=2)
            stream.write("\n")


def pack(folder,output):
    from custody import transition
    fresh(output)
    available(folder)
    receipt={}
    with transition(folder,"pack",receipt):
        receipt["sha256"]=package(folder,output)
    return receipt["sha256"]


def package(folder,output):
    original=raw_file(folder/"journal.json")
    journal=loads(original)
    check(set(journal["targets"])==set(TARGETS) and
          all(journal[k] for k in ("unit","serial","lot","after_i04","acquisition_id","power_removed_utc")),
          "incomplete journal")
    files={}
    for k in TARGETS:
        identity,mb,_,app,_,_=PROFILES[k]
        a=journal["targets"][k]
        check((a["identity"],a["capacity_MiB"],a["app_sha256"])==(identity,mb,app)
              and set(a["checks"])==set(FLAGS) and all(v is True for v in a["checks"].values()),
              "target or state")
        for phase in ("initial","readback"):
            path=folder/f"{k}-{phase}.bin"
            files[path.name]=initial(folder,k,journal) if phase=="initial" else raw_file(path,mb<<20)
        for suffix in ("preflight","claim"):
            path=folder/f"{k}-{suffix}.json"
            files[path.name]=raw_file(path)
        gate=loads(files[k+"-preflight.json"])
        for kind in ("request","capture"):
            check(digest(loads(raw_file(folder/f"{k}-{kind}.json")))==digest(gate[kind]),
                  "acquisition changed before pack")
        validate(k,identity,mb,read_bundle(ROOT/(k+"-blank-HOLD.zip")),files[k+"-readback.bin"])
    blob=io.BytesIO()
    with zipfile.ZipFile(blob,"w",compression=zipfile.ZIP_DEFLATED) as z:
        for k,b in files.items():
            z.writestr(k,b)
        z.writestr("journal.json",original)
    raw=blob.getvalue()
    check(loads(unpack_verified(raw))==journal,"journal changed")
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        proof(z,journal)
    available(folder)
    check(original==raw_file(folder/"journal.json"),"journal changed")
    with output.open("xb") as out:
        out.write(raw)
    check(output.read_bytes()==raw,"archive write")
    return hashlib.sha256(raw).hexdigest()


def exercise():
    import os
    os.environ.pop("GR86_I05_CUSTODY",None)
    from dry_unit import blank
    from utc_time import now, stamp
    from datetime import timedelta
    with tempfile.TemporaryDirectory() as td:
        root=Path(td)
        folder=root/"forms"
        draft(folder,["cold","restored"])
        import vbus_screen
        check(read(folder/"postflash")["usb_screen"]==vbus_screen.blank(),"prefilled USB sweep")
        check(not any(read(folder/"postflash")["checks"].values()),"pre-filled disposition")
        scope=read(folder/"scope.json")
        waves=read(folder/"load_survey.json")["windows"]
        check([w["phase"]for w in waves]==["cycle/cold","cycle/restored","cold_service","hot_service",
              "touch_ble","repeated_dips","ripple"]and all(not w["raw"] and not any(w["checks"].values())
              for w in waves) and read(folder/"postflash")["load_index"]is None,"pre-filled fuse survey")
        check(scope["edge_us"] is None and scope["outages"]==
              [dict(before="cold",after="restored",utc_start=None,utc_end=None)],"pre-filled interval")
        draft(root/"routine",["functional"])
        check(not (root/"routine/scope.json").exists() and not (root/"routine/load_survey.json").exists()
              and "load_index" not in read(root/"routine/postflash"),"routine scope")
        for cycles in (["functional","functional"],["cold"]):
            try:
                draft(root/"invalid",cycles)
            except ValueError:
                pass
            else:
                raise AssertionError("cycle identity")
        meta=dict(lot="example",serial="synthetic",unit="02:22:33:44:55:66")
        blank(root,meta,dict(captured_utc=stamp(now()-timedelta(minutes=3)),acquisition_id="a"*32),
              dict(acquisition_id="b"*32),dict(started_utc=stamp(now()-timedelta(minutes=1))))
        with zipfile.ZipFile(root/"provision") as z:
            for name in z.namelist():
                (folder/name).write_bytes(z.read(name))
                if name.endswith("-preflight.json"):
                    for key in ("capture","request"):
                        (folder/name.replace("preflight",key)).write_text(json.dumps(loads(z.read(name))[key]))
        output=root/"packed"
        try:
            pack(folder,output)
        except ValueError as exc:
            check("station custody" in str(exc) or "unknown acquisition" in str(exc),exc)
        else:
            raise AssertionError("forged archive bypassed station custody")
        print("PASS unfilled forms, duplicate and short cycles refused, forged pack refused.")


if __name__=="__main__":
    check(__debug__,"assertions required")
    ap=argparse.ArgumentParser(description=__doc__)
    sub=ap.add_subparsers(required=True,dest="operation")
    d=sub.add_parser("draft")
    d.add_argument("folder",type=Path)
    d.add_argument("cycles",nargs="+")
    p=sub.add_parser("pack")
    p.add_argument("folder",type=Path)
    p.add_argument("destination",type=Path)
    for name in ("begin","preflight","claim"):
        g=sub.add_parser(name)
        g.add_argument("folder",type=Path)
        g.add_argument("target",choices=TARGETS)
        g.add_argument("--mac",required=True)
        g.add_argument("--probe",required=True)
    sub.add_parser("test")
    args=ap.parse_args()
    import sqlite3
    try:
        from product import load
        load()
        if args.operation=="draft":
            draft(args.folder,args.cycles)
            print("Empty forms only. All gates open.")
        elif args.operation in ("begin","preflight","claim"):
            print(record(args.folder,args.target,args.operation,args.mac,args.probe))
        elif args.operation=="pack":
            print(pack(args.folder,args.destination),"provision. Full inspection and chronology still required.")
        else:
            sys.path.append(str(E/"tools"))
            exercise()
    except (OSError,ValueError,TypeError,KeyError,sqlite3.Error) as exc:
        sys.exit("REJECT "+str(exc))
