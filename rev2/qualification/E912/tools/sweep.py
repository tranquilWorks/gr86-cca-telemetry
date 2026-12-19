"""Run every sealed converter case. Resume only inside the same private run."""
import hashlib
from pathlib import Path
import subprocess
import sys

from power import clean_env,prepare,HOME,OPTIONS,require
from results import sha

MODES=("fullIssued","fullHalf","fullCap")


def identity(root):
    paths=[root/"power"/p for p in ("passives","design.py","passives.cpp","model.py",
          "model-contract.json","regulated.py","limits.py","issued/timing.csv","issued/uvlo.csv","issued/main.csv")]
    paths.extend((root/"evidence"/name for name in ("BOM.csv","native.xml")))
    require(sha(paths[-2])==sha(HOME/"assembly/BOM.csv") and sha(paths[-1])==sha(HOME/"checks/native.xml"),"input binding")
    token=OPTIONS+"".join(sha(p) for p in paths)
    return hashlib.sha256(token.encode()).hexdigest()


def sweep(root):
    if not (root/"power/passives").exists():
        prepare(root)
    seal=root/"input.sha256"
    if not seal.exists():
        require(not any((root/"results").iterdir()),"use an empty results directory on first launch")
        seal.write_text(identity(root)+"\n")
    require(identity(root)==seal.read_text().strip(),"changed model or evidence")
    for mode in MODES:
        p=root/"results"/(mode+".csv")
        count=0
        if p.is_file():
            raw=p.read_bytes()
            if not raw.endswith(b"\n"):
                raw=raw[:raw.rfind(b"\n")+1]
                p.write_bytes(raw)
            with p.open() as f:
                count=max(0,sum(1 for line in f)-1)
        require(0<=count<=13664,(mode,count))
        print(mode,count,flush=True)
        if count!=13664:
            env=dict(clean_env(),RESUME=str(count))
            subprocess.run([sys.executable,"power/design.py",mode,OPTIONS],cwd=root,env=env,check=True)
        require(sum(1 for row in p.open())==13665,mode)
    require(identity(root)==seal.read_text().strip(),"input changed during simulation")
    for tool in ("dynamic","regulator"):
        subprocess.run([sys.executable,"tools/"+tool+".py",root],cwd=HOME,env=clean_env(),check=True)


if __name__=="__main__":
    require(sys.flags.optimize==0 and len(sys.argv)==2,"usage: sweep.py WORK")
    sweep(Path(sys.argv[1]).resolve())
