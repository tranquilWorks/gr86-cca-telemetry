"""Verify sealed E916 engineering evidence offline. No execution of the switched solver or hardware."""
import json
import os
from pathlib import Path
import re
import subprocess
import sys
from urllib.parse import unquote
import zipfile

from reduce import E, R, P, TAGS, require, hash16, records
from replay import METER, FLAGS, G, PINS

ROOT=E.parents[2]
CURRENT=ROOT/"rev2/reviews/CURRENT.md"
FIXED={
    "rev2/qualification/E9":"a576d0bf82674cf92384fe4c27f157e2b2beba29",
    "rev2/qualification/E912":"9a0c5783ab2cbd8fff2ad932e291db378d6af21d",
    "rev2/qualification/E913":"c86669ae021b219a9b6e173f3a81fd9aea3e728e",
    "rev2/qualification/E914":"c4788eb2da0e4a4246e338f1e8b83dd280cc7049",
    "rev2/qualification/E915":"53ceb24135a8e9f851c0b8aaa4abf2d21c18c213",
    "rev2/reviews/B3-E9/66abbcd":"48ea7c886164cde8c980d57f794122ccb86d4353",
    "rev2/reviews/B3-E9/3747ddd":"735805cb54c80998cc84df1c9797808b9f792665"}
INCOMING={
    "INDEPENDENT.md":"b52141d4ef2e2cd7c48182bda9436b38596edca6",
    "PERSISTENT.md":"d4b1e4b4bf7d7ba99980543d87d7278c03250fe5",
    "switching-HOLD.zip":"8233f00e5306b7696d48cbc5e559831de1f53b6e",
    "switching-summary-HOLD.csv":"f5c4f442fcc51499f7d7f197903989e445a01d1c",
    "verify_traces.py":"bd619936e5cc45e29827250b8499939655f0dd2d"}


def git(*args):
    return subprocess.check_output(["git",*args],text=True,cwd=ROOT).strip()


def manifest():
    paths=sorted(p for p in E.rglob("*") if p.is_file() and p!=E/"SHA256SUMS"
                 and "__pycache__" not in p.parts)
    require(not any(p.is_symlink() for p in E.rglob("*")),"linked evidence")
    return "".join(f"{hash16(p.read_bytes())}  {p.relative_to(E)}\n" for p in paths)


def links():
    docs=[*E.rglob("*.md"),*R.glob("*.md"),CURRENT]
    good=0
    for p in docs:
        for item in re.findall(r"\]\(([^)\n]+)\)",p.read_text()):
            if item.startswith("https://"):
                continue
            name,_,anchor=unquote(item).partition("#")
            target=(p.parent/name).resolve() if name else p
            require(target.is_relative_to(ROOT) and target.exists(),(p,item))
            if anchor and target.suffix==".md":
                titles=re.findall(r"^#+\s+(.+)$",target.read_text(),re.M)
                require(anchor in [re.sub(r"[^\w -]","",t.lower()).replace(" ","-") for t in titles],(p,item))
            good+=1
    print("PASS",good,"local links and anchors in",len(docs),"documents")


def inputs():
    for name,sha in FIXED.items():
        require(git("rev-parse","HEAD:"+name)==sha and not git("status","--porcelain","--",name),name)
    for file,sha in INCOMING.items():
        require(git("hash-object",R/file)==sha,file)
    for f,h in PINS.items():
        require(hash16((G/f).read_bytes())==h,f)
    for line in (G.parent/"SHA256SUMS").read_text().splitlines():
        h,f=line.split("  ",1)
        require(hash16((G.parent/f).read_bytes())==h,f)
    require({p.stem for p in (P/"pulses").glob("*.zip")}==set(TAGS),"case set")
    for tag in TAGS:
        with zipfile.ZipFile(P/"pulses"/(tag+".zip")) as z:
            source=json.loads(z.read("solver.json"))
            build=source["build"]
            require(build["parent"]==METER and build["dependencies"]==PINS and build["flags"]==FLAGS
                    and "12.2.0" in build["compiler"] and len(source["inputs"])==10,tag)
    print("PASS frozen products, handoffs, E915 checksums and pinned replay provenance")


def outcomes():
    table={r["case"]:r for r in records((P/"decision-HOLD.csv").read_bytes())}
    require(len(table)==20 and all(r["status"]=="HOLD" for r in table.values()),"decision coverage")
    for name,key,value in [("control-1.25","write_cuts",138),("control-1.25","write_periods",566),
        ("issued","write_cuts",192),("workFine","sub_1us",513),("workFine","post_PG5",37),
        ("workFine","post_guard",14),("workFine","core_on",0),("work8","sub_1us",0),
        ("ride5","total_min_slack_ns",-228.5)]:
        require(float(table[name][key])==value,(name,key))
    require(float(table["step"]["step_mA"])<6 and float(table["issued"]["write_mA"])<-169 and
            float(table["slowFine"]["fall_mV"])>7.39,"adverse results missing")
    challenge={r["case"]:r for r in records((P/"charge/comparison-HOLD.csv").read_bytes())}
    require(len(challenge)==10 and all(v["status"]=="HOLD" for v in challenge.values())
            and float(challenge["late5"]["discharge_spare_ms"])<-.98 and
            float(challenge["issued"]["write_mA"])<-169 and
            float(challenge["workFine"]["post_guard"])==14 and
            float(challenge["step"]["step_mA"])<6,"matched power controls")
    for f,markers in {
        "sequence":("77 refusals", "gap GR1 does not match first SD bus bytes", "REFUSED missing gap archive"),
        "cli":("46 refusals", "9 members reopened"),
        "gap":("four original A01 archive members", "9000000 +/- 700 us"),
        "charge-repack":("10 regenerated C++ sources","10 byte-identical"),
        "integrated":("PASS scratch manifest, no automatic approval","PASS reset uncertainty"),
    }.items():
        data=(E/"checks"/(f+"-HOLD.txt")).read_text()
        require(all(text in data for text in markers),("staged evidence",f))
    p=E/"bench/first-article"
    steps={r["test_id"]:r for r in records((p/"record.csv").read_bytes())}
    require(set(steps)=={f"{k}{i:02d}" for k,n in (("I",7),("A",9)) for i in range(1,n+1)}
            and all(v["result"]=="BLOCKED" and not v["measured"] for v in steps.values()),"unfilled rows")
    for name,r in steps.items():
        manual=p/("ITP.md" if name.startswith("I") else "ATP.md")
        require(r["acceptance"] in manual.read_text(),name)
    require(not re.search(r"\b(BLE|synchroniz\w*|SD)\b",steps["I04"]["acceptance"])
            and "blank_currents" in steps["I04"]["acceptance"]
            and all(x in steps["I05"]["acceptance"] for x in ("preflight","claim_sha256","logger_power_removed_utc",
                "Record power_removed_utc","pre-boot"))
            and "gap_proof" in steps["A01"]["acceptance"] and "fresh gap decode" in steps["A01"]["acceptance"],"sequence")
    template=json.loads((p/"run-template.json").read_bytes())
    require(template["inspection"]=="E9.16" and
            all(template["artifacts"][k]=={"file":"","sha256":""} for k in ("blank_currents","provision","postflash","gap_proof")),
            "open record")
    print("PASS negative controls and all 16 physical dispositions remain blocked")


def verify():
    require(__debug__ and not os.getenv("PYTHONOPTIMIZE"),"disable optimization")
    inputs()
    require((E/"SHA256SUMS").read_text()==manifest(),"inventory")
    require(hash16((E/"SHA256SUMS").read_bytes()) in (R/"RESULTS.md").read_text(),"unbound inventory")
    for f in (CURRENT,R/"RESULTS.md",R/"PROGRESS.md",E/"README.md"):
        require("HOLD" in f.read_text(),f)
    links()
    for job in ("tools/reduce.py","tools/charge_report.py","tools/loop_guard.py","tools/intake.py",
                "tools/decision.py","tools/tail.py","tools/lots.py","tools/backup.py",
                "tools/recover.py","tools/gap_test.py","operator/evidence.py test",
                "tools/gate_test.py","tools/bench.py setup"):
        subprocess.run([sys.executable,"-B",*job.split()],cwd=E,check=True,timeout=300)
    outcomes()
    print("PASS",len(manifest().splitlines()),"E916 files plus inventory. HOLD.")


if __name__=="__main__":
    verify()
