"""Run E9.17 synthetic inspection in scratch. Never open live station records."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import csv
from hashlib import sha256
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
from urllib.parse import unquote

HERE=Path(__file__).resolve().parent
E=HERE.parent
Q=E/"bench/first-article"
LOG=HERE/"replay-HOLD.txt"
SUM=HERE/"inspection-HOLD.sha256"
CONTROL={
    "../E9/desktop/reconstruct.py":"a318fe362da861ecabe35bb3e2a628492526309880f44c957bdb0d754e2d4262",
    "../E9/desktop/trip.py":"082b91b5ec8b69ad1d7a83d15651ef070564ed81dfa226d68a1c7cc68f38edcb",
    "../E9/desktop/clock_path.py":"27c20dae3d82477ae29bf5c098d6320d88fc7cc76942086f6c4499c49832b248",
    "../E9/firmware-source/firmware/rev1/tools/read_session.py":"ed91d9173cb036d45f6faf5f33ccb7f9070988ac7589349f18d2133c7e65b364",
    "../E916/checks/synthetic-gap-HOLD.json":"0ca1cc1e38f8f5bc3c156cbda230567e104f32b93a96a8e10f7b17619d27773d",
}
JOBS={
    "operator/evidence.py test":["PASS unfilled forms"],
    "tools/gap_test.py":["REFUSED standalone outage too late for restored boot",
                         "REFUSED archive outage too late for restored boot",
                         "PASS calibrated archive reapplied bounds",
                         "PASS unanchored remount rejected","UTC witness 9000000 +/- 700 us"],
    "tools/bench.py integrated":["PASS cold and restored startup including 7085 ms rejection",
                                 "PASS unchanged failed evidence blocked",
                                 "PASS scratch manifest, no automatic approval"],
    "tools/bench.py sequence":["REFUSED archive CLI outage too late for restored boot",
                               "REFUSED archive CLI prior boot records overlap outage or reset",
                               "REFUSED archive CLI session exceeds powered reset window",
                               "REFUSED gap_proof outage too late for restored boot",
                               "REFUSED gap_proof no shared UTC alignment",
                               "REFUSED gap_proof session exceeds powered reset window",
                               "REFUSED gap_proof prior boot records overlap outage or reset",
                               "REVIEW ONLY last guarded B record","REVIEW ONLY delayed GNSS lock",
                               "REFUSED provision unregistered provision archive",
                               "100 refusals, automatic release False"],
    "tools/bench.py routine-check":["35 prewrite, raw, station custody and shutdown refusals",
                                    "11 routine BLE","PASS temporary signed representative"],
    "tools/bench.py challenge":["SD physical off governs 149999 us discharge | REJECT",
                                "SD contact [900000,905020) us | REVIEW"],
    "tools/gate_test.py":["PASS both target commands","9 archive members",
                          "PASS logger partial nonblank held","PASS display partial nonblank held",
                          "PASS erased short logger reacquisition requires signed disposition",
                          "PASS logger simultaneous claims one valid result, three refused",
                          "PASS display interrupted preflight pending hold retained",
                          "PASS 107 specific refusals"],
    "tools/bench.py setup":["PASS external traveler entry","Compiled clock fixture us"],
}


def require(ok,why):
    if not ok:
        raise ValueError(why)


def digest(p):
    return sha256(p.read_bytes()).hexdigest()


def source_hashes():
    tracked=[p for d in (HERE,E/"operator",Q) for p in d.iterdir()
             if p.is_file() and p!=SUM and not p.name.endswith(".pyc")]
    tracked.extend(E/"tools"/(name+".py") for name in
                   ("bench","dry_unit","gap_test","gate_test","sequence_test"))
    return "".join(f"{digest(p)}  {p.relative_to(E)}\n" for p in sorted(tracked))


def guard():
    require(__debug__,"disable optimization")
    for path,sha in CONTROL.items():
        require(digest(E/path)==sha,("wrong frozen input",path))
    sys.path.insert(0,str(E/"tools"))
    import bench
    with tempfile.TemporaryDirectory() as tmp:
        p=bench.scope["stage"](Path(tmp)/"E917")
        for name in ("ITP.md","ATP.md","CAPTURES.md","ROUTINE.md","README.md","record.csv","run-template.json"):
            require((p/name).read_bytes()==(Q/name).read_bytes(),("stale form",name))
    rows=list(csv.DictReader((Q/"record.csv").open()))
    require(len(rows)==16 and all(r["result"]=="BLOCKED" and not r["measured"]
                                  and not r["sign_date"] for r in rows),"physical disposition changed")
    doc=json.loads((Q/"run-template.json").read_bytes())
    require(doc["inspection"]=="E9.17" and doc["logger_board"]=="B3-E9.13"
            and doc["board_sha"]==digest(E.parent/"E913/cad/GR86_Rev1.kicad_pcb"),"control identity")
    for file in [*HERE.glob("*.md"),*(E/"operator").glob("*.md"),*Q.glob("*.md")]:
        for link in re.findall(r"\]\(([^)\n]+)\)",file.read_text()):
            if link.startswith("https://"):
                continue
            ref,_,anchor=unquote(link).partition("#")
            dest=(file.parent/ref).resolve() if ref else file
            require(dest.is_relative_to(E.parents[2]) and dest.exists(),(file.name,link))
            if anchor and dest.suffix==".md":
                titles=re.findall(r"^#+\s+(.+)$",dest.read_text(),re.M)
                require(anchor in [re.sub(r"[^\w -]","",s.lower()).replace(" ","-") for s in titles],
                        (file.name,link))
    print("PASS regenerated forms, control pins, local links and 16 blocked physical dispositions",flush=True)


def run(command):
    env={**os.environ,"PYTHONDONTWRITEBYTECODE":"1","OMP_NUM_THREADS":"1","OPENBLAS_NUM_THREADS":"1"}
    # Keep parent/child output ordering identical to a clean buffered CLI.
    for key in ("PYTHONUNBUFFERED","PYTHONOPTIMIZE","GR86_I05_CUSTODY"):
        env.pop(key,None)
    p=subprocess.run([sys.executable,"-B",*command.split()],cwd=E,env=env,
                     stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True,timeout=600)
    require(p.returncode==0 and "Traceback" not in p.stdout,(command,p.returncode,p.stdout[-1400:]))
    for marker in JOBS[command]:
        require(marker in p.stdout,(command,marker))
    print("PASS",command,flush=True)
    return "$ python3 -B "+command+"\n"+p.stdout+"exit=0\n"


def normalized(s):
    # Repacked disposable ZIP and nonce dates change the history IDs.
    return re.sub(r"^Full parent and child SHA256 [0-9a-f]{64} [0-9a-f]{64}$",
                  "Full parent and child SHA256 [fresh synthetic IDs]",s,flags=re.M)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    group=parser.add_mutually_exclusive_group()
    group.add_argument("--quick",action="store_true",help="replay fast checks and verify the sealed full transcript")
    group.add_argument("--record",action="store_true",help="refresh the synthetic transcript after all tests pass")
    args=parser.parse_args()
    guard()
    if not args.record:
        require(SUM.read_text()==source_hashes(),"changed inspection sources or evidence")
    before=source_hashes()
    commands=list(JOBS)[:2] if args.quick else list(JOBS)
    with ThreadPoolExecutor(max_workers=4) as pool:
        replay="".join(pool.map(run,commands))
    require(before==source_hashes(),"inspection inputs changed during verification")
    if args.record:
        LOG.write_text(replay)
        SUM.write_text(source_hashes())
    else:
        saved=LOG.read_text()
        require(normalized(saved).startswith(normalized(replay)) if args.quick else
                normalized(saved)==normalized(replay),"different inspection transcript")
        require(saved.count("\nexit=0\n")==len(JOBS),"incomplete inspection transcript")
        for command,markers in JOBS.items():
            require("$ python3 -B "+command+"\n" in saved and all(k in saved for k in markers),
                    ("missing evidence",command))
    print("PASS",len(commands),"offline command replays. HOLD both lots. No automatic release.")


if __name__=="__main__":
    main()
