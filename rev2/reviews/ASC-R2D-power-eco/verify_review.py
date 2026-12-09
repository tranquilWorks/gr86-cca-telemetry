"""Verify that the archived results, released-for-quote films and native design describe one candidate."""
import csv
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
    print("Candidate design, films, manufacturing quantities, rail sweeps and issued findings verified.")

if __name__=="__main__":
    verify()
