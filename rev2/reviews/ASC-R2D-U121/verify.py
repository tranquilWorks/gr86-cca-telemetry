"""Verify the published trial evidence and retain the known failures as release blockers."""
import csv
import hashlib
from io import TextIOWrapper
import json
from pathlib import Path
from zipfile import ZipFile

HERE=Path(__file__).resolve().parent

def read(path):
    with path.open(newline="") as stream:
        return list(csv.DictReader(stream))

def require(condition,message):
    if not condition:
        raise ValueError(message)

def main():
    for line in (HERE/"SHA256SUMS").read_text().splitlines():
        expected,name=line.split("  ",1)
        require(hashlib.sha256((HERE/name).read_bytes()).hexdigest()==expected,name)
    old=read(HERE/"baseline/frequency.csv")
    require(len(old)==256 and sum(float(r["steady_rate_Hz"])>1e6 for r in old)==128,"Baseline row set")
    count={"main":(4512,16),"uvlo":(2048,0),"timing":(256,0)}
    with ZipFile(HERE/"evidence/operating-results.zip") as z:
        require(z.testzip() is None,"Damaged case archive")
        for suite,(expected_good,expected_bad) in count.items():
            with z.open(suite+".csv") as raw:
                rows=list(csv.DictReader(TextIOWrapper(raw)))
            require([int(r["line"]) for r in rows]==list(range(2,2+expected_good+expected_bad)),suite+" row identifiers")
            good=bad=0
            for r in rows:
                passed=(4.9<=float(r["low"])<=float(r["high"])<=5.1 and float(r["stpeak"])<=5.1
                        and float(r["peak"])<3.7 and float(r["min_shunt_mA"])>=.120
                        and int(r["starts"])==1 and int(r["resets"])==0 and float(r["settled_Hz"])<=1e6
                        and 50<float(r["regulated_ton_min_ns"])<=float(r["regulated_ton_max_ns"])<=1000
                        and float(r["min_off_slack_ns"])>=-.0001)
                require(passed==(r["passed"]=="true")== (r["bank"]!="hard_connected"),f"{suite} line {r['line']}")
                good+=int(passed)
                bad+=int(not passed)
            require((good,bad)==(expected_good,expected_bad),suite+" result counts")
    sag=read(HERE/"evidence/brownout.csv")
    regulated=[r for r in sag if float(r["hold_Vmin"])>=4.90 and float(r["hold_Vmax"])<=5.10]
    require(len(sag)==288 and any(float(r["floor_V"])==7.5 and float(r["hold_ton_max_ns"])>1050
                                   for r in regulated),"Missing regulated brownout failure")
    require(any(float(r["settled_Hz"])>1e6 for r in read(HERE/"evidence/high-line-convergence.csv")),
            "Missing held high-line sensitivity")
    native=json.loads((HERE/"evidence/native-identity.json").read_text())
    require(len(native["changed_files"])==6 and native["identical_files"]==202,"Unexpected CAD delta")
    with ZipFile(HERE/"editable-PWR-E3.zip") as z:
        require(z.testzip() is None and len(z.namelist())==208,"Editable project")
    require(all(r["disposition"]=="UNTESTED" for r in read(HERE/"first-article.csv")),"Physical result was filled")
    print("E2 regression confirmed, 6,816 accepted E3 cases, 16 fault controls, release HOLD confirmed.")

if __name__=="__main__":
    main()
