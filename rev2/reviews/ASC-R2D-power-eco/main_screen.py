"""Screen the routed trial against the issued LM5013 cases and the heavier load step."""
import argparse
import csv
import hashlib
import itertools
import json
import os
import shutil
import subprocess
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from xml.etree import ElementTree

HERE = Path(__file__).resolve().parent
TOOLS = HERE.parents[1] / "ASC-R2D/tools"
# The issued rows record the independent Type-3, line, load, switch and bank sensitivities.
INPUTS = TOOLS.parent / "verification/core-corners.csv"
BASE_HASH = hashlib.sha256((TOOLS / "core_intervals.cpp").read_bytes()).hexdigest()

def components(xml):
    root = ElementTree.parse(xml)
    parts = {p.get("ref"):p.findtext("fields/field[@name='MPN']") for p in root.findall("components/comp")}
    pins = {(p.get("ref"),p.get("pin")):n.get("name") for n in root.findall("nets/net") for p in n}
    expected = {
        "R122":("RNCF0805TKY2K49","5V_SHUNT_ANODE 5V_FB"),
        "R123":("RNCF0603TKY2K34","5V_FB GND"),
        "C132":("GRM1885C1H103FA01D","5V_EN GND"),
        "R125":("CRCW1206100KFKEA","5V_VIN 5V_EN"),
        "R126":("TNPW060327K4BEEA","5V_EN GND"),
        "R129":("CRCW060322K0FKEA","5V_SOURCE 5V_SHUNT_ANODE"),
        "C130":("GRM1885C1H103FA01D","5V_SOURCE 5V_SHUNT_ANODE"),
        "C131":("10SVPE220M","5V_SOURCE GND"),
        "U121":("LM5013QDDARQ1",""),
        "U122":("LM4030AMF-2.5/NOPB",""),
    }
    for ref,(mpn,nets) in expected.items():
        if parts[ref]!=mpn or any(pins[ref,str(i)]!=net for i,net in enumerate(nets.split(),1)):
            raise ValueError("Unexpected native part or pin at "+ref)
    if [pins["U122",str(p)] for p in (4,5)]!=["5V_SOURCE","5V_SHUNT_ANODE"]:
        raise ValueError("Check LM4030 cathode and anode")
    for p in (1,2,3):
        if not pins["U122",str(p)].startswith("unconnected-(U122-"):
            raise ValueError("Unexpected unused LM4030 pin connection")

def cases():
    keys="source_V reference_V bank_ohm model step_A dt_ns bank_start C_fraction L_fraction coil_DCR_ohm diode_V switch_ohm RA_sign CA_sign CB_sign slew_us ton_scale".split()
    with INPUTS.open() as f:
        records={tuple(row[k] for k in keys) for row in csv.DictReader(f)}
    # Repeat the broader original sensitivity conditions at both current steps.
    operating=set()
    for row in records:
        for current in (.85,.99):
            new=list(row)
            new[4]=str(current)
            operating.add(tuple(new))
    for row in sorted(operating):
        base=dict(zip(keys,row))
        for cap,esr in ((160,.040),(264,.120)):
            yield base | dict(poly_uF=cap,poly_ESR=esr,shunt_delay_us=50,shunt_cap_nF=10,soft_start_ms=4.75,loop_nH=(15 if cap==160 else 100))
        if base["bank_start"]=="precharged" and base["model"]=="constant_current" and float(base["C_fraction"])==.5 and float(base["bank_ohm"])==0:
            for cap,esr,delay,cz in itertools.product((160,264),(.040,.120),(0,200),(9.8,10.2)):
                yield base | dict(poly_uF=cap,poly_ESR=esr,shunt_delay_us=delay,shunt_cap_nF=cz,soft_start_ms=1.75,loop_nH=(15 if esr==.040 else 100))

def simulate(exe,case):
    def val(k):return float(case[k])
    sign=-1 if val("reference_V")<1.2 else 1
    cf=val("C_fraction")
    load=val("step_A")
    bank={"precharged":0,"hard_connected":1,"controlled_fast":2,"controlled_slow":3}[case["bank_start"]]
    args=[val("source_V"),val("reference_V"),val("bank_ohm"),val("dt_ns"),
          2490*(1+sign*.0006),2340*(1-sign*.0006),4220*(1+val("RA_sign")*.0035),
          10e-9*(1+val("CA_sign")*.013),91e-12*(1+val("CB_sign")*.013),
          44e-6*cf,10e-6*val("L_fraction"),14700,.47,30e-6*cf,6.7e-6*cf,22e-6*cf,
          int(case["model"]=="constant_current"),.15 if load==.99 else .60,load,
          val("poly_uF")*1e-6,val("poly_ESR"),0,val("coil_DCR_ohm"),val("diode_V"),
          val("switch_ohm"),bank,val("slew_us"),val("ton_scale"),
          2.5+sign*.010,22000,.275,val("shunt_cap_nF")*1e-9,val("shunt_delay_us"),120e-6,val("soft_start_ms"),val("loop_nH")]
    args.extend(case.get(k,v) for k,v in (("en_top",100000),("en_bottom",27400),("en_cap_nF",10),("en_rise",1.5),("en_fall",1.4),("en_bias_nA",0)))
    result=subprocess.check_output([exe,*map(str,args)],text=True)
    rows=[list(map(float,line.split())) for line in result.splitlines()]
    if len(rows)!=3 or any(len(r)!=12 for r in rows):
        raise ValueError("Malformed controller output")
    lo=min(r[0] for r in rows); hi=max(r[1] for r in rows)
    peak=max(r[6] for r in rows); iz=min(r[7] for r in rows)*1e3
    return case | dict(min_V=lo,max_V=hi,cold_peak_V=peak,min_shunt_mA=iz,
                       max_shunt_mA=max(r[8] for r in rows)*1e3,peak_active_A=max(r[5] for r in rows),
                       whole_run_peak_A=rows[0][9],enable_count=int(rows[0][10]),reset_count=int(rows[0][11]),
                       passed=rows[0][10]==1 and rows[0][11]==0 and rows[0][9]<3.7 and lo>=4.9 and hi<=5.1 and peak<=5.1 and iz>=.12)

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("xml",type=Path)
    parser.add_argument("csv",type=Path)
    args=parser.parse_args()
    components(args.xml)
    with tempfile.TemporaryDirectory() as tmp:
        src=Path(tmp)/"core_intervals.cpp"
        shutil.copy2(TOOLS/src.name,src)
        subprocess.run(["git","apply",str(HERE/"main-model.patch")],cwd=tmp,check=True)
        exe=Path(tmp)/"main"
        subprocess.run(["c++","-O3","-std=c++17",src,"-o",exe],check=True)
        with ThreadPoolExecutor(int(os.getenv("BUILD_JOBS","6"))) as pool:
            rows=list(pool.map(lambda case:simulate(exe,case),cases()))
    with args.csv.open("w",newline="") as f:
        w=csv.DictWriter(f,fieldnames=rows[0].keys(),lineterminator="\n")
        w.writeheader();w.writerows(rows)
    release=[r for r in rows if r["bank_start"]!="hard_connected"]
    controls=[r for r in rows if r["bank_start"]=="hard_connected"]
    print(json.dumps(dict(cases=len(release),whole_run_peak_A=max(r["whole_run_peak_A"] for r in release),passed=sum(r["passed"] for r in release),
                          min_V=min(r["min_V"] for r in release),max_V=max(r["max_V"] for r in release),
                          cold_peak_V=max(r["cold_peak_V"] for r in release),
                          min_shunt_mA=min(r["min_shunt_mA"] for r in release),
                          controls=len(controls),controls_rejected=sum(not r["passed"] for r in controls),
                          original_solver_sha256=BASE_HASH),indent=2))
    return int(not all(r["passed"] for r in release) or not all(not r["passed"] for r in controls))

if __name__=="__main__":
    raise SystemExit(main())
