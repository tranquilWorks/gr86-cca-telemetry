"""Capture the issued assembly for pcb-assure 0.2.1 using a geometry-checked KiCad 10 derivative."""
import argparse
import csv
from qualification_records import import_records
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parents[1]
VARIANT = "ASC-R2D"


def sha(file):
    return hashlib.sha256(file.read_bytes()).hexdigest()


def read_csv(file):
    with (ROOT / file).open() as stream:
        return list(csv.DictReader(stream))


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("work",type=Path)
    parser.add_argument("kicad9_bin",type=Path)
    parser.add_argument("kicad10_bin",type=Path)
    parser.add_argument("--records",type=Path,help="Approved evidence bundle with records.json")
    args=parser.parse_args()
    work=args.work.resolve()
    if work.exists() or work.is_relative_to(ROOT):
        raise ValueError("Choose a new working directory outside the repository")
    out=work/"inputs"
    out.mkdir(parents=True)
    files=[]
    def register(path,role):
        relative=path.relative_to(out).as_posix()
        ident="r2d-"+hashlib.sha256(relative.encode()).hexdigest()[:20]
        files.append(dict(id=ident,path=relative,role=role,sha256=sha(path),review_visible=True))
        return ident
    def emit(name,data,role):
        path=out/name
        path.write_text(json.dumps(data,indent=2,sort_keys=True)+"\n")
        return register(path,role)
    paths={}
    for folder,role in (("cad","design"),("firmware","firmware"),("assembly","manufacturing"),
                        ("manufacturing","manufacturing"),("drawings","manufacturing")):
        for src in sorted((ROOT/folder).rglob("*")):
            if not src.is_file() or src.suffix in (".zip",".kicad_prl") or src.name.endswith(".lck"):
                continue
            name=src.relative_to(ROOT).as_posix()
            path=out/name
            path.parent.mkdir(exist_ok=True,parents=True)
            shutil.copyfile(src,path)
            if src.suffix!=".kicad_pcb":
                paths[name]=register(path,"model" if src.suffix==".step" else role)
    for name,role in (("production/assembly-order.md","source"),("production/lot-quotes.csv","manufacturing"),("verification/criteria/issued-work-order.md","requirement"),
                      ("verification/first-article.csv","requirement"),("verification/version-comparison.json","analysis_input"),
                      ("verification/cases/r2d-cam.json","analysis_input"),("verification/cases/r2d-mask.json","analysis_input"),
                      ("manufacturing/ENGINEERING-REVIEW-Factory-films.zip","manufacturing"),
                      ("verification/power.json","analysis_input"),("verification/production-simulation.csv","analysis_input"),
                      ("verification/service-artwork.json","analysis_input"),("verification/power-paths.json","analysis_input"),("verification/excitation-step.csv","analysis_input"),
                      ("verification/changed-circuits.json","analysis_input"),
                      ("verification/criteria/changed-circuits.json","requirement"),("production/quote-material.csv","analysis_input"),
                      *(("verification/"+n,"analysis_input") for n in ("candidate-pads.json","expanded-rules.json","station-link-host.json","sensor-distribution-trials.csv","footprint-filters.csv","core-alternatives.csv","display-recovery.csv","pressure-harness-budget.csv","sensor-bulk-trials.csv","sensor-loop.csv","sensor-ports.csv","pressure-sensitivity.csv","formal-native.json","core-corners.csv","display-window.json","returns-010.json","returns-015.json","service-host.json","supervisor.json","criteria/native-contract.json")),("verification/firmware-host.txt","analysis_input")):
        path=out/name;path.parent.mkdir(exist_ok=True,parents=True);shutil.copyfile(ROOT/name,path)
        paths[name]=register(path,role)
    models = [ROOT/"tools/power_screen.py",ROOT/"tools/sensor_loop.py",ROOT/"tools/core_corners.py",ROOT/"tools/core_intervals.cpp",ROOT/"tools/rebuild_firmware.py",ROOT/"tools/display_return.py",ROOT/"tools/service.py",ROOT/"tools/core_alternatives.py",ROOT/"tools/pressure_budget.py",ROOT/"tools/sensor_distribution_study.py",ROOT/"tools/test_station_link.py",ROOT/"tools/check_physical_pads.py",ROOT/"tools/assurance/physical-pads.patch",ROOT/"tools/measure_excitation.py",ROOT/"tools/excitation_step.py",ROOT/"tools/changed_circuits.py",ROOT/"tools/power_paths.py",
              *(p for p in (ROOT/"tools/system_models").iterdir() if p.is_file())]
    for model in sorted(models):
        name=model.relative_to(ROOT).as_posix()
        path=out/name
        path.parent.mkdir(parents=True,exist_ok=True)
        shutil.copyfile(model,path)
        paths[name]=register(path,"analysis_input")
    board=Path("cad/GR86_Rev1.kicad_pcb")
    original=out/"source-format"/board.name
    original.parent.mkdir();shutil.copyfile(out/board,original);register(original,"source")
    subprocess.run([args.kicad10_bin/"kicad-cli","pcb","upgrade",out/board],check=True)
    register(out/board,"design")
    geoms=[];wiring=[]
    for idx,(src,bin_dir) in enumerate(((ROOT,args.kicad9_bin),(out,args.kicad10_bin))):
        cli=bin_dir/"kicad-cli"
        geom=work/f"geometry-{idx}.json"
        subprocess.run([bin_dir/"python3.11",ROOT/"tools/assurance_geometry.py",src/board,geom],check=True)
        geoms.append(sha(geom))
        xml=work/f"wiring-{idx}.xml"
        subprocess.run([cli,"sch","export","netlist","--format","kicadxml","-o",xml,
                        src/"cad/GR86_Rev1.kicad_sch"],check=True)
        tree=ET.parse(xml)
        wiring.append(sorted((n.get("name"),t.get("ref"),t.get("pin")) for n in tree.findall("nets/net") for t in n.findall("node")))
    contract = json.loads((ROOT / "verification/criteria/native-contract.json").read_text())
    digest = hashlib.sha256(json.dumps(wiring[0],separators=(",",":")).encode()).hexdigest()
    if geoms[0]!=geoms[1] or wiring[0]!=wiring[1] or digest!=contract["wiring_digest"]:
        raise ValueError("Native and derivative geometry or wiring differ")
    emit("lineage.json",dict(original_sha256=sha(original),derivative_sha256=sha(out/board),
                            geometry_sha256=geoms[0],pin_count=len(wiring[0])), "source")
    for name in ("fp-lib-table","sym-lib-table"):
        p=out/name;p.write_text((out/"cad"/name).read_text().replace("${KIPRJMOD}/libraries/","${KIPRJMOD}/cad/libraries/"))
        register(p,"design")
    flat=read_csv("manufacturing/by-designator.csv")
    pins={r:net for net,r,p in wiring[0] if p=="1"}
    nodes={(r,p):net for net,r,p in wiring[0]}
    for datum in read_csv("assembly/placement-datums.csv"):
        ref=datum["reference"]
        if ref not in pins:
            observed=nodes[ref,datum["contact"]]
            if observed!=datum["contact_net"]:
                raise ValueError(f"Assembly datum disagrees with schematic for {ref}")
            pins[ref]=observed
    bom=[dict(reference=r["Designator"],mpn=r["MPN"],value=r["Comment"],footprint=r["Footprint"],quantity=1) for r in flat]
    emit("bom.json",dict(schema_version="1.0",variant=VARIANT,components=bom),"manufacturing")
    positions=read_csv("manufacturing/CPL.csv")
    cpl=[dict(reference=r["Designator"],at=[float(r["Mid X"].removesuffix("mm")),-float(r["Mid Y"].removesuffix("mm"))],
              side=r["Layer"].lower(),rotation=float(r["Rotation"]),pin1_net=pins[r["Designator"]])
         for r in positions]
    emit("cpl.json",dict(schema_version="1.0",variant=VARIANT,units="mm",origin="native",
                         rotation_convention="native-top-view-ccw",components=cpl),"manufacturing")
    source_ref=paths["production/assembly-order.md"]
    require_ref=paths["verification/first-article.csv"]
    checks=[dict(id=r["test_id"],statement=r["setup_and_stimulus"]+" — "+r["comparison"],approval="CANDIDATE",approval_record=None,
                 source_refs=[require_ref],required_methods=["measurement"],check=dict(kind="manual",expected_mapping=None,
                 limit=None,observation_key=None,operator=None,unit=None)) for r in read_csv("verification/first-article.csv")]
    # The owner explicitly supplied both voltage windows in the issued work order.
    # Its receipt establishes the criterion only, never an approval of the hardware.
    issued="verification/criteria/issued-work-order.md"
    if sha(out/issued)!="1ea9e99442c0d137d777ecd86adefcaacae7b204a2940b81eb64a74a006ee437":
        raise ValueError("Review the changed owner-issued voltage criterion")
    owner_record=paths[issued]
    intervals = {}
    def model_check(key, filename, bounds, limit_low, limit_high, label):
        dep = paths[filename]
        intervals[key] = dict(kind="interval", unit="V", lower=min(bounds), upper=max(bounds),
                              method="simulation", mapping=None, dependency_hashes={dep:sha(out/filename)},
                              derivation=label)
        for bound, op in ((limit_low,"ge"),(limit_high,"le")):
            checks.append(dict(id=key+"-"+op, statement=label, approval="APPROVED",approval_record=owner_record,
                               source_refs=[owner_record], required_methods=["simulation"],
                               check=dict(kind="interval",expected_mapping=None,limit=bound,observation_key=key,operator=op,unit="V")))
    normal = [v for v in read_csv("verification/core-corners.csv")
              if float(v["step_A"])==.85 and v["bank_start"]!="hard_connected"]
    model_check("MODEL-CORE","verification/core-corners.csv",
                [float(v[field]) for v in normal for field in ("min_V","max_V")],4.90,5.10,
                "5 V main normal demand, precharged and controlled switched bank")
    model_check("MODEL-EXC","verification/excitation-step.csv",
                [float(v["connector_V"]) for v in read_csv("verification/excitation-step.csv")],
                4.90,5.10,"75 mA passive excitation step under imposed current hold")
    loop=read_csv("verification/sensor-loop.csv")
    model_check("MODEL-EXC-LOOP","verification/sensor-loop.csv",
                [float(row[k]) for row in loop for k in ("vmin","vmax")],4.90,5.10,
                "Board-side excitation across the stated averaged-loop parameter sensitivities")
    import_records(args.records,ROOT,out,register,checks,intervals)
    emit("requirements.json",dict(schema_version="1.0",requirements=checks),"requirement")
    emit("observations.json",dict(schema_version="1.0",observations=intervals),"analysis_input")
    settings=dict(layers=4,material="FR4",thickness_mm=1.57,copper_oz=2,assembly_side="both")
    status=dict(approval="CANDIDATE",approval_record=None,source_refs=[source_ref])
    emit("manufacturing.json",dict(schema_version="1.0",process="JLCPCB",approval="CANDIDATE",source_refs=[source_ref],
         settings=settings,limits={},design_targets={},vendor_stages=dict(profile_conformance="NOT_RUN",package_consistency="BLOCKED",
         vendor_preview="NOT_RUN",production_approval="NOT_RUN"),notes="Finished stackup and supplier interpretation pending."),"profile")
    population={r["Designator"]:"factory" for r in flat}
    population["U401"]="manual"
    for comp in tree.findall("components/comp"):
        if comp.findall("property[@name='dnp']"):
            population[comp.get("ref")]="dnp"
    # Source IDs refer to locally captured design intent. The manufacturer links
    # in that register identify which published pin/package tables underpin it.
    rel="verification/criteria/changed-circuits.json"
    criteria=json.loads((out/rel).read_text())
    sources=[dict(id="changed-circuit-intent", issuer="GR86 telemetry project",
                  title="R2D changed circuit criteria",revision=VARIANT,location=rel,
                  applicability="R2D changed sensor and display circuits",
                  local_artifact=paths[rel],sha256=sha(out/rel),status="VERIFIED",
                  retrieved_at="2026-12-09",url=None),
             dict(id="production-intent",issuer="GR86 telemetry project",title="R2D assembly instructions",
                  revision=VARIANT,location="production/assembly-order.md",applicability=VARIANT,
                  local_artifact=source_ref,sha256=sha(out/"production/assembly-order.md"),
                  status="VERIFIED",retrieved_at="2026-12-09",url=None)]
    candidate=dict(approval="CANDIDATE",approval_record=None,source_refs=["changed-circuit-intent"])
    parts=[dict(id="PINS-"+r["reference"],reference=r["reference"],mpn=r["mpn"],
                footprint=r["footprint"],expected_nets={str(i):v for i,v in enumerate(r["nets"],1)},
                **candidate) for r in criteria["parts"]]
    rule=criteria["routing"]
    rules=[dict(id="SWITCH-WIDTH",rule="track-width@1",parameters={"nets":rule["nets"]},
                criterion=dict(unit="mm",operator="ge",limit=rule["min_width_mm"]),**candidate)]
    coverage=[]
    for r in criteria["parts"]:
        required=["PINS-"+r["reference"]]
        if r["reference"] in ("U1401","L1401"):
            required.append("SWITCH-WIDTH")
        coverage.append(dict(reference=r["reference"],risk="high",role=r["role"],required_checks=required))
    # Board-only holes and test pads are reviewed as native features. Schema 0.2.1
    # has no "integral feature" population value, so preserve its unresolved scope.
    all_refs={c.get("ref") for c in tree.findall("components/comp")}
    board_only=json.loads((ROOT/"verification/candidate-pads.json").read_text())["board_only"]
    all_refs.update(board_only)
    changed={row["reference"] for row in coverage}
    for ref in sorted(all_refs):
        scope=population.setdefault(ref,"unresolved")
        if ref not in changed:
            role=("integral hole or test land" if scope=="unresolved" else scope+" assembly item")
            coverage.append(dict(reference=ref,risk="normal",role=role,required_checks=["R2D-PCBA"]))
    status=dict(approval="CANDIDATE",approval_record=None,source_refs=["production-intent"])
    emit("runtime.json",dict(schema_version="1.0",sources=sources,parts=parts,cases=[],rules=rules,coverage=coverage,
         assembly=dict(id="R2D-PCBA",variant=VARIANT,components=[dict(reference=k,scope=v) for k,v in sorted(population.items())],**status),
         process_profile=dict(id="R2D-JLC",process="JLCPCB",settings=settings,limits=[],**status),
         z1=dict(id="R2D-Z1-UNUSED",envelope=dict.fromkeys(("angle_deg","available_clearance_mm","depth_mm","registration_mm",
            "runout_mm","tip_mm")),bridges=[],**status),bom_file="bom.json",cpl_file="cpl.json"),"analysis_input")
    project=dict(schema_version="1.0",project_id="gr86-r2d-k10-analysis",board_id="GR86-R2D",variant=VARIANT,
        lifecycle="ONBOARDED",framework_version="0.2.1",artifacts=files,requirements_file="requirements.json",
        observations_file="observations.json",manufacturing_profile="manufacturing.json",runtime_file="runtime.json",
        ecad=dict(project="cad/GR86_Rev1.kicad_pro",schematic="cad/GR86_Rev1.kicad_sch",pcb=board.as_posix()),
        policy=dict(findings_only=True,canonical_writes=False,hardware_execution=False,supplier_uploads=False))
    (out/"assurance.json").write_text(json.dumps(project,indent=2,sort_keys=True)+"\n")
    print(f"{len(files)} artifacts and {len(cpl)} schematic-bound contact datums for {len(flat)} factory positions.")


if __name__=="__main__":
    main()
