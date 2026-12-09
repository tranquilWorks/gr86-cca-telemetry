"""Verify that the archived results, released-for-quote films and native design describe one candidate."""
import csv
from io import TextIOWrapper
from hashlib import sha256
import json
from pathlib import Path
import re
import subprocess
import sys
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
        if row.get("capture") == "ngspice 45.2 KLU .meas":
            check("ngspice-45.2" in log and "Using KLU as Direct Linear Solver" in log, prefix + "KLU engine")
            finished = "Completed shared invocation" in log
            log = re.sub(r"^stdout ", "", log, flags=re.M)
        else:
            finished = "Total analysis time" in log
        check(".include vendor.lib" in deck and finished and "aborted" not in log.lower(), prefix + "completion")
        if kind == "cold":
            check(".tran 5n 8m 0 5n" in deck and float(row["max_step_ns"]) == 5,
                  prefix + "5 ns maximum time step")
            check("FIND V(reg) AT=7.99999m" in deck and row["converged"] == "True", prefix + "8 ms endpoint")
        values = dict(re.findall(r"^([a-z]+)\s*=\s*([-+0-9.eE]+)", log, re.M))
        for name in measures:
            check(f".meas tran {name} " in deck.lower() and float(values[name]) == float(row[name]), prefix + name)

def check_native_films(factory):
    sys.path.insert(0, str(ISSUED / "tools"))
    from factory_stencil import TOP_PASTE, remove_u401_paste

    # Only creation timestamps differ between exports of this board on the same KiCad version.
    timestamp = rb"\d{4}-\d{2}-\d{2}[ T]\d{2}:\d{2}:\d{2}(?:[-+]\d{2}:?\d{2})?"
    with ZipFile(HERE / "native-kicad-films.zip") as native:
        check(len(native.namelist()) == 14 and sorted(native.namelist()) == sorted(factory.namelist()),
              "Native and factory layer inventories")
        for name in native.namelist():
            source = native.read(name)
            if name == TOP_PASTE:
                source = remove_u401_paste(source)
            check(re.sub(timestamp, b"<date>", source) == re.sub(timestamp, b"<date>", factory.read(name)),
                  "Factory and native artwork differ at " + name)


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
        check_native_films(films)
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
    check(table("RFQ/owner-install.csv") == [{"Designator": "U401", "MPN": "PA1616D"}], "Owner population")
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
    for name, expected in results["paired_service_host_sha256"].items():
        check(digest((ISSUED / "verification" / name).read_bytes()) == expected, "Programming station " + name)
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
            last_outside = max(int(p["time_s"]/50e-6) for p in bins
                               if p["minimum_V"] < 4.90 or p["maximum_V"] > 5.10)
            settled_by_ms = (last_outside + 1) * 0.05
            check(abs(settled_by_ms - float(row["settled_by_ms"])) < 1e-9 and settled_by_ms <= 4.15 + 1e-9,
                  folder + "startup settling deadline")
            final = [p for p in bins if int(p["time_s"]/50e-6) >= 140]
            check(len(final) in (20,21) and min(p["minimum_V"] for p in final) == float(row["settled_min_V"]), folder + "settled low")
            check(max(p["maximum_V"] for p in final) == float(row["settled_max_V"]), folder + "settled high")
            check(max(p["maximum_V"] for p in bins) == float(row["whole_peak_V"]), folder + "whole-run peak")
    check(results["vendor_cold_refinement"] == "complete", "5 ns cold-start refinement incomplete")
    cold = table("vendor-cold.csv")
    check_corners(cold, "5 ns corners")
    check(rails(cold, "settledlo", "settledhi") and all(float(r["peak"]) < 5.407 for r in cold), "5 ns cold startup")
    coarse_by_corner = {(r["input_V"], r["sign"]): r for r in raw}
    pairs = (("settledlo", "settled_min_V"), ("settledhi", "settled_max_V"), ("peak", "whole_peak_V"))
    deltas = [abs(float(r[k]) - float(coarse_by_corner[r["input_V"], r["sign"]][j])) for r in cold for k,j in pairs]
    check(max(deltas) == results["vendor_cold"]["largest_5_vs_20_ns_extrema_difference_V"], "Time-step comparison")
    path = HERE / "switching-evidence.zip"
    check(digest(path.read_bytes()) == results["vendor_cold"]["evidence_zip_sha256"], "Switching archive")
    with ZipFile(path) as evidence:
        check_switching_logs(evidence, "warm", warm, ("prelow", "prehigh", "applylow", "applyhigh", "releaselow", "releasehigh",
                                                       "fullavg", "endavg", "startuphigh", "completed"))
        measures = ("peak", "settledlo", "settledhi", "atend", "atone", "atthree", "atfive")
        for row in cold:
            if row["capture"] in ("ngspice .meas", "ngspice 45.2 KLU .meas"):
                check_switching_logs(evidence, "cold", [row], measures)
                continue
            folder = "cold/" + row["case"] + "/"
            check(row["capture"] == "ngspice adaptive raw stream", folder + "capture mechanism")
            reference = evidence.read(folder + "reference.cir").decode()
            check(".tran 5n 8m 0 5n" in reference, folder + "reference timestep")
            physical = reference.partition(".meas tran")[0] + ".end\n"
            if float(row["output_step_ns"]) == 20:
                physical = physical.replace(".tran 5n 8m 0 5n", ".tran 20n 8m 0 5n")
            if row.get("minbreak_s"):
                check(float(row["minbreak_s"]) == 1e-15, folder + "breakpoint spacing")
                physical = physical.replace("rshunt=1e12", "rshunt=1e12 minbreak=1f")
            if row["method"] == "backward Euler":
                physical = physical.replace("method=gear maxord=2 reltol=.002", "method=trap maxord=1 reltol=.001")
            check(evidence.read(folder + "board.cir").decode() == physical, folder + "electrical equivalence")
            points = json.loads(evidence.read(folder + "measures.json"))
            log = evidence.read(folder + "board.log").decode()
            count = int(re.search(r"No. of Data Rows\s*:\s*(\d+)", log)[1])
            check(points["samples"] == count and abs(points["last_s"] - .008) <= 1e-12 and
                  "Total analysis time" in log and "aborted" not in log.lower(), folder + "capture completion")
            check(all(points[k] == float(row[k]) for k in measures), folder + "pointwise measurements")
            with evidence.open(folder + "envelope.csv") as stream:
                bins = list(csv.DictReader(TextIOWrapper(stream)))
            last_outside = max(int(float(b["time_s"])/50e-6) for b in bins
                               if float(b["minimum_V"]) < 4.9 or float(b["maximum_V"]) > 5.1)
            check(abs((last_outside+1)*0.05 - float(row["settled_by_ms"])) < 1e-9, folder + "time in regulation")
            final = [b for b in bins if int(float(b["time_s"])/50e-6) >= 140]
            check(len(bins) in (160,161) and len(final) in (20,21) and
                  max(float(b["maximum_V"]) for b in bins) == points["peak"] and
                  min(float(b["minimum_V"]) for b in final) == points["settledlo"] and
                  max(float(b["maximum_V"]) for b in final) == points["settledhi"], folder + "extrema agreement")
    retries = table("vendor-retries.csv")
    check(sum(r["result"] == "solver timestep failure" for r in retries) == 3, "Original cold-start solver controls")
    if results["vendor_cold"].get("independent_KLU_passed"):
        independent = [r for r in retries if r["result"] == "additional completed sensitivity" and r["case"].startswith("klu")]
        check(len(independent) == results["vendor_cold"]["independent_KLU_passed"], "Independent solver count")
        differences = []
        with ZipFile(path) as evidence:
            for row in independent:
                prefix = "cold-additional/" + row["case"] + "/"
                solver_log = evidence.read(prefix + "cold.log").decode()
                check("ngspice-45.2" in solver_log and "Using KLU as Direct Linear Solver" in solver_log and
                      "Completed shared invocation" in solver_log and "aborted" not in solver_log.lower(), prefix + "completion")
                fine = next(r for r in cold if row["case"].endswith("gear-" + r["input_V"] + "-" + r["sign"]))
                reference = evidence.read("cold/" + fine["case"] + "/reference.cir").decode()
                if row["case"].startswith("klu-breakpoint-"):
                    reference = reference.replace("rshunt=1e12", "rshunt=1e12 minbreak=1f")
                check(reference == evidence.read(prefix + "cold.cir").decode(), prefix + "electrical equivalence")
                recorded = dict(re.findall(r"^stdout ([a-z]+)\s*=\s*([-+0-9.eE]+)", solver_log, re.M))
                check(all(float(recorded[k]) == float(row[k]) for k in measures) and
                      4.90 <= float(row["settledlo"]) <= float(row["settledhi"]) <= 5.10 and
                      float(row["peak"]) < 5.407 and row["voltage_limits"] == "PASS", prefix + "measurements")
                differences.extend(abs(float(fine[k])-float(row[k])) for k in ("settledlo", "settledhi", "peak"))
        check(max(differences) == results["vendor_cold"]["independent_KLU_max_extrema_difference_V"], "Independent solver comparison")
    sealed = {}
    for line in (HERE / "SHA256SUMS").read_text().splitlines():
        expected, name = line.split("  ", 1)
        path = (HERE / name).resolve()
        check(path.is_relative_to(HERE) and name not in sealed, "Review manifest path " + name)
        check(digest(path.read_bytes()) == expected, "Review file " + name)
        sealed[name] = expected
    required = {"editable-power-eco.zip", "full-schematic.pdf", "power-schematic.pdf", "RFQ/SHA256SUMS",
                "RFQ/assembly-orientation.pdf", "RFQ/enclosure-fit.pdf", "voltage-evidence.pdf",
                "cold-waveforms.zip", "switching-evidence.zip", "drawings/manifest.json", "first-article.csv", "native-kicad-films.zip", "RFQ/owner-install.csv"}
    check(required <= sealed.keys(), "Review manifest coverage")
    print("All four sensor cold starts passed at both 20 ns and 5 ns maximum time steps.")
    print("Candidate design, films, manufacturing quantities, rail sweeps and issued findings verified.")

if __name__=="__main__":
    verify()
