#!/usr/bin/env python3
"""Offline receipt check for a clean copy of the E9.12 review and its engineering inputs.

Uses only the Python 3.11 standard library. This verifies archive consistency.
Use the product's verify.py for independent builds and the ITP for hardware.
"""
from pathlib import Path
import csv
import gzip
import hashlib
import json
from zipfile import ZipFile

from readback import check, identity

HERE = Path(__file__).resolve().parent
V = HERE/"verification"
ROOT = HERE.parents[4]
NEW = ROOT/"rev2/qualification/E912"
BASE = ROOT/"rev2/qualification/E9"


def sha(p):
    with p.open("rb") as stream:
        return hashlib.file_digest(stream,"sha256").hexdigest()


def inventory(path, root):
    checked = set()
    for row in path.read_text().splitlines():
        digest, name = row.split("  ",1)
        f = root/name
        check(name and str(Path(name)) == name and not f.is_symlink() and
              f.resolve().is_relative_to(root) and name not in checked, ("inventory path",name))
        check(sha(f) == digest, ("digest",name))
        checked.add(name)
    return checked


def files(p):
    return {str(f.relative_to(p)) for f in p.rglob("*") if f.is_file()}


def evidence():
    items = inventory(HERE/"SHA256SUMS", HERE)
    check(items == files(HERE)-{"SHA256SUMS"}, "review inventory")
    tree = identity()
    sealed = inventory(NEW/"SHA256SUMS", NEW)
    check(len(sealed)==857 and sealed == files(NEW)-{"SHA256SUMS"}, "E9.12 inventory")
    support = inventory(V/"support.sha256", ROOT)
    extra = {line.split("  ",1)[1] for line in (NEW/"tools/dependencies.git-blobs").read_text().splitlines()}
    check(len(extra)==214 and support==extra|{"rev2/qualification/E9/"+k for k in files(BASE)}, "support inputs")
    native = inventory(V/"inputs.sha256", NEW)
    report = inventory(V/"products.sha256", NEW)
    docs = {"README.md","REVISION.md","VERIFICATION.md","sourcing/README.md"}
    check(len(native)==523 and len(report)==330 and len(native|report|docs)==len(sealed) and
          native|report|docs==sealed, "native, product and maintained document coverage")
    aa = json.loads((V/"integrated.json").read_text())
    bb = json.loads((V/"challenge.json").read_text())
    common = dict(tree=tree,control="a576d0bf82674cf92384fe4c27f157e2b2beba29",
                  products=len(report),comparison="published inventory and evidence matched",
                  products_sha256=sha(V/"products.sha256"),inputs=sha(V/"inputs.sha256"),
                  support_sha256=sha(V/"support.sha256"),host_normalized=sha(V/"host-normalized.txt"),
                  seal_sha256=sha(NEW/"SHA256SUMS"))
    check(aa["revision"]==bb["revision"]=="4b3e4ece07bad9c8b4ea588601f955153a1344b9", "scoped build revision")
    jobs = set("E911 base buck-coupled buck-distributed buck-grid buck-startup challenge changes crossplot "
               "evidence geometry lands native network offers paths plot rectifier ripple sensors split "
               "startup taps TDK-dynamic traveler visual wide".split())
    with ZipFile(V/"logs.zip") as z:
        names = {mode+"/"+n+".log" for mode in ("integrated","challenge") for n in jobs|{"driver"}}
        check(set(z.namelist())==names and len(z.namelist())==len(names) and z.testzip() is None,"log coverage")
        for mode,r in (("integrated",aa),("challenge",bb)):
            check(r["mode"]==mode and all(r[k]==v for k,v in common.items()),("receipt",mode))
            check(set(r["elapsed_s"])==jobs,("jobs",mode))
            run = z.read(mode+"/driver.log").decode()
            for job,seconds in r["elapsed_s"].items():
                check(seconds>0 and f"PASS {job} {seconds} s\n" in run, (mode,job))
            check(f"Start {mode} {aa['revision']} " in run and "Verified" in run and
                  common["products_sha256"] in run, "driver")
    compare = (V/"comparison.txt").read_text()
    check(f"PASS independent rebuilds {aa['revision']} 330 {common['products_sha256']}" in compare,
          "verification comparison")
    plan = json.loads((V/"plan.json").read_text())
    board = plan["boards"]["gr86-logger-r2d"]
    selectors = json.loads((HERE/"selection.json").read_text())
    stamp = board["candidate"]["snapshot_sha256"]
    check(plan["status"]=="planned" and plan["candidate_commit"]==aa["revision"] and
          plan["packets_rendered"]==0 and board["reason"]=="baseline_has_no_manifest" and
          len(board["candidate"]["include"])==216 and len(selectors)==5 and all(
              len(opt)==2 and opt[0]["snapshot"]==opt[1]["snapshot"] and
              (opt[0]["snapshot"]==stamp)==(name in ("new_map","review_only"))
              for name,opt in selectors.items()),"assurance map")
    print("PASS product",tree,len(sealed)+1,"files and",len(support),"support files")
    print("PASS two matching receipts,",len(jobs),"jobs per run and 10 assurance selections")


def events():
    data = json.loads((HERE/"extra.json").read_text())
    with gzip.open(HERE/"extra.csv.gz","rt") as fp:
        events = list(csv.DictReader(fp, strict=True))
    check(len(events)==data["original"]+data["refined"] and data["original"]==768 and
          data["faults"]==0, "additional stimulus count")
    tags = set()
    for r in events:
        sample, dt = int(r["sample"]), float(r["dt_ns"])
        tag = sample,dt
        check(1<=sample<=768 and tag not in tags and dt in (2.5,1.25,.625,.3125), tag)
        tags.add(tag)
        check(not r["faults"] and all(r[k]=="True" for k in ("installed","screen","pass","expected")) and
              all(4.9005<=float(r["lo"+k])<=float(r["hi"+k])<=5.0995 for k in "PAST") and
              float(r["ripple_mV"])>=13 and float(r["short_ns"])>=1001+2*dt and
              float(r["loG"])>=4.83 and float(r["loO"])>=4.68,tag)
    picked = {d["sample"] for d in data["paired"].values()}
    check(tags=={(k,2.5) for k in range(1,769)}|{(k,h) for k in picked for h in (1.25,.625,.3125)},
          "adaptive repeats")
    fields={"low_V":lambda r:min(float(r["lo"+p]) for p in "PAST"),
            "high_V":lambda r:max(float(r["hi"+p]) for p in "PAST"),
            "GPS_V":lambda r:float(r["loG"]), "U151_V":lambda r:float(r["loX"]),
            "U151_window_V":lambda r:float(r["dcXmin"]), "U152_V":lambda r:float(r["loY"]),
            "off_ns":lambda r:float(r["regulated_off_slack_ns"]), "ripple_mV":lambda r:float(r["ripple_mV"])}
    check(fields.keys()==data["limits"].keys()==data["paired"].keys(), "sample fields")
    for key,read in fields.items():
        select=max if key=="high_V" else min
        limit=select(events,key=read)
        check(data["limits"][key]==dict(value=read(limit),sample=int(limit["sample"]),
              dt_ns=float(limit["dt_ns"])), ("limiting case",key))
        initial=select((r for r in events if float(r["dt_ns"])==2.5),key=read)
        refined=[read(r) for r in events if r["sample"]==initial["sample"]]
        check(data["paired"][key]==dict(sample=int(initial["sample"]),values=refined), ("refinement",key))
    print("PASS additional regulator samples",len(events))


if __name__=="__main__":
    evidence()
    events()
    print("Engineering HOLD. No purchasing or physical acceptance.")
