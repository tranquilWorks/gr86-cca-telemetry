"""Offline readback. No campaign, hardware, supplier access, writeback or release."""
import json
from pathlib import Path
import re
import subprocess
import sys
import tempfile
from urllib.parse import unquote
from windings import HERE as E,B,D,check,digest
from supply import read,index
import supply
import package
import decision

ROOT=E.parents[2]
REVIEW=ROOT/"rev2/reviews/B3-E9/66abbcd"
CUR=ROOT/"rev2/reviews/CURRENT.md"


def git(*args):
    return subprocess.check_output(["git",*args],cwd=ROOT,text=True).strip()


def links():
    files=[*E.rglob("*.md"),REVIEW/"PROGRESS.md",REVIEW/"RESULTS.md",CUR]
    count=0
    for f in files:
        for dest in re.findall(r'\]\(([^)\n]+)\)',f.read_text()):
            if dest.startswith("https://"):
                continue
            target,_,slug=unquote(dest).partition("#")
            ref=(f.parent/target).resolve() if target else f
            check(ref.is_relative_to(ROOT) and ref.exists(),(f,dest))
            if slug and ref.suffix==".md":
                heads=re.findall(r"^#+\s+(.+)$",ref.read_text(),re.M)
                check(slug in [re.sub(r"[^\w -]","",s.lower()).replace(" ","-") for s in heads],(f,slug))
            count+=1
    print("PASS",count,"local links including section targets in",len(files),"documents")


def verify():
    check(__debug__,"assertions required")
    for name,sha in (("E913","c86669ae021b219a9b6e173f3a81fd9aea3e728e"),
                     ("E912","9a0c5783ab2cbd8fff2ad932e291db378d6af21d"),
                     ("E9","a576d0bf82674cf92384fe4c27f157e2b2beba29")):
        path="rev2/qualification/"+name
        check(git("rev-parse","HEAD:"+path)==sha and not git("status","--porcelain","--",path),name)
    for name,oid in zip(("INDEPENDENT.md","PERSISTENT.md","native-screen-HOLD.csv","replay_write.py",
                        "supply-priorities-HOLD.csv"),("3d61a15bbbc82942ee2e483f2f5b7d905eb7adb2",
                        "590c3561e507ae1cf0c98206481c6cf4d8f877b9","9aac1b695a52fe623e6ff6126202acf7806820e8",
                        "d7622bb0ea95505a42f28f427c9e43cac074545e","17fbb51b7d4e57f30221bf87e94ff91cc7ec4405"),strict=True):
        check(git("hash-object",str(REVIEW/name))==oid,name)
    files=[p for p in E.rglob("*") if p.is_file() and p!=E/"SHA256SUMS" and "__pycache__" not in p.parts]
    check(not any(p.is_symlink() for p in E.rglob("*")),"unexpected symlink")
    manifest="".join(f"{digest(p)}  {p.relative_to(E)}\n" for p in sorted(files,key=lambda x:str(x.relative_to(E))))
    check(manifest==(E/"SHA256SUMS").read_text(),"product inventory")
    check(digest(B/"checks/pins.json")==digest(D/"checks/pins.json"),"pin delta")
    for name in ("ipc.json","diagnostic-10-HOLD.json"):
        obj=json.loads((B/"checks"/name).read_text())
        check(obj["nets"]==279 and obj["plated_barrels"]==861 and not any(obj[k] for k in
              ("shorts","opens","unmatched","unprobed_islands","unprobed_conductive_groups")),name)
    for tag in ("preferred","fallback"):
        r=index(read(E/f"audit/{tag}-HOLD.csv"),"ref")
        check(len(r)==367 and sum(int(x["PTH_joints"]) for x in r.values())==52,tag)
        check({k for k,v in r.items() if v["process"]=="owner"}==({"U401"} if tag=="preferred" else {"U401","C407"}),tag)
        check(all((float(x["face_SMD_paste_mm2"])>0)==x["process"].startswith("SMT") for x in r.values()),"paste")
    check(len(read(E/"audit/usb-stitch-HOLD.csv"))==13 and
          len(read(E/"audit/usb-return-HOLD.csv"))==111 and
          all(float(r["outside_own_0p60mm_via_radius_mm"])==0 for r in read(E/"audit/usb-return-HOLD.csv")),"return")
    check(json.loads((E/"power/decision-HOLD.json").read_text())==json.loads(decision.measurements()),"decision")
    for part in ("7443551151","7443551181"):
        c=json.loads((E/f"power/{part}-cad-HOLD.json").read_text())
        check(c["part"]["MPN"]==part and not c["part"]["LCSC"] and c["dc_rows"]==1728
              and c["accepted_dc_states"]==168 and c["native"]["checks/pins.json"]==digest(B/"checks/pins.json"),part)
    with tempfile.TemporaryDirectory() as td:
        folder=Path(td)
        (folder/"public-check-HOLD.csv").write_bytes((E/"sourcing/public-check-HOLD.csv").read_bytes())
        supply.OUT=folder
        supply.main()
        for f in folder.iterdir():
            check(digest(f)==digest(E/"sourcing"/f.name),f.name)
    package.main()
    steps=read(E/"bench/first-article/record.csv")
    check(len(steps)==16 and {s["test_id"] for s in steps}=={f"{k}{i:02d}" for k,n in (("I",7),("A",9))
          for i in range(1,n+1)} and all(r["result"]=="BLOCKED" and not r["measured"] for r in steps),"steps")
    for args in (["blank.py"],["landed.py","--test"],["bench.py","setup"]):
        subprocess.run([sys.executable,"-B",E/"tools"/args[0],*args[1:]],cwd=E,check=True)
    links()
    print("PASS",len(files),"E914 files. HOLD. No physical, purchasing or release authority.")


if __name__=="__main__":
    check(len(sys.argv)==1,"offline verifier only, no qualification modes")
    verify()
