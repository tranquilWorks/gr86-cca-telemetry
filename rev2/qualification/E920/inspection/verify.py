"""Run E9.20 synthetic inspection in scratch. Never open live station records."""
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
    "../E919/inspection/inspection-HOLD.sha256":"a4ce6fda1a6ad569abdcecd78bc6cf65bbf08b7fab0d374ae9e8c8eea401ccc9",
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
    "operator/product.py":["PASS native board, netlist","FACTORY 409 OWNER U401 only"],
    "tools/product_test.py":["PASS 215 stale","PASS 108 stale factory tables","PASS stale logger bundle, swapped applications","PASS guarded electrical equalities"],
    "tools/receipt_test.py":["PASS unedited 54cac7d custody replay","REFUSED signed A -> B -> A.","PASS signed A -> B -> C",
                             "REFUSED archive invalid UTC timestamp","REFUSED archive future UTC timestamp",
                             "REFUSED archive sequence clock order or UTC day","REFUSED archive stale or swapped preflight",
                             "REFUSED archive missing station ownership history","REFUSED archive orphaned station pack",
                             "REFUSED archive orphaned station history","PASS intact archive and read-only index controls",
                             "REFUSED archive detached station history","REFUSED archive unexpected station observation",
                             "REFUSED archive first observation changed","REFUSED archive station event history mismatch",
                             "REFUSED archive unclassified station record","REFUSED archive invalid station phase",
                             "REFUSED changed independent first observation before logger",
                             "REFUSED changed independent first observation before display",
                             "REFUSED changed independent first observation before pack",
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
    "inspection/charge_trial.py":["PASS 4500 C407 windows","PASS 324 C406 current boundaries",
                                  "PASS 2500 C406 fall traces","PASS retained zero and local under-reporting refused"],
    "inspection/interlock_trial.py":["PASS 24 isolation profiles and 12 actual phase records",
                                      "PASS 199 independent interlock refusals"],
    "inspection/clock_trial.py":["PASS 256 compressed versus rational edge trials",
                                "PASS 23580-cycle conversion","PASS 92 independent TPS57112C refusals"],
    "tools/bench.py integrated":["PASS cold and restored startup including 7085 ms rejection",
                                 "PASS unchanged failed evidence blocked","PASS rejected legacy 25 ms access",
                                 "SD PG loss despite healthy sync | REJECT | SD PG invalidation",
                                 "SD missing invalidation counters | REJECT",
                                 "SD unobserved contact | REJECT",
                                 "SD compiled abandoned queue | REJECT | SD abandoned before remount",
                                 "SD abandoned on clean boot | REJECT | SD abandoned before remount",
                                 "SD written above captured | REJECT | SD impossible record counts",
                                 "SD impossible backlog | REJECT | SD UART queue",
                                 "SD 19 ms opening during retry detect | REVIEW | manual only",
                                 "SD forged fast retry after bounce | REJECT | SD retry counters",
                                 "U151 absent | REJECT | U151 capture identity",
                                 "U151 prebias edge | REVIEW | manual only",
                                 "U151 prebias over | REJECT | U151 enable or prebias",
                                 "U151 L151 valley | REJECT | U151 L151 current",
                                 "U151 L151 peak | REJECT | U151 L151 current",
                                 "U151 quarter late | REJECT | U151 foldback too late",
                                 "U151 half late | REJECT | U151 foldback too late",
                                 "U151 feedback order | REJECT | U151 foldback threshold order",
                                 "U151 last PH boundary | REVIEW | manual only",
                                 "U151 last PH drift | REJECT | U151 PH modulation",
                                 "U151 last PH missed | REJECT | U151 late foldback",
                                 "U151 PH duration | REJECT | U151 PH transient duration",
                                 "U151 before gate | REJECT | U151 enable order",
                                 "U151 startup Y | REJECT | U151 supply",
                                 "U151 PG high | REJECT | U151 PG qualification",
                                 "U151 SS reset edge | REVIEW | manual only",
                                 "U151 SS reset full | REJECT | U151 soft start reset",
                                 "U151 SS fast | REJECT | U151 soft start current",
                                 "U151 SS crossover fast | REJECT | U151 soft start crossover current",
                                 "U151 SS crossover slow | REJECT | U151 soft start crossover current",
                                 "U151 SS onset | REJECT | U151 impossible soft start onset",
                                 "U151 boot inconsistent | REJECT | U151 inconsistent bootstrap extrema",
                                 "U151 PH loading | REJECT | U151 probe loading",
                                 "U151 truncated | REJECT | U151 clock coverage",
                                 "U1402 DC limit | REVIEW | manual only",
                                 "U1402 DC | REJECT | U1402 source supply",
                                 "U1402 VDD | REJECT | U1402 local supply",
                                 "U1402 threshold | REJECT | U1402 local supply",
                                 "U1402 VDD limit | REVIEW | manual only",
                                 "SD J801 beyond close | REJECT | VDD coverage",
                                 "SD J801 preworker discharge | REJECT | J801 discharge",
                                 "U1402 early limit | REVIEW | manual only",
                                 "U1402 late limit | REVIEW | manual only",
                                 "U1402 early | REJECT | U1402 early excitation",
                                 "U1402 late | REJECT | U1402 late excitation",
                                 "U1402 omitted | REJECT | U1402 capture identity",
                                 "U1402 prebias | REJECT | U1402 enable level",
                                 "U1402 chatter | REJECT | U1402 chatter",
                                 "U1402 TP505 | REJECT | U1402 TP505 envelope",
                                 "SD J801 former 333 kHz fixture | REJECT | selector average",
                                 "SD J801 short one edge | REJECT | selector period",
                                 "SD J801 fitted pulse reserve | REVIEW | manual only",
                                 "SD J801 guarded pulse error | REVIEW | manual only",
                                 "SD J801 large pulse error | REJECT | selector period",
                                 "SD J801 missing waveform | REJECT | access coverage",
                                 "SD J801 short ramp | REJECT | ramp duration",
                                 "SD J801 slow ramp | REJECT | ramp duration",
                                 "SD J801 exact stable dwell | REVIEW | manual only",
                                 "SD J801 73 startup periods | REJECT | clock periods",
                                 "SD J801 CMD52 before CMD0 | REJECT | initial CMD0",
                                 "SD J801 command after mount | REJECT | command order",
                                 "SD missing active generation | REJECT | SD UART SD session",
                                 "SD invented active generation | REJECT | SD session generation",
                                 "SD stale session sync | REJECT | SD session sync",
                                 "SD missing active session | REJECT | inactive or no durable",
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
                               "REFUSED power_cuts U1402 late shutdown","REFUSED power_cuts U1402 converter stop",
                               "REFUSED power_cuts U1402 converter discharge shunt","REFUSED power_cuts U1402 converter overlap",
                               "REFUSED power_cuts U1402 converter rebound",
                               "REFUSED power_cuts U1402 false enable on shutdown",
                               "REFUSED power_cuts missing restart prebias", "REFUSED power_cuts premature restart prebias",
                               "REFUSED power_cuts restart prebias","REFUSED power_cuts interlock index identity","REFUSED power_cuts interlock misplaced acquisition",
                               "REFUSED power_cuts interlock unit or acquisition","REFUSED power_cuts interlock isolation deadline",
                               "REFUSED power_cuts interlock nonpositive rail slack","REFUSED power_cuts interlock trigger uncertainty",
                               "REFUSED power_cuts interlock logic dwell","REFUSED power_cuts interlock rail distortion",
                               "REFUSED power_cuts interlock comparator margins","REFUSED power_cuts interlock reference pole",
                               "REFUSED power_cuts interlock reference capacitance","REFUSED power_cuts interlock divider capacitance",
                               "REFUSED power_cuts interlock loaded input capacitance",
                               "REFUSED power_cuts interlock disable levels","REFUSED power_cuts interlock waveform digest",
                               "REFUSED power_cuts interlock short clock tail","REFUSED power_cuts interlock late socket clock",
                               "REFUSED retained C406 infeasible fall","PASS retained C406 fall inside manual review only",
                               "PASS retained C406 current equal manual review only","PASS retained C406 current inside manual review only",
                               "PASS 155 native binding, 5V, rail dwell, shutdown and GNSS refusals",
                               "REFUSED power_cuts late discharge","REFUSED power_cuts rail rebound",
                               "REFUSED power_peaks EN relative maximum","REFUSED retained GNSS charge interval",
                               "REFUSED reset_and_rail socket media peak","REFUSED reset_and_rail inclusive switch peak",
                               "REFUSED retained R412 calibration","REFUSED retained C407 excess decay",
                               "REFUSED retained inconsistent GNSS calibration","REFUSED retained U401 current with C406",
                               "REFUSED retained C409 charge consistency",
                               "REFUSED retained C409 installed capacitance","REFUSED retained C409 ESR",
                               "REFUSED retained C406 installed capacitance","REFUSED retained C407 ESR",
                               "REFUSED retained R413 installed resistance","REFUSED retained R414 installed resistance",
                               "REFUSED retained inconsistent GNSS characterization","REFUSED retained GNSS disable timing",
                               "REFUSED retained off-only GNSS channels","REFUSED retained GNSS leakage measurement",
                               "REFUSED retained U405 residual source","REFUSED retained GNSS disabled sinks",
                               "REFUSED first U405 residual source","REFUSED first GNSS disabled sinks",
                               "REFUSED first R413 recharge or unresolved current",
                               "REFUSED retained C406 discharge bound","REFUSED retained R412 current envelope",
                               "REFUSED retained C407 recharge","REFUSED retained input still present",
                               "REFUSED retained trace gap","REFUSED first charger enable during outage",
                               "REFUSED retained charger enable during outage","REFUSED retained inconsistent R412 drop",
                               "REFUSED retained R413 recharge or unresolved current","REFUSED retained charger input during outage",
                               "REFUSED power_cuts EN absolute minimum","REFUSED power_peaks EN absolute minimum",
                               "REFUSED power_cuts late SD discharge","REFUSED reset_and_rail missing guarded rail dwell",
                               "REFUSED configuration stale native design_sha256",
                               "255 refusals, automatic release False"],
    "tools/bench.py routine-check":["35 prewrite, raw, station custody and shutdown refusals",
                                    "13 routine BLE","PASS temporary signed representative"],
    "tools/bench.py challenge":["SD physical off governs 149999 us discharge | REJECT",
                                "SD J801 retry VDD through off -20 us | REVIEW | manual only",
                                "SD J801 retry VDD through off -19 us | REJECT | SD J801 overlapping discharge",
                                "SD J801 retry VDD through off +5000 us | REJECT | SD J801 impossible shutdown",
                                "SD contact [990000,1022019) us | REJECT | SD unverified removal",
                                "SD contact [990000,1022020) us | REVIEW | manual only"],
    "tools/gate_test.py":["PASS both target commands","9 archive members",
                          "PASS logger partial nonblank held","PASS display partial nonblank held",
                          "PASS erased short logger reacquisition requires signed disposition",
                          "PASS logger simultaneous claims one valid result, three refused",
                          "PASS display interrupted preflight pending hold retained",
                          "PASS 107 specific refusals"],
    "tools/bench.py setup":["PASS external traveler entry","Compiled clock fixture us",
                            "PASS U401-only E9.20 native population 409 factory",
                            "PASS refused historical 365, 366, 367, 376 and provisional 388, 389, 390, 396, 397, 398, 399, 400, 401, 404, 405, 408 and 410 controls and all 46 stale native bindings"],
    "images/verify.py":["PASS GR1 source ID","PASS logger 8 MiB expected readback",
                        "PASS display 16 MiB expected readback","Verified two targets and 40 negative cases"],
    "../E917/tools/bench.py setup":["PASS U401-only E9.13 control population","Compiled clock fixture us"],
}


def require(ok,why):
    if not ok:
        raise ValueError(why)


def digest(p):
    return sha256(p.read_bytes()).hexdigest()


def source_hashes():
    tracked=[p for d in (HERE,E/"operator",E/"images",E/"recorder",E/"factory",Q) for p in d.iterdir()
             if p.is_file() and p!=SUM and not p.name.endswith(".pyc")]
    tracked.extend(E/"firmware-source/firmware/rev1"/path for path in
                   ("tests/test_storage_worker.py","tests/test_heartbeat.py","protocol/rev1_codec.py",
                    "tools/read_session.py","tools/read_can_log.py"))
    tracked.append(E/"tools/recheck_station.sh")
    tracked.extend(E/"tools"/(name+".py") for name in
                   ("bench","clock_stage","sd_forms","sd_timing","dry_unit","forms","gap_test","gate_test","sequence_test","native_stage","receipt_test","product_test"))
    return "".join(f"{digest(p)}  {p.relative_to(E)}\n" for p in sorted(tracked))


def guard(record=False):
    require(__debug__,"disable optimization")
    for path,sha in CONTROL.items():
        require(digest(E/path)==sha,("wrong frozen input",path))
    sys.path.insert(0,str(E/"tools"))
    import bench
    with tempfile.TemporaryDirectory() as tmp:
        p=bench.scope["stage"](Path(tmp)/"E920")
        for name in ("ITP.md","ATP.md","CAPTURES.md","ROUTINE.md","README.md","record.csv","run-template.json"):
            require((p/name).read_bytes()==(Q/name).read_bytes(),("stale form",name))
    rows=list(csv.DictReader((Q/"record.csv").open()))
    require(len(rows)==16 and all(r["result"]=="BLOCKED" and not r["measured"]
                                  and not r["sign_date"] for r in rows),"physical disposition changed")
    doc=json.loads((Q/"run-template.json").read_bytes())
    import product
    fields=product.run_fields()
    require(all(doc[k]==v for k,v in fields.items()) and fields["factory_qty"]=="409","candidate identity")
    require({"rail_settle_ms","source_dc_min_V","u202_lower_V"}<=doc["measured_bounds"].keys() and
            "reset_and_rail" in doc["artifacts"],"native rail channels")
    import rails
    capture=(Q/"CAPTURES.md").read_text()
    import sensor
    require(",".join(rails.TRACE) in capture and ",".join(sensor.DROP+sensor.LOW+sensor.STOP) in capture and
            all(label in capture for label in ("switch_total_upper_mA","switch_media_upper_mA","en_lower_V",
                "vin_upper_V","r413_error_uA","r412_error_mV","1800.025 s","156 nF","110 ms","SD invalidations",
                "SD session generation=N first_data_sync_us=T","bus.socket","74 complete clocks",
                "interlock_index","bus.regulator","fb_300_ns","fb_550_ns","fb_85_ns","fb_err_ns","valley_ua","peak_ua","current_err_ua","en_prebias_max_V","en_prebias_error_V","ss_600_ns","boot_abs_min","ph_stop_ns","overlap_err_ns","buck_en_peak_uv","source_dc_min","pin_rising","320 kHz at both setup and CMD0","bus.excitation","core_hi_ns","node_upper_fF",
                "20 ms of uninterrupted","cmd_index","off_max_mv")),
            "incomplete electrical capture contract")
    itp=(Q/"ITP.md").read_text()
    require(all(label in itp for label in ("R128 39 mΩ","WSL1206R0390FEA","38.61–39.39 mΩ",
            "R1007–R1010 CRCW040256R0FKED","R131 and R136 47 mΩ","R176 33 mΩ","R177 33 mΩ","R175 232 kΩ","R165 and R184 each CRM2512-FX-4R70ELF","R174 400 kΩ","3V3_SERIES","L121 is 22 µH","R126 2.00 kΩ","C139 39 pF","R808 22 kΩ","U1402","R1405","R1406","TPS57112CQRTERQ1","R166 680 Ω","R155 and R157 12.7 kΩ","7–8 and 12–13","R810 7.50 kΩ","R812 100 kΩ","R185 10 kΩ","R819 10 kΩ","R820 10 kΩ","R821 14.3 Ω","C811 16 pF","R811 4.53 kΩ","C2075111","71 revised passive lands","R816 40.2 kΩ","PLTU0805U1003LST5","RN73H1JTTD3322A05","C2404500","R134 2.87 kΩ","R135 20 MΩ RTT032005FTP","R125 19.1 kΩ","R133 33.2 kΩ","C134 5.1 nF","C135 150 pF","D1111 band faces −X","R183 19.1 kΩ C861184","C810 470 pF","D122 BZT52H-A24-QX C7507867 marking GJ","C1331247","C17345338","C3907937","C141 2.2 nF","R814 33.2 kΩ","R818 22 kΩ",
            "rear SMT first","one front reflow for U201","MSL 3","J401 against the approved 100–120 µm",
            "≤250 °C peak","C407 secondary installation only after both reflows","105 °C maximum",
            "seven Micro-Fit headers with 42 contacts","C175 22 µF","U802 through U805")),"incomplete assembly contract")
    atp=(Q/"ATP.md").read_text()
    require("all three U151 inputs" in atp and "232 kΩ R175" in atp and "U151 at 580–1075 kHz" in atp and
            "570–1090 kHz" in atp and "±1%" in atp and "U1402" in atp,"incomplete logic converter limits")
    require(all(t in atp for t in ("both orientations at both ends","L1, L4 and L6","A04 waveform matrix",
                                   "INT, SCK, MOSI, CS and MISO","3.60 V screen")) and
            all(t in capture for t in ("A04 interface qualification","15 Ω host","direct host or hub",
                "R1009.2 → .1","R1002.1 → .2","R1010.1 → .2","R1008.1 → .2","R1007.1 → .2",
                "min(3.60 V, VDD+0.30 V)","≥19.9 MHz","3.98–4.02 MHz","≥20 ns","≤100 ns",
                "SDI setup and hold each ≥5 ns","SDO valid ≤20 ns","CS lead ≥0.5T","no contention through 2T",
                "≥990 ns","81–99 Ω")),"incomplete A04 interface limits")
    for row in rows:
        for key in ("board_sha","logger_sha","display_sha","parts","stencil","reference_sha","factory_qty","owner_refs","design_sha256"):
            require(row[key]==fields[key],("wrong row binding",row["test_id"],key))
        table=(Q/("ITP.md" if row["test_id"].startswith("I") else "ATP.md")).read_text()
        require("| {test_id} | {step} | {acceptance} |".format(**row) in table,("stale instructions",row["test_id"]))
    for file in Q.iterdir():
        if file.is_file():
            require(not re.search(r"R155 and R156 check 4\.70|both U151 inputs|any ganged pads|U156|LTC6990|U151.7 SYNC|R125 18.7|R175 25.5|R175 400 kΩ|400 kΩ R175|R133 178 kΩ|R134 11 kΩ|C134 4.7 nF|C0603C512F5GACTU|BZT52H-C24-QX|C810 150 pF|C135 220 pF|U151 at 400–600 kHz|C170 330|R808 14\.7 kΩ|C206|R158|150 µV|FMR0|U153|U122|reset_and_bulk|charge_upper_mA|c206_|WSL1206R0200FEA|18 to 23 mΩ|separate 33 mΩ|68 pF across R123|18 µH|≥90 ms",file.read_text()),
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
    for key in ("PYTHONUNBUFFERED","PYTHONOPTIMIZE","GR86_I05_CUSTODY","GR86_A08_RAW"):
        env.pop(key,None)
    p=subprocess.run([sys.executable,"-B",*command.split()],cwd=E,env=env,
                     stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True,timeout=1200)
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
    commands=list(JOBS)[:6] if args.quick else list(JOBS)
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
