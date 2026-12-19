"""Generate a nonorderable trial in a NEW external detached worktree. Never export it as the preferred build."""
import csv
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys

from windings import B, D, HERE, LEADS, CONTROL, check, digest


def adapt(x,mpn):
    def patch(name,*pairs):
        p=x/"tools"/name
        s=p.read_text()
        for a,b in pairs:
            check(a in s,(name,a))
            s=s.replace(a,b)
        p.write_text(s)
    u,r,d,rms,sat,_=LEADS[mpn]
    # Verify the historical ledger first, then retire just that MP's observation
    # in memory. No rewrites of any purchased, sealed or dated table.
    patch("selection.py",("OBSERVED = observations()",f"""OBSERVED = observations()
require(OBSERVED["L121"]["mpn"]=="7443551600" and OBSERVED["L121"]["code"]=="C6089378", "historical L121")
HISTORICAL_L121=OBSERVED.pop("L121")
GLOBAL_INTAKE["L121"]="{mpn}" """.rstrip()),
          ("E9.13 engineering HOLD","E9.14 winding trial HOLD"))
    patch("buck_parts.py",(CONTROL,mpn),('"C6089378"','""'),("6u /20%",f"{u:g}u /20%"),
          ("6uH",f"{u:g}uH"),("6 uH, DCR max 9.24 milliohm at 20 C. 14 A",
          f"{u:g} uH, DCR max {r*1.1:g} milliohm at 20 C. {sat:g} A"))
    patch("build.py",('IDENT = "B3-E9.13"',f'IDENT = "E914T{mpn[-3:]}"'),('GR86 R2D E9.13','GR86 R2D TRIAL'))
    patch("packages.py",(CONTROL,mpn))
    patch("power.py",(CONTROL,mpn),('2,100,66,6"',f'2,100,66,{u:g}"'),
          ('("15u","6u")',f'("15u","{u:g}u")'),
          ('.00943,Irms_A=12,Isat_A=14',f'{d},Irms_A={rms},Isat_A={sat}'))
    patch("split_pair.py",('ceiling_A"]<14','ceiling_A"]<parts["Isat_A"]'),
          ('rms_A"]<12','rms_A"]<parts["Irms_A"]'))
    patch("sourcing.py",('{"RNCF0603TKY4K70"} if fallback',
                         '(set(GLOBAL_INTAKE.values())-{"FMR0H104ZF"}) if fallback'))
    # Re-evaluate the DC load ledger with the actual trial over unchanged branch
    # charge, radio, conductor and GNSS assumptions. No dynamic approval.
    for f in ("checks/power/charge.csv","checks/retention.csv","tools/distribution.py"):
        shutil.copyfile(D/f,x/f)
    patch("distribution.py",("5.6e-6<=inductance<=15.0001e-6",
          f'(parts["L121"]["MPN"]=="{mpn}" and inductance=={u:g}*1e-6 and 15.0001e-6<inductance<=18e-6)'))


def read(p):
    with p.open() as f:
        return list(csv.DictReader(f))


def main():
    work=Path(sys.argv[1]).resolve()
    mpn=sys.argv[2]
    check(__debug__ and mpn in LEADS and mpn!=CONTROL and not work.exists()
          and not work.is_relative_to(B.parents[2]),"new external trial directory required")
    work.mkdir(parents=True)
    x=work/"tree/rev2/qualification/E913"
    subprocess.run(["git","worktree","add","--detach",str(work/"tree"),"HEAD"],cwd=B,check=True)
    check(subprocess.check_output(["git","rev-parse","HEAD:rev2/qualification/E913"],cwd=x,text=True).strip()
          =="c86669ae021b219a9b6e173f3a81fd9aea3e728e","seal")
    def run(*args):
        subprocess.run(args,cwd=x,check=True)
    adapt(x,mpn)
    run(os.environ["PY"],"tools/build.py",work/"gen/cad")
    for n in ("cad","parts.json","delta.json"):
        (x/n).rename(work/("base-"+n))
        (work/"gen"/n).rename(x/n)
    run("bash","tools/native.sh",work/"board")
    for n in ("checks/pins.json","checks/pin-map.csv","checks/all-erc.json","checks/drc.txt","checks/drc10.txt"):
        check(digest(x/n)==digest(B/n),n)
    for p in [x/"checks/native.xml",x/"cad/GR86_Rev1.kicad_pcb",x/"parts.json",x/"cad/Power_5V.kicad_sch"]:
        data=p.read_text()
        check(mpn in data and CONTROL not in data and "C6089378" not in data,p)
    print("native and variant files ready",flush=True)
    verify(x,work,mpn)


def verify(x,work,mpn):
    def run(*args):
        subprocess.run(args,cwd=x,check=True)
    run("python3","-B","tools/sourcing.py")
    run(os.environ["CAM"],"-B","tools/distribution.py",work/"board")
    run(os.environ["CAM"],"-B","-c",'''import sys
from pathlib import Path
sys.path.insert(0,"tools")
from power import prepare,OPTIONS
p=Path(sys.argv[1])
prepare(p)
import split_pair as m
from heat121 import inductance
assert m.parts["MPN"]==sys.argv[3] and inductance==m.parts["L121"]==float(OPTIONS.split(",")[-1])*1e-6
assert not m.judge.__code__.co_consts.count(14)
print("trial native contract",m.parts["MPN"],inductance,OPTIONS)''',work/"model",work/"board",mpn)
    readback(x,work,mpn)


def readback(x,work,mpn):
    a=json.loads((x/"parts.json").read_text())
    b=json.loads((B/"parts.json").read_text())
    for product in (a,b):
        check({r for r,v in product.items() if "MPN" not in v}=={"TP1001","R1006","TP1301"}
              and product["R1006"]["dnp"],"missing MPN")
    check(a.keys()==b.keys() and {r for r in a if a[r].get("MPN")!=b[r].get("MPN")}=={"L121"},
          "unexpected substitutions")
    loads=read(x/"checks/power/load.csv")
    check(len(loads)==1728 and not any(float(r["charging_uF"]) and float(r["card_mA"])
            and r["permitted_sequence"]=="True" for r in loads),"charge/write overlap")
    result=dict(status="SCRATCH HOLD, no film or production release",part=a["L121"],
                native={f:digest(x/f) for f in ("parts.json","cad/GR86_Rev1.kicad_pcb","checks/native.xml",
                   "checks/pins.json","checks/drc.txt","checks/drc10.txt","checks/all-erc.json",
                   "checks/power/load.csv","checks/power/derating.csv")},
                dc_rows=len(loads),accepted_dc_states=sum(r["permitted_sequence"]=="True" for r in loads),
                adverse_dc_rows=sum(r["electrical_screen"]=="False" for r in loads),variants={})
    for tag,name in (("preferred","assembly"),("contingency","assembly/fallback")):
        for f in ("manual.csv","owner.csv","CPL.csv","SMT.csv","contact-landmarks.csv"):
            check(digest(x/name/f)==digest(B/name/f),f)
        bill=read(x/name/"BOM.csv")
        pos,=[r for r in bill if r["Designator"]=="L121"]
        check(pos["MPN"]==mpn and not pos["LCSC Part #"],"trial stock leak")
        path=x/"sourcing"/tag
        for plan in ("A","B","pool"):
            r,=[r for r in read(path/(plan+"-request-HOLD.csv")) if r["refs"]=="L121"]
            check(r["mpn"]==mpn and not r["lcsc"] and not r["unit_usd"] and not r["allocation_id"]
                  and int(r["required"])==(50 if plan=="pool" else 25),"plan")
        item,=[r for r in read(path/"schedule-HOLD.csv") if r["refs"]=="L121"]
        check(not item["stock"] and not item["pool_display_usd"] and item["check_first"]=="global","stock")
        result["variants"][tag]=dict(bom_sha256=digest(x/name/"BOM.csv"),line=pos,
            schedule_sha256=digest(path/"schedule-HOLD.csv"),check_first=item["check_first"],
            cost_sha256=digest(path/"economics-HOLD.csv"),net=[25,25,50],quote=None,allocation=None)
    (HERE/"power"/(mpn+"-cad-HOLD.json")).write_text(json.dumps(result,indent=2,sort_keys=True)+"\n")


if __name__=="__main__":
    main()
