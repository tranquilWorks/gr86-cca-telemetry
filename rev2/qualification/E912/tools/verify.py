#!/usr/bin/env python3
"""Rebuild the HOLD evidence from native inputs in an empty external directory.

Default mode compares the fresh products with the complete published inventory.
--generate is for an engineering run before issuing the outputs. It never writes
to a checkout. The second run must use a different scratch directory.
"""
import argparse
from concurrent.futures import ThreadPoolExecutor, as_completed
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import time
import tomllib

HOME=Path(__file__).resolve().parents[1]
ROOT=HOME.parents[2]
QUAL=Path("rev2/qualification")
REL=QUAL/"E912"
REVIEW=Path("rev2/reviews/B3-E9/3e4f6ba")
BASE=QUAL/"E9"
CONTROL="a576d0bf82674cf92384fe4c27f157e2b2beba29"
SOURCE=("tools","cad","delta.json","parts.json","pcb-review.toml")
PRODUCTS=("assembly","checks","sourcing","bench","E912-schematics.pdf","E912-visual-review.pdf")
def require(ok,why):
    if not ok:raise ValueError(why)
def cmd(*a):
    return subprocess.check_output(a,cwd=ROOT,text=True).strip()
def digest(path):
    with path.open("rb") as f:return hashlib.file_digest(f,"sha256").hexdigest()
def files(folder,groups):
    for g in groups:
        path=folder/g
        for p in ([path] if path.is_file() else sorted(path.rglob("*"))):
            require(not p.is_symlink(),("unexpected link",p))
            if p.is_file():yield p.relative_to(folder)
def snapshot(folder,groups):
    return {str(f):digest(folder/f) for f in files(folder,groups)}
def clean():
    require(cmd("git","rev-parse","--show-toplevel")==str(ROOT),"repository root")
    require(not cmd("git","status","--porcelain","--untracked-files=all"),"use a clean checkout")
    require(cmd("git","rev-parse",f"HEAD:{BASE}")==CONTROL,"E9.11 tree")
    return cmd("git","rev-parse","HEAD")
def dependencies(rev):
    # Resolve only historical product inputs, including the sealed E9 tree.
    # Later review receipts and unrelated engineering stay outside the run.
    rows=[t.split("  ",1) for t in (HOME/"tools/dependencies.git-blobs").read_text().splitlines()]
    refs={path:oid for oid,path in rows}
    require(len(rows)==len(refs)==214 and all(k.startswith("rev2/") and ".." not in Path(k).parts
            and not Path(k).is_relative_to(REL) for k in refs),"dependency lock")
    with (HOME/"pcb-review.toml").open("rb") as f:spec=tomllib.load(f)
    expected=dict(project=(REL/"cad/GR86_Rev1.kicad_pro").as_posix(),include=[str(REL),str(BASE),*refs])
    require(spec==dict(version=1,boards={"gr86-logger-r2d":expected}),"assurance input map")
    lines=cmd("git","ls-tree","-r",rev,"--",*refs).splitlines()
    inventory={}
    for line in lines:
        meta,k=line.split("\t",1)
        mode,kind,oid=meta.split()
        require((mode,kind)==("100644","blob"),("dependency mode",k))
        inventory[k]=oid
    same(refs,inventory,"historical dependency changed")
    return [BASE,*map(Path,refs)]
def candidate():
    return cmd("git","rev-parse",f"HEAD:{REL}")
def same(old,new,label):
    diff=[k for k in sorted(set(old)|set(new)) if old.get(k)!=new.get(k)]
    require(not diff,(label,len(diff),diff[:20]))
def inventory(rows):
    return "".join(f"{rows[k]}  {k}\n" for k in sorted(rows))
def compare(modea,modeb):
    a,b=[json.loads((p/"receipt.json").read_text()) for p in (modea,modeb)]
    require(modea.resolve()!=modeb.resolve() and a["mode"]=="integrated" and b["mode"]=="challenge","independent passes")
    require(a["comparison"]=="published inventory and evidence matched","development runs do not qualify")
    require(a["control"]==CONTROL and a["tree"]==candidate(),"different product")
    for k in ("revision","tree","control","inputs","products","products_sha256","support_sha256",
              "seal_sha256","comparison","host_normalized"):
        require(a[k]==b[k],k)
    require(digest(HOME/"SHA256SUMS")==a["seal_sha256"],"seal changed")
    subprocess.run([sys.executable,"-B","tools/seal.py","check"],cwd=HOME,check=True)
    for d in (modea,modeb):
        for relative,name in (("inputs.sha256","inputs"),("control/normalized","host_normalized"),
                              ("support.sha256","support_sha256")):
            require(digest(d/relative)==a[name],("verification input",name))
        require(inventory(snapshot(d/"stage"/REL,SOURCE))==(d/"inputs.sha256").read_text(),"staged sources")
        require(inventory(snapshot(d/"stage",dependencies(cmd("git","rev-parse","HEAD"))))==
                (d/"support.sha256").read_text(),"staged dependency integrity")
        require(digest(d/"products.sha256")==a["products_sha256"],"export inventory")
        fresh=snapshot(d/"stage"/REL,PRODUCTS)
        require(len(fresh)==a["products"] and inventory(fresh)==(d/"products.sha256").read_text(),
                "recheck staged output")
        published=snapshot(HOME,PRODUCTS)
        published.pop("sourcing/README.md",None)
        same(published,fresh,"staged and published outputs")
    print("PASS independent rebuilds",a["revision"],a["products"],a["products_sha256"])

def run(mode,scratch,generate):
    require(sys.flags.optimize==0 and not os.environ.get("PYTHONOPTIMIZE"),"enable assertions")
    for k in ["PY","K9","K10","CAM","NGSPICE"]:
        require(os.environ.get(k) and shutil.which(os.environ[k]),"set "+k)
    workers=int(os.getenv("LANES","4"))
    require(1<=workers<=8 and int(os.getenv("JOBS","4"))>=1,"parallelism")
    rev=clean()
    where=scratch.resolve()
    require(scratch.is_absolute() and not where.is_relative_to(ROOT),"use external scratch")
    where.mkdir()
    stage=where/"stage"
    stage.mkdir()
    logs=where/"logs"
    logs.mkdir()
    temp=where/"tmp"
    temp.mkdir()
    env=dict(os.environ,TMPDIR=str(temp),PYTHONDONTWRITEBYTECODE="1",JOBS=os.getenv("JOBS","4"),
             OMP_NUM_THREADS="1",OPENBLAS_NUM_THREADS="1")
    env.pop("PYTHONPATH",None)
    env.pop("PYTHONHOME",None)
    env.pop("PYTHONUNBUFFERED",None)
    if mode=="challenge":
        env.update(PYTHONHASHSEED="537",LC_ALL="C.UTF-8")
    else:env.update(PYTHONHASHSEED="133")
    print("Start",mode,rev,"with",workers,"lanes and",env["JOBS"],"jobs per numerical lane",flush=True)
    if not generate:
        subprocess.run([sys.executable,"-B","tools/seal.py","check"],cwd=HOME,env=env,check=True)
    # Only native and algorithm inputs cross into E912. Keep published results
    # and every prior-run cache outside the build's search path.
    locked=dependencies(rev)
    paths=locked+[REL/g for g in SOURCE]
    with subprocess.Popen(["git","archive",rev,"--",*paths],cwd=ROOT,stdout=subprocess.PIPE) as p:
        subprocess.run(["tar","-xf","-","-C",stage],stdin=p.stdout,check=True)
        require(p.wait()==0,"archive")
    cwd=stage/REL
    e9=stage/BASE
    review=stage/REVIEW
    sealed=snapshot(cwd,SOURCE)
    same(sealed,snapshot(HOME,SOURCE),"archived CAD or tools")
    inputs=hashlib.sha256(inventory(sealed).encode()).hexdigest()
    (where/"inputs.sha256").write_text(inventory(sealed))
    preceding=snapshot(stage,locked)
    same(preceding,snapshot(ROOT,locked),"archived historical inputs")
    (where/"support.sha256").write_text(inventory(preceding))
    require(not list(files(cwd,PRODUCTS)),"published evidence copied")
    board=where/"board"
    power=where/"power"
    timings={}
    def job(label,*commands,at=cwd):
        start=time.monotonic()
        path=logs/(label+".log")
        print("Start",label,flush=True)
        with path.open("w") as log:
            for args in commands:
                print("+"," ".join(map(str,args)),file=log,flush=True)
                code=subprocess.run(args,cwd=at,stdout=log,stderr=subprocess.STDOUT,env=env).returncode
                if code:
                    raise RuntimeError((label,code,str(path),path.read_text(errors="replace")[-1600:]))
        timings[label]=round(time.monotonic()-start,2)
        print("PASS",label,timings[label],"s",flush=True)
    py="python3"
    sh="bash"
    def history():
        job("E911",[sh,"tools/verify911.sh",mode,where/"control"],at=ROOT/BASE)
        job("offers",*([py,i] for i in ("build.py","test_review.py","margins.py","jlc/plan.py",
            "jlc/test_plan.py","jlc/offers/reconcile.py","jlc/offers/test_offers.py")),at=review)
        job("wide",[sh,"bench/procurement/alternate.sh",where/"wide"],
            [sh,"-euo","pipefail","-c",'gzip -cd bench/procurement/wide.csv.gz | cmp - "$1/results/fullEnvelope.csv"',"compare",where/"wide"],at=e9)
    def split():
        # Independent initialized model. Read the sheet meshes only after
        # geometry finishes. All power jobs use disjoint build directories.
        target=power/"split"
        job("split",[py,"tools/power.py",target,"prepare"],
            [env["CAM"],"tools/split_pair.py",target,board])
        job("ripple",[env["CAM"],"tools/switch_ripple.py",target,board])
        dyn=power/"tdk"
        job("TDK-dynamic",[py,"tools/power.py",dyn,"prepare"],
            [env["CAM"],"tools/tdk_dynamic.py",dyn,board])
    def plots():
        job("plot",[sh,"tools/cam.sh",board])
        job("crossplot",[sh,"tools/crossplot.sh",board])
        job("lands",[env["CAM"],"tools/lands.py",board],[env["PY"],"tools/drills.py",board],
            *([env["CAM"],"tools/"+name+".py",board] for name in ("fmr","connectors","process")))
        job("visual",[sh,"tools/visual.sh",board])
        job("base",[sh,"tools/analyze.sh",board,"base"])
        # The two tasks read the same immutable geometry and produce disjoint outputs.
        if workers>=2:
            with ThreadPoolExecutor(max_workers=1) as extra:
                remaining=extra.submit(common)
                job("geometry",[sh,"tools/analyze.sh",board,"geometry"])
                split()
                remaining.result()
        else:
            job("geometry",[sh,"tools/analyze.sh",board,"geometry"])
            split()
            common()
    def common():
        job("paths",[sh,"tools/analyze.sh",board,"paths"])
        job("startup",[sh,"tools/analyze.sh",board,"startup"])
        job("sensors",[sh,"tools/analyze.sh",board,"sensors"])
        job("changes",[env["CAM"],"tools/change_review.py",board])
    def electric(tag):job("buck-"+tag,[sh,"tools/electrical.sh",power,tag])
    with ThreadPoolExecutor(max_workers=workers) as pool:
        work=[pool.submit(history)]
        job("native",[sh,"tools/native.sh",board])
        job("network",[env["CAM"],"tools/remote_caps.py",board])
        work.append(pool.submit(plots))
        # The independent power experiments use different builds and scratch
        # directories. Geometry extraction must precede path and sensor work.
        order=("distributed","grid","coupled","startup")
        if mode=="challenge":order=("grid","distributed","startup","coupled")
        work.extend(pool.submit(electric,x) for x in order)
        for f in as_completed(work):f.result()
    # Auxiliary pin test reads both load sweep and ripple.
    job("taps",[env["CAM"],"tools/pwm_taps.py",power/"split",board])
    job("rectifier",[py,"tools/rectifier.py"])
    job("evidence",[py,"tools/ports.py"],[py,"tools/sensor_drive.py"],
        [py,"tools/evidence.py"],[py,"tools/margin_report.py"])
    job("traveler",[py,"tools/bench.py","--write"],[py,"tools/bench.py",mode])
    job("challenge",[py,"tools/challenge.py",mode])
    same(preceding,snapshot(stage,locked),"historical inputs")
    prefs=cwd/"cad/GR86_Rev1.kicad_prl"
    require("cad/GR86_Rev1.kicad_prl" not in sealed,"local project preferences")
    prefs.unlink(missing_ok=True)
    same(sealed,snapshot(cwd,SOURCE),"changed inputs")
    outputs=snapshot(cwd,PRODUCTS)
    require(len(outputs)>180,"output set")
    require(set(snapshot(cwd,["."]))==set(sealed)|set(outputs),"unowned output")
    (where/"products.sha256").write_text(inventory(outputs))
    if not generate:
        published=snapshot(HOME,PRODUCTS)
        published.pop("sourcing/README.md",None)
        same(published,outputs,"generated evidence differs")
        subprocess.run([sys.executable,"-B","tools/seal.py","check"],cwd=HOME,env=env,check=True)
    require(clean()==rev,"checkout changed")
    receipt=dict(mode=mode,revision=rev,tree=candidate(),control=CONTROL,inputs=inputs,products=len(outputs),
        support_sha256=digest(where/"support.sha256"),seal_sha256=None if generate else digest(HOME/"SHA256SUMS"),
        products_sha256=digest(where/"products.sha256"),host_normalized=digest(where/"control/normalized"),
        comparison="generated" if generate else "published inventory and evidence matched",
        elapsed_s=timings)
    (where/"receipt.json").write_text(json.dumps(receipt,indent=2,sort_keys=True)+"\n")
    print("PASS",receipt["comparison"],inputs,len(outputs),receipt["products_sha256"],flush=True)
if __name__=="__main__":
    a=argparse.ArgumentParser(description=__doc__)
    a.add_argument("mode",choices=["integrated","challenge","compare"])
    a.add_argument("scratch",type=Path)
    a.add_argument("second",type=Path,nargs="?")
    a.add_argument("--generate",action="store_true")
    args=a.parse_args()
    if args.mode=="compare":
        require(args.second and not args.generate,"two scratch directories")
        compare(args.scratch,args.second)
    else:
        require(not args.second,"one fresh scratch directory")
        run(args.mode,args.scratch,args.generate)
