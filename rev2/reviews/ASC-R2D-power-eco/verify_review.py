"""Verify that the archived results, released-for-quote films and native design describe one candidate."""
import csv
from hashlib import sha256
import json
from pathlib import Path
from zipfile import ZipFile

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
    warm=table("vendor-warm.csv")
    check(len(warm)==8 and rails(warm,"min_V","max_V") and all(r["result"]=="PASS" for r in warm),"Powered TI runs")
    print("Candidate design, films, manufacturing quantities, rail sweeps and issued findings verified.")

if __name__=="__main__":
    verify()
