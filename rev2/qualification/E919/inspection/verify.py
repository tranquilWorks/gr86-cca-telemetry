"""Run E9.19 synthetic inspection in scratch. Never open live station records."""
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
    "../E918/inspection/inspection-HOLD.sha256":"72926b434a11314e571db9f1d0d8c2263678349065c8bee04e45cc5db7d271cd",
    "../E917/inspection/inspection-HOLD.sha256":"235384a18b3ccf95cd65f023361eab9b3cd3cd3e5eaf1f0e62cd5260b558561a",
    "../E917/tools/bench.py":"1d351a148a6fd36f48b7865c5adf86987b6c5078885f34641f1451b18d9ffa9e",
    "../E9/desktop/reconstruct.py":"a318fe362da861ecabe35bb3e2a628492526309880f44c957bdb0d754e2d4262",
    "../E9/desktop/trip.py":"082b91b5ec8b69ad1d7a83d15651ef070564ed81dfa226d68a1c7cc68f38edcb",
    "../E9/desktop/clock_path.py":"27c20dae3d82477ae29bf5c098d6320d88fc7cc76942086f6c4499c49832b248",
    "../E9/firmware-source/firmware/rev1/tools/read_session.py":"ed91d9173cb036d45f6faf5f33ccb7f9070988ac7589349f18d2133c7e65b364",
    "../E916/checks/synthetic-gap-HOLD.json":"0ca1cc1e38f8f5bc3c156cbda230567e104f32b93a96a8e10f7b17619d27773d",
}
JOBS={
    "operator/product.py":["PASS native board, netlist","FACTORY 367 OWNER U401 only"],
    "tools/product_test.py":["PASS 25 stale","PASS stale logger bundle, swapped applications","PASS guarded electrical equalities"],
    "tools/receipt_test.py":["PASS unedited 54cac7d custody replay","REFUSED signed A -> B -> A.","PASS signed A -> B -> C",
                             "REFUSED interrupted admission receipt","REFUSED retained duplicate on archive replay",
                             "REFUSED pre-upgrade duplicate before logger claim",
                             "REFUSED pre-upgrade duplicate before display claim",
                             "REFUSED pre-upgrade duplicate before pack archive",
                             "REFUSED exact 4633528 signed mixed read","REFUSED incomplete owner index","REFUSED orphaned station records",
                             "REFUSED unexpected in-folder alias",
                             "REFUSED new unclassified evidence","REFUSED signed exception empty","PASS full retained I04 history"],
    "operator/evidence.py test":["PASS unfilled forms"],
    "tools/gap_test.py":["REFUSED standalone outage too late for restored boot",
                         "REFUSED archive outage too late for restored boot",
                         "PASS calibrated archive reapplied bounds",
                         "PASS unanchored remount rejected","UTC witness 9000000 +/- 700 us"],
    "tools/bench.py integrated":["PASS cold and restored startup including 7085 ms rejection",
                                 "PASS unchanged failed evidence blocked","PASS rejected legacy 25 ms access",
                                 "SD PG loss despite healthy sync | REJECT | SD PG invalidation",
                                 "SD missing invalidation counters | REJECT",
                                 "SD unobserved contact | REJECT",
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
                               "PASS 73 native binding, 5V, rail dwell, shutdown and GNSS refusals",
                               "REFUSED power_cuts late discharge","REFUSED power_cuts rail rebound",
                               "REFUSED power_peaks EN relative maximum","REFUSED retained GNSS charge interval",
                               "REFUSED reset_and_rail socket media peak","REFUSED reset_and_rail inclusive switch peak",
                               "REFUSED retained C407 recharge","REFUSED retained input still present",
                               "REFUSED retained trace gap","REFUSED first charger enable during outage",
                               "REFUSED retained charger enable during outage","REFUSED retained inconsistent R412 drop",
                               "REFUSED retained R413 recharge or unresolved current","REFUSED retained charger input during outage",
                               "REFUSED power_cuts EN absolute minimum","REFUSED power_peaks EN absolute minimum",
                               "REFUSED power_cuts late SD discharge","REFUSED reset_and_rail missing guarded rail dwell",
                               "REFUSED configuration stale native design_sha256",
                               "173 refusals, automatic release False"],
    "tools/bench.py routine-check":["35 prewrite, raw, station custody and shutdown refusals",
                                    "13 routine BLE","PASS temporary signed representative"],
    "tools/bench.py challenge":["SD physical off governs 149999 us discharge | REJECT",
                                "SD contact [970000,975020) us | REVIEW"],
    "tools/gate_test.py":["PASS both target commands","9 archive members",
                          "PASS logger partial nonblank held","PASS display partial nonblank held",
                          "PASS erased short logger reacquisition requires signed disposition",
                          "PASS logger simultaneous claims one valid result, three refused",
                          "PASS display interrupted preflight pending hold retained",
                          "PASS 107 specific refusals"],
    "tools/bench.py setup":["PASS external traveler entry","Compiled clock fixture us",
                            "PASS U401-only E9.19 native population 367 factory",
                            "PASS refused historical 365, 366 and 376 controls"],
    "images/verify.py":["PASS GR1 source ID","PASS logger 8 MiB expected readback",
                        "PASS display 16 MiB expected readback","Verified two targets and 37 negative cases"],
    "../E917/tools/bench.py setup":["PASS U401-only E9.13 control population","Compiled clock fixture us"],
}


def require(ok,why):
    if not ok:
        raise ValueError(why)


def digest(p):
    return sha256(p.read_bytes()).hexdigest()


def source_hashes():
    tracked=[p for d in (HERE,E/"operator",E/"images",Q) for p in d.iterdir()
             if p.is_file() and p!=SUM and not p.name.endswith(".pyc")]
    tracked.append(E/"firmware-source/firmware/rev1/tests/test_storage_worker.py")
    tracked.extend(E/"tools"/(name+".py") for name in
                   ("bench","clock_stage","dry_unit","forms","gap_test","gate_test","sequence_test","native_stage","receipt_test","product_test"))
    return "".join(f"{digest(p)}  {p.relative_to(E)}\n" for p in sorted(tracked))


def guard(record=False):
    require(__debug__,"disable optimization")
    for path,sha in CONTROL.items():
        require(digest(E/path)==sha,("wrong frozen input",path))
    sys.path.insert(0,str(E/"tools"))
    import bench
    with tempfile.TemporaryDirectory() as tmp:
        p=bench.scope["stage"](Path(tmp)/"E919")
        for name in ("ITP.md","ATP.md","CAPTURES.md","ROUTINE.md","README.md","record.csv","run-template.json"):
            require((p/name).read_bytes()==(Q/name).read_bytes(),("stale form",name))
    rows=list(csv.DictReader((Q/"record.csv").open()))
    require(len(rows)==16 and all(r["result"]=="BLOCKED" and not r["measured"]
                                  and not r["sign_date"] for r in rows),"physical disposition changed")
    doc=json.loads((Q/"run-template.json").read_bytes())
    import product
    fields=product.run_fields()
    require(all(doc[k]==v for k,v in fields.items()) and fields["factory_qty"]=="367","candidate identity")
    require({"rail_settle_ms","source_dc_min_V","u202_lower_V"}<=doc["measured_bounds"].keys() and
            "reset_and_rail" in doc["artifacts"],"native rail channels")
    import rails
    capture=(Q/"CAPTURES.md").read_text()
    require(",".join(rails.TRACE) in capture and
            all(label in capture for label in ("switch_total_upper_mA","switch_media_upper_mA","en_lower_V",
                "vin_upper_V","r413_error_uA","r412_error_mV","1800.025 s","90 ms","SD invalidations")),
            "incomplete electrical capture contract")
    for row in rows:
        for key in ("board_sha","logger_sha","display_sha","parts","stencil","reference_sha","factory_qty","owner_refs","design_sha256"):
            require(row[key]==fields[key],("wrong row binding",row["test_id"],key))
        table=(Q/("ITP.md" if row["test_id"].startswith("I") else "ATP.md")).read_text()
        require("| {test_id} | {step} | {acceptance} |".format(**row) in table,("stale instructions",row["test_id"]))
    for file in Q.iterdir():
        if file.is_file():
            require(not re.search(r"C206|R158|150 µV|FMR0|U153|U122|reset_and_bulk|charge_upper_mA|c206_",file.read_text()),
                    ("removed channel or part",file.name))
    for file in [*HERE.glob("*.md"),*(E/"operator").glob("*.md"),*(E/"images").glob("*.md"),*Q.glob("*.md")]:
        for link in re.findall(r"\]\(([^)\n]+)\)",file.read_text()):
            if link.startswith("https://"):
                continue
            ref,_,anchor=unquote(link).partition("#")
            dest=(file.parent/ref).resolve() if ref else file
            if record and dest in (LOG,SUM):
                continue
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
    guard(args.record)
    if not args.record:
        require(SUM.read_text()==source_hashes(),"changed inspection sources or evidence")
    before=source_hashes()
    commands=list(JOBS)[:5] if args.quick else list(JOBS)
    with ThreadPoolExecutor(max_workers=4) as pool:
        replay="".join(pool.map(run,commands))
    require(before==source_hashes(),"inspection inputs changed during verification")
    if args.record:
        LOG.write_text(replay)
        SUM.write_text(source_hashes())
        guard()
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
