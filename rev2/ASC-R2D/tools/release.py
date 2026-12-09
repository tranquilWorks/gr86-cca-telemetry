"""Evaluate issued artifacts, preserving separate regression, design and production verdicts."""
import argparse
from collections import Counter
import csv
import hashlib
import json
from pathlib import Path
import subprocess
import sys
from zipfile import ZipFile

ROOT=Path(__file__).resolve().parents[1]
def digest(data):return hashlib.sha256(data).hexdigest()
def read(name):return json.loads((ROOT/name).read_text())
def rows(name):
    with (ROOT/name).open() as f:return list(csv.DictReader(f))


def evaluate():
    checks={}
    verification="verification/"
    def result(name,condition):checks[name]=bool(condition)
    core=rows(verification+"core-corners.csv")
    summary=read(verification+"core-corners.json")
    normal=[r for r in core if float(r["step_A"])==.85 and r["bank_start"]!="hard_connected"]
    stress=[r for r in core if float(r["step_A"])==.99 and r["bank_start"]=="precharged"]
    def limits(table,lo,hi):
        return [min(float(r[lo]) for r in table),max(float(r[hi]) for r in table)]
    result("normal_core",len(core)==3300 and len(normal)>=3100 and len(stress)==96 and summary["passed"]==8
           and digest((ROOT/(verification+"core-corners.csv")).read_bytes())==summary["csv_sha256"]
           and all(float(r["min_V"])>=4.90 and float(r["max_V"])<=5.10 for r in normal))
    baseline=read(verification+"cases/r2c-core.json")
    result("prior_failures_detected",baseline["passed"]==3 and read(verification+"cases/r2d-core-15u-iteration.json")["normal_sensitivity_failures"]>0)
    sup=read(verification+"supervisor.json")
    result("supervisor",len(sup)==72 and all(r["rail_window_and_restart"] and r["normal_reset_low_s"]==0 for r in sup.values()))
    sim=rows(verification+"production-simulation.csv")
    result("switching_feedback_and_reset",len(sim)>=24 and all(r["datasheet_screen"]=="inside" for r in sim))
    passive=rows(verification+"excitation-step.csv")
    result("passive_excitation",len(passive)==72 and all(4.9<=float(r["connector_V"])<=5.1 for r in passive))
    ports=rows(verification+"sensor-ports.csv")
    result("four_port_dc",len(ports)==4 and all(4.9<=float(r["board_min_V"]) and float(r["board_max_V"])<=5.1 and 4.75<=float(r["remote_min_V"]) and float(r["remote_max_V"])<=5.25 for r in ports))
    window=read(verification+"display-window.json")
    result("display_thresholds",len(window["return_cases"])==18 and all(r["static_return_pass"] for r in window["return_cases"]) and min(v["hot_margin_A"] for v in window["fuses"].values())>0)
    recovery=rows(verification+"display-recovery.csv")
    result("display_timed_recovery",len(recovery)==72 and all(r["passed"]=="True" for r in recovery))
    cams=read(verification+"cases/r2d-cam.json");masks=read(verification+"cases/r2d-mask.json")
    with ZipFile(ROOT/"manufacturing/ENGINEERING-REVIEW-Factory-films.zip") as films:
        for report,key,tag in ((cams,"film_sha256","CAM"),(masks,"sha256","mask"),
                               *((read(verification+"returns-"+n+".json"),"film_sha256","return_"+n) for n in ("010","015"))):
            result("issued_films_"+tag,all(digest(films.read(member))==h for member,h in report[key].items()))
    result("cam_connectivity",sum(cams["records"].values())==1842 and cams["nets"]==268 and not any(cams[k] for k in ("opens","shorts","unmatched","unprobed_conductive_groups")))
    versions=read(verification+"version-comparison.json")
    result("native_both_versions",set(versions)=={"9.0.9","10.0.6"} and all(v["numbered_pins"]==1088 and not any(v[k] for k in ("erc","violations","unconnected_items","schematic_parity")) for v in versions.values()))
    expanded=read(verification+"expanded-rules.json")
    filters=rows(verification+"footprint-filters.csv")
    result("expanded_rules",len(expanded["drc"])==len(expanded["erc"])==len(filters)==48 and
           all(v["type"]=="footprint_filters_mismatch" for v in expanded["drc"]) and all(v["type"]=="footprint_filter" for v in expanded["erc"]))
    audits=read(verification+"formal-native.json")
    result("registered_native_mutations",all(audits[k]["crosscheck"]==v for k,v in (("R2C","PASS"),("R2D","PASS"),("ring","FAIL"),("swap","FAIL"),("repeat","FAIL"))) and audits["R2D"]["native_sha256"]==digest((ROOT/"cad/GR86_Rev1.kicad_pcb").read_bytes()))
    cpl={r["Designator"] for r in rows("manufacturing/CPL.csv")}
    material=rows("production/quote-material.csv");flat=rows("manufacturing/by-designator.csv")
    qmap={r:row["MPN"] for row in material for r in row["designators"].split()}
    result("factory_scope",len(cpl)==340 and cpl==set(qmap) and qmap=={r["Designator"]:r["MPN"] for r in flat} and sum(int(r["net_25"]) for r in material)==8500 and [r["Designator"] for r in rows("manufacturing/owner-install.csv")]==["U401"])
    fw=read("firmware/build-identity.json")
    result("firmware_bytes",fw["editable_and_archived_builds_match"] and fw["source_archive_sha256"]==digest((ROOT/"firmware/firmware-source.tar.gz").read_bytes()) and all(digest(subprocess.check_output(["zstd","-dc",ROOT/f"firmware/ASC-R2D-{k}.bin.zst"]))==fw["products"][n] for k,n in (("app","cca_telemetry.ino.bin"),("merged","cca_telemetry.ino.merged.bin"))))
    harness=rows(verification+"pressure-harness-budget.csv")
    result("proposed_harness_budget",len(harness)==84 and all(float(r["combined_bound_psi"])<=3. for r in harness))
    full=read(verification+"assurance/summary.json")
    found=read(verification+"assurance/findings.json")["findings"]
    result("full_audit_contract",full["gates"]["native_erc_drc_parity"]=="PASS" and all(r["id"]!="RUNTIME-RUNTIME-CONTRACT" for r in found))
    loops=rows(verification+"sensor-loop.csv");pressure=rows(verification+"pressure-sensitivity.csv")
    result("loop_cases_present",len(loops)==48 and len(pressure)==60)
    digital_gaps=[]
    if any(r["in_board_window"]!="True" for r in loops):digital_gaps.append("Excitation window depends on uncorrelated regulator dynamics.")
    if any(abs(float(r["ideal_electrical_error_psi"]))>3 for r in pressure):digital_gaps.append("The 95 mV loom-loss allocation can exceed the proposed complete pressure-error budget by itself.")
    if any(r["passed"]!="True" for r in stress):digital_gaps.append("The 0.99 A core stress step crosses the rail window. Establish real peak loads or revise the buck.")
    serials=rows(verification+"first-article.csv")
    # Assess the current submission. A future signed owner disposition is bound to
    # the quote bytes and must cite the raw supplier, fixture and vehicle records.
    status="HOLD"
    decision=ROOT/"production/lot-authorization.json"
    if decision.is_file():
        approval=json.loads(decision.read_text())
        names=["cad/GR86_Rev1.kicad_pcb","manufacturing/ENGINEERING-REVIEW-Factory-films.zip",
               "manufacturing/BOM.csv","manufacturing/CPL.csv","firmware/build-identity.json"]
        grouped=("supplier","first_article","serial_itp","harness_and_vehicle","model_correlation")
        files=approval["files"]
        def verified(name):
            path=(ROOT/name).resolve()
            return path.is_relative_to(ROOT) and path.is_file() and digest(path.read_bytes())==files.get(name)
        if (all(checks.values()) and approval.get("board")=="ASC-R2D" and approval.get("quantity")==25
                and approval.get("owner") and approval.get("signed_record") and approval.get("date")
                and all(verified(n) for n in [*names,approval["signed_record"]])
                and all(approval["receipts"].get(k) and all(verified(n) for n in approval["receipts"][k]) for k in grouped)
                and all(gap in approval.get("dispositioned_gaps",[]) for gap in digital_gaps)):
            status="RELEASED"
    return dict(board="ASC-R2D",checks=checks,regressions_pass=all(checks.values()),core_normal_V=limits(normal,"min_V","max_V"),
                core_stress_V=limits(stress,"min_V","max_V"),sensor_loop_V=limits(loops,"vmin","vmax"),sensor_loop_pass=sum(r["in_board_window"]=="True" for r in loops),
                formal_verdict=full["overall"],design_gaps=digital_gaps,
                engineering_quote="prepared",supplier="allocation, DFM, stencil, placement and inspection dispositions pending",
                physical_first_article={r["test_id"]:r["disposition"] for r in serials},
                production=status,production_basis="Two lots of 25 require review against the accepted order package, electrical qualification and the per-serial fixture demonstration.")


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("--out",type=Path)
    p.add_argument("--require-production",action="store_true");a=p.parse_args()
    verdict=evaluate();encoded=json.dumps(verdict,indent=2)+"\n"
    if a.out:a.out.write_text(encoded)
    print(encoded)
    blocked=(verdict["production"]!="RELEASED") if a.require_production else bool(verdict["design_gaps"])
    sys.exit(2 if not verdict["regressions_pass"] else 3 if blocked else 0)

