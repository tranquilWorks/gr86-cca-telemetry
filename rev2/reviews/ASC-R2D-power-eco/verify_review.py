"""Verify that the archived results, released-for-quote films and native design describe one candidate."""
import csv
from io import TextIOWrapper
from hashlib import sha256
import json
from pathlib import Path
import re
import subprocess
from zipfile import ZipFile

from step_geometry import inspect

HERE=Path(__file__).resolve().parent
ISSUED=HERE.parents[1]/"ASC-R2D"

def table(name):
    with (HERE/name).open() as stream:
        return list(csv.DictReader(stream))

def report(name):
    return json.loads((HERE/name).read_text())

def check(test, message):
    if not test:
        raise ValueError(message)

def digest(data):
    return sha256(data).hexdigest()

def check_switching_logs(archive, kind, rows, measures):
    for row in rows:
        prefix = f"{kind}/{row['case']}/"
        deck = archive.read(prefix + "board.cir").decode()
        log = archive.read(prefix + "board.log").decode()
        check(archive.read(prefix + ".spiceinit").strip() == b"set ngbehavior=ps", prefix + "configuration")
        check(".include vendor.lib" in deck and "Total analysis time" in log and "aborted" not in log.lower(), prefix + "completion")
        values = dict(re.findall(r"^([a-z]+)\s*=\s*([-+0-9.eE]+)", log, re.M))
        for name in measures:
            check(f".meas tran {name} " in deck.lower() and float(values[name]) == float(row[name]), prefix + name)

def verify():
    native=report("native-checks.json")
    archive=HERE/"editable-power-eco.zip"
    check(digest(archive.read_bytes())==native["archive_sha256"],"Editable archive hash")
    with ZipFile(archive) as design:
        for path,expected in native["native_sha256"].items():
            check(digest(design.read("cad/"+path))==expected,path)
    pads=report("physical-pads.json")
    check(pads["board_sha256"]==native["native_sha256"]["GR86_Rev1.kicad_pcb"],"Pad evidence belongs to another PCB")
    check(pads["physical_numbered_pads"]==1122 and len(pads["rejected_controls"])==3,"Pad mutation coverage")
    for version in ("9.0.9","10.0.6"):
        check(all(native[version][k]==0 for k in ("erc","drc","unconnected","parity")),version)

    for line in (HERE/"RFQ/SHA256SUMS").read_text().splitlines():
        expected,name=line.split("  ",1)
        check(expected==digest((HERE/"RFQ"/name).read_bytes()),"RFQ file "+name)
    with ZipFile(HERE/"RFQ/DFM-only-factory-films.zip") as films:
        hashed=[report("cam-connectivity.json")["film_sha256"],report("mask.json")["sha256"]]
        for n in ("010","015"):
            hashed.append(report("returns-"+n+".json")["film_sha256"])
        for n in ("075","100","150"):
            for model in report("reservoir-mesh-"+n+".json").values():
                hashed.append(model["film_sha256"])
        for group in hashed:
            for name,expected in group.items():
                check(digest(films.read(name))==expected,"Artwork "+name)
    cam=report("cam-connectivity.json")
    check(cam["test_sha256"]==digest((HERE/"RFQ/electrical-test.d356").read_bytes()),"CAM test file")
    check(sum(cam["records"].values())==1874 and not any(cam[k] for k in ("unmatched","shorts","opens","unprobed_conductive_groups")),"CAM connectivity")

    drawings = report("drawings/manifest.json")
    board_hash = native["native_sha256"]["GR86_Rev1.kicad_pcb"]
    film_hash = digest((HERE / "RFQ/DFM-only-factory-films.zip").read_bytes())
    check(drawings["board_sha256"] == board_hash and drawings["factory_sha256"] == film_hash, "Drawings revision")
    for name, expected in drawings["files"].items():
        check(digest((HERE / "drawings" / name).read_bytes()) == expected, "Drawing " + name)
    check(report("drawings/mated-fit.json")["board_sha256"] == board_hash, "Mated-fit PCB")
    check(report("drawings/service-artwork.json")["factory_archive_sha256"] == film_hash, "Service artwork")
    check(inspect(HERE / "drawings/board-and-power-envelopes.step") == report("drawings/step-solids.json"), "Exported assembly solids")
    baseline = report("mechanical-iteration.json")
    for ref, expected in baseline["before"].items():
        try:
            old = inspect(HERE / "rejected-mechanical-export.step.gz", {ref})
        except ValueError as error:
            check(str(error) == expected, "Mechanical control " + ref)
        else:
            check(expected == "1 solid body" and old["step_sha256"] == baseline["previous_step_sha256"], "Previous STEP")
    drill = report("drawings/drill.json")
    check(drill["board_sha256"] == board_hash and drill["counts"] == {"NPTH_hits": 21, "PTH_hits": 777, "PTH_slots": 4}, "Drill schedule")
    for name, expected in drill["sha256"].items():
        check(cam["film_sha256"][name] == expected, "Drill drawing " + name)

    firmware = ISSUED / "firmware"
    identity = json.loads((firmware / "build-identity.json").read_text())
    wiring = report("wiring-delta.json")
    check(wiring["firmware_profile"] == identity["firmware_profile"] == 5 and
          wiring["harness_contract"] == identity["harness_contract"] == 2, "Firmware pairing")
    for short, product in (("app", "cca_telemetry.ino.bin"), ("merged", "cca_telemetry.ino.merged.bin")):
        actual = digest(subprocess.check_output(["zstd", "-dc", firmware / f"ASC-R2D-{short}.bin.zst"]))
        check(actual == identity["products"][product], "Firmware image " + short)
        if short == "app":
            check(actual == wiring["paired_app_sha256"], "Candidate wiring and firmware")
    factory=table("assembly-preview.csv")
    placed={r["Designator"] for r in table("RFQ/CPL.csv")}
    bom={ref for r in table("RFQ/BOM.csv") for ref in r["Designator"].split(",")}
    material=table("RFQ/quote-material.csv")
    check(len(factory)==len(placed)==347 and placed==bom=={r["ref"] for r in factory},"Factory populations")
    check(len(material)==138 and sum(int(r["net_25"]) for r in material)==8675,"Material quantities")
    issued=json.loads((ISSUED/"verification/assurance/findings.json").read_text())["findings"]
    dispositions=table("discrepancies.csv")
    check(len(dispositions)==459 and {r["issued_finding"] for r in dispositions}=={r["id"] for r in issued},"Issue coverage")

    traveler = table("first-article.csv")
    with (ISSUED / "verification/first-article.csv").open() as source:
        original = list(csv.DictReader(source))
    check(len(traveler) == len(original) == 35, "Qualification traveler length")
    for current, issued_row in zip(traveler, original):
        check(all(current[key] == val for key, val in issued_row.items()), "Travelers differ at " + issued_row["test_id"])
        check(current["candidate_mark"] == "GR86 R2D PWR-E2" and (HERE / current["reference_file"]).is_file(), "Qualification cross-reference")

    main=table("main.csv")
    operating=[r for r in main if r["bank_start"]!="hard_connected"]
    controls=[r for r in main if r["bank_start"]=="hard_connected"]
    sensor=table("sensor.csv")
    def rails(rows, low, high):
        return all(4.90<=float(r[low])<=float(r[high])<=5.10 for r in rows)
    check(len(operating)==4512 and rails(operating,"min_V","max_V") and all(r["passed"]=="True" for r in operating),"Main rail")
    check(len(controls)==16 and all(r["passed"]=="False" for r in controls),"Discharged-bank controls")
    check(len(sensor)==768 and rails(sensor,"low_V","high_V") and all(r["passed"]=="True" for r in sensor),"Sensor rail")
    timing=table("timing.csv")
    check(len(timing)==256 and rails(timing,"min_V","max_V") and all(r["passed"]=="True" for r in timing),"Timing sensitivity")
    uvlo=table("uvlo.csv")
    check(len(uvlo)==2048 and rails(uvlo,"min_V","max_V") and all(r["enable_count"]=="1" and r["reset_count"]=="0" for r in uvlo),"8 V cold start")
    rejected=table("rejected-enable.csv")
    check(len(rejected)==128 and sum(int(r["reset_count"])>0 for r in rejected)==96,"Rejected divider control")
    refined=table("refined.csv")
    check(len(refined)==24 and rails(refined,"min_V","max_V") and all(r["passed"]=="True" for r in refined),"Fine time steps")
    shutdown = table("enable-shutdown.csv")
    check(len(shutdown) == 384 and len({tuple(row.values()) for row in shutdown}) == 384, "Shutdown cases")
    for row in shutdown:
        check(float(row["end_V"]) < float(row["input_trip_V"]) < float(row["start_V"]), "Shutdown threshold")
        check(0 < float(row["delay_from_static_crossing_us"]) <= 917.13, "Filtered shutdown delay")
    warm=table("vendor-warm.csv")
    check(len(warm)==8 and rails(warm,"min_V","max_V") and all(r["result"]=="PASS" for r in warm),"Powered TI runs")
    raw = table("vendor-cold-traces.csv")
    corners = {(vin, sign) for vin in (4.9, 5.1) for sign in (-1, 1)}
    def check_corners(rows, label):
        check(len(rows) == 4 and {(float(r["input_V"]), int(r["sign"])) for r in rows} == corners, label)
        check(all(r["result"] == "PASS" for r in rows), label + " limits")
    check_corners(raw, "20 ns corners")
    check(rails(raw, "settled_min_V", "settled_max_V") and all(float(r["whole_peak_V"]) < 5.407 for r in raw), "20 ns cold startup")
    archive = HERE / "cold-waveforms.zip"
    results = report("results.json")
    summary = results["vendor_cold_waveforms"]
    check(digest(archive.read_bytes()) == summary["archive_sha256"], "Cold waveform archive")
    with ZipFile(archive) as evidence:
        for row in raw:
            folder = f"waveforms/{row['input_V']}V-sign{row['sign']}/"
            log = evidence.read(folder + "simulator.log").decode()
            key = f"{row['input_V']}V-sign{row['sign']}"
            count = int(re.search(r"No. of Data Rows\s*:\s*(\d+)", log)[1])
            check(count == summary["samples_by_corner"][key] and "Total analysis time" in log and "aborted" not in log.lower(), folder + "solver log")
            check(".tran 20n 8m 0 20n" in evidence.read(folder + "cold.cir").decode(), folder + "netlist")
            with evidence.open(folder + "envelope.csv") as stream:
                bins = [{k: float(v) for k, v in point.items()} for point in csv.DictReader(TextIOWrapper(stream))]
            check(len(bins) in (160,161) and len(bins) == int(row["envelope_bins"]), folder + "coverage")
            check(abs(bins[-1]["time_s"] - .008) <= 1e-12, folder + "8 ms endpoint")
            check(all(0 < b["time_s"]-a["time_s"] <= 51e-6 for a,b in zip(bins, bins[1:])), folder + "sample bins")
            check(all(p["minimum_V"] <= p["end_V"] <= p["maximum_V"] for p in bins), folder + "extrema")
            final = [p for p in bins if int(p["time_s"]/50e-6) >= 140]
            check(len(final) in (20,21) and min(p["minimum_V"] for p in final) == float(row["settled_min_V"]), folder + "settled low")
            check(max(p["maximum_V"] for p in final) == float(row["settled_max_V"]), folder + "settled high")
            check(max(p["maximum_V"] for p in bins) == float(row["whole_peak_V"]), folder + "whole-run peak")
    state = results["vendor_cold_refinement"]
    check(state in ("pending", "complete"), "Unknown cold-start refinement state")
    if state == "complete":
        cold = table("vendor-cold.csv")
        check_corners(cold, "5 ns corners")
        check(rails(cold, "settledlo", "settledhi") and all(float(r["peak"]) < 5.407 for r in cold), "5 ns cold startup")
        path = HERE / "switching-evidence.zip"
        check(digest(path.read_bytes()) == results["vendor_cold"]["evidence_zip_sha256"], "Switching archive")
        with ZipFile(path) as evidence:
            check_switching_logs(evidence, "warm", warm, ("prelow", "prehigh", "applylow", "applyhigh", "releaselow", "releasehigh",
                                                           "fullavg", "endavg", "startuphigh", "completed"))
            check_switching_logs(evidence, "cold", cold, ("peak", "settledlo", "settledhi", "atend", "atone", "atthree", "atfive"))
        retries = table("vendor-retries.csv")
        check(sum(r["result"] == "solver timestep failure" for r in retries) == 3, "Original cold-start solver controls")
    print(f"Four cold sensor waveforms verified. 5 ns refinement is {state}.")
    print("Candidate design, films, manufacturing quantities, rail sweeps and issued findings verified.")

if __name__=="__main__":
    verify()
