"""Offline E9.15 integrity and gate readback. No modeling, equipment access or authority."""
from pathlib import Path
import json
import os
import re
import subprocess
import sys
from urllib.parse import unquote

from power_report import HOME as E, F, read, check, digest
import factory
import power_report

ROOT=E.parents[2]
R=ROOT/"rev2/reviews/B3-E9/3747ddd"
CURRENT=ROOT/"rev2/reviews/CURRENT.md"
TREE_IDS={
    "rev2/qualification/E9":"a576d0bf82674cf92384fe4c27f157e2b2beba29",
    "rev2/qualification/E912":"9a0c5783ab2cbd8fff2ad932e291db378d6af21d",
    "rev2/qualification/E913":"c86669ae021b219a9b6e173f3a81fd9aea3e728e",
    "rev2/qualification/E914":"c4788eb2da0e4a4246e338f1e8b83dd280cc7049",
    "rev2/reviews/B3-E9/66abbcd":"48ea7c886164cde8c980d57f794122ccb86d4353"}


def git(*args):
    return subprocess.check_output(["git",*args],text=True,cwd=ROOT).strip()


def manifest():
    files=sorted((p for p in E.rglob("*") if p.is_file() and p!=E/"SHA256SUMS"
                  and "__pycache__" not in p.parts),key=lambda p:str(p.relative_to(E)))
    check(not any(p.is_symlink() for p in E.rglob("*")),"linked product")
    return "".join(f"{digest(f)}  {f.relative_to(E)}\n" for f in files)


def links():
    n=0
    docs=[*E.rglob("*.md"),*R.glob("*.md"),CURRENT]
    for f in docs:
        for link in re.findall(r"\]\(([^)\n]+)\)",f.read_text()):
            if link.startswith("https://"):
                continue
            name,_,anchor=unquote(link).partition("#")
            dest=(f.parent/name).resolve() if name else f
            check(dest.is_relative_to(ROOT) and dest.exists(),(f,link))
            if anchor and dest.suffix==".md":
                heads=re.findall(r"^#+\s+(.+)$",dest.read_text(),re.M)
                check(anchor in [re.sub(r"[^\w -]","",s.lower()).replace(" ","-") for s in heads],(f,link))
            n+=1
    print("PASS",n,"local links and Markdown anchors across",len(docs),"documents")


def verify():
    check(__debug__ and not os.getenv("PYTHONOPTIMIZE"),"disable optimization")
    for path,h in TREE_IDS.items():
        check(git("rev-parse","HEAD:"+path)==h and not git("status","--porcelain","--",path),path)
    for file,h in (("PERSISTENT.md","9ae085605b0d24f2284b21090a3aa7d9cd6a6c21"),
                   ("INDEPENDENT.md","3e3a1242e1a367af0e5c851cd9396e6be51903fd"),
                   ("timing-screen-HOLD.csv","615a4fd3883d794a1548d2c912c8736b9c2d5f7a")):
        check(git("hash-object",R/file)==h,file)
    for line in (F/"SHA256SUMS").read_text().splitlines():
        h,p=line.split("  ",1)
        check(digest(F/p)==h,p)
    check((E/"SHA256SUMS").read_text()==manifest(),"E9.15 inventory")
    for path in (CURRENT,R/"RESULTS.md",R/"PROGRESS.md"):
        check("HOLD" in path.read_text(),path)
    check(digest(E/"SHA256SUMS") in (R/"RESULTS.md").read_text(),"unbound result")
    links()
    power_report.main()
    factory.main()
    p=E/"bench/first-article"
    steps={r["test_id"]:r for r in read(p/"record.csv")}
    check(set(steps)=={f"{k}{i:02d}" for k,n in (("I",7),("A",9)) for i in range(1,n+1)}
          and all(v["result"]=="BLOCKED" and not v["measured"] for v in steps.values()),"unfilled rows")
    for name,r in steps.items():
        manual=p/("ITP.md" if name.startswith("I") else "ATP.md")
        check(r["acceptance"] in manual.read_text(),name)
    check(not re.search(r"\b(BLE|synchroniz\w*|SD)\b",steps["I04"]["acceptance"]) and
          "blank_currents" in steps["I04"]["acceptance"] and "pre-boot" in steps["I05"]["acceptance"] and
          "durable telemetry sync and BLE" in steps["A01"]["acceptance"],"sequence")
    template=json.loads((p/"run-template.json").read_text())
    check(template["inspection"]=="E9.15" and
          all(template["artifacts"][k]=={"file":"","sha256":""} for k in ("blank_currents","provision","postflash")),
          "open record")
    for job in ("tools/gauges.py","operator/evidence.py test","../E914/tools/blank.py",
                "../E914/tools/landed.py --test","tools/bench.py setup"):
        subprocess.run([sys.executable,"-B",*job.split()],cwd=E,check=True,timeout=300)
    print("PASS",len(manifest().splitlines()),"E915 files plus inventory. HOLD. Manual review only.")


if __name__=="__main__":
    verify()
