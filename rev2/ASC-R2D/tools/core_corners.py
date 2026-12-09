"""Run the native LM5013 active-event screen, independently of factory-film status."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import csv
import hashlib
from itertools import product
import json
import os
from pathlib import Path
import re
import subprocess
from tempfile import TemporaryDirectory
import xml.etree.ElementTree as ET

HERE = Path(__file__).resolve().parent
SCALES = {"": 1, "R": 1, "k": 1e3, "u": 1e-6, "n": 1e-9, "p": 1e-12}
# Each MPN has a known pin order, nominal value and applicable component screen.
PARTS = {
    "R122": ("RT0805BRD07309KL","5V_SOURCE 5V_FB",309000),
    "R123": ("TNPW0603100KBEEA","5V_FB GND",100000),
    "R124": ("CRCW060322K0FKEA","5V_SW 5V_RIPPLE",22000),
    "C125": ("C0603C332J1GAC7867","5V_RIPPLE 5V_SOURCE",3.3e-9),
    "C126": ("AC0603JRNPO9BN300","5V_RIPPLE 5V_FB",30e-12),
    "R121": ("RT0603BRD0714K7L","5V_RON GND",14700),
    "R110": ("HoRS2512-2W-470mR-1%","BUCK_FEED 5V_VIN",.47),
    "L121": ("SRP1265A-470M","5V_SW 5V_SOURCE",47e-6),
    "C127": ("MCAST32MSB7226KPNA01","5V_SOURCE GND",22e-6),
    "C128": ("MCAST32MSB7226KPNA01","5V_SOURCE GND",22e-6),
    "C401": ("MCAST32MSB7226KPNA01","GPS_5V_IN GND",22e-6),
    "C1401": ("GRM32ER71H106KA12L","+5V GND",10e-6),
    "C1402": ("GRM32ER71H106KA12L","+5V GND",10e-6),
    "C1408": ("C0805C106J8RACAUTO","+5V GND",10e-6),
    "C121": ("CGA6N3X7R2A225KT0Y0U","5V_VIN GND",2.2e-6),
    "C129": ("CGA6N3X7R2A225KT0Y0U","5V_VIN GND",2.2e-6),
    "C122": ("CGA6N3X7R2A225KT0Y0U","5V_VIN GND",2.2e-6),
    "C123": ("CGA4J2X7R2A104KT0Y0U","5V_VIN GND",.1e-6),
    "R128": ("CRCW12060000Z0EA","5V_SOURCE +5V",0),
    "R401": ("CRCW06030000Z0EA","+5V GPS_5V_IN",0),
}
LIMITS = (4.90, 5.10)
INTERVALS = ("load", "settled", "unload")


CANDIDATE = {
    "R122":("RNCF0805TKY4K99","5V_SOURCE 5V_FB",4990),
    "R123":("RNCF0603TKY1K60","5V_FB GND",1600),
    "R124":("RT0603BRD074K22L","5V_SW 5V_RIPPLE",4220),
    "C125":("GRM1885C1H103FA01D","5V_RIPPLE 5V_SOURCE",10e-9),
    "C126":("C0603C910F5GACTU","5V_RIPPLE 5V_FB",91e-12),
    "L121":("SRP1265A-100M","5V_SW 5V_SOURCE",10e-6),
}

def inputs(xml, baseline=False):
    import math
    parts = {x.get("ref"): x for x in xml.findall("components/comp")}
    pins = {(p.get("ref"),p.get("pin")): n.get("name")
            for n in xml.findall("nets/net") for p in n.findall("node")}
    if parts["U121"].findtext("fields/field[@name='MPN']") != "LM5013QDDARQ1":
        raise ValueError("Unsupported U121 topology")
    checks={"U152":"TPS22953QDQCRQ1","C162":"PXTE010M477E040STU"}
    for ref,mpn in checks.items():
        if parts[ref].findtext("fields/field[@name='MPN']")!=mpn:raise ValueError(f"Bank circuit changed at {ref}")
    values = {}
    for ref, (mpn, nets, nominal) in (PARTS if baseline else PARTS | CANDIDATE).items():
        part = parts[ref]
        if part.findtext("fields/field[@name='MPN']") != mpn:
            raise ValueError(f"{ref} MPN requires a characterized model")
        if [pins[ref,str(i+1)] for i in range(2)] != nets.split():
            raise ValueError(f"{ref} pin assignment changed")
        token = part.findtext("value").split()[0]
        match = re.fullmatch(r"([0-9.]+)([Rkunp]?)",token)
        value = float(match[1])*SCALES[match[2]] if match else -1
        if not math.isclose(value, nominal):
            raise ValueError(f"{ref} {token} does not match {mpn}")
        values[ref] = value
    return values


def run_case(executable, values, case, condition=None):
    source, reference, bank, load_model, load, dt_ns = case
    ratio = .999/1.001 if reference < 1.2 else 1.001/.999
    v = values
    # The original model includes C129, a third input MLCC. The 0.10 ohm
    # excitation branch, 50% effective ceramic and 80% inductance are screens.
    args = [source, reference, bank, dt_ns, v["R122"]*ratio, v["R123"], v["R124"],
            v["C125"], v["C126"], .5*(v["C127"]+v["C128"]), .8*v["L121"],
            v["R121"], v["R110"], .5*sum(v[r] for r in ("C1401","C1402","C1408")),
            .5*sum(v[r] for r in ("C121","C122","C123","C129")), .5*v["C401"],
            load_model, .15 if load==.99 else .60, load]
    if condition is not None:
        bank_state,cf,lf,dcr,diode,switch_r,ra,ca,cb,slew,ron = condition
        error=.0001+5e-6*100
        args[4]=v["R122"]*((1-error)/(1+error) if reference<1.2 else (1+error)/(1-error))
        args[6:11]=[v["R124"]*(1+ra*.0035),v["C125"]*(1+ca*.013),
                    v["C126"]*(1+cb*.013),cf*(v["C127"]+v["C128"]),lf*v["L121"]]
        args[13:16]=[cf*sum(v[r] for r in ("C1401","C1402","C1408")),
                     cf*sum(v[r] for r in ("C121","C122","C123","C129")),cf*v["C401"]]
        args.extend([0,.04,0,dcr,diode,switch_r,{"precharged":0,"hard_connected":1,"controlled_fast":2,"controlled_slow":3}[bank_state],slew,ron])
    proc = subprocess.run([executable,*map(str,args)],check=True,text=True,capture_output=True)
    rows = []
    lines = proc.stdout.splitlines()
    if len(lines) != len(INTERVALS):
        raise ValueError("Missing core interval")
    for label, line in zip(INTERVALS, lines):
        lo,hi,outside,vin_min,vin_max,peak = map(float,line.split())
        rows.append(dict(source_V=source, reference_V=reference, bank_ohm=bank,
                         model=("resistive","constant_current")[load_model], step_A=load, dt_ns=dt_ns,
                         interval=label, min_V=lo, max_V=hi, outside_us=outside*1e6,
                         peak_inductor_A=peak, ic_vin_min_V=vin_min, ic_vin_max_V=vin_max,
                         passed=LIMITS[0] <= lo <= hi <= LIMITS[1] and outside == 0))
    if condition is not None:
        for row in rows:
            row.update(bank_start=bank_state,C_fraction=cf,L_fraction=lf,coil_DCR_ohm=dcr,
                       diode_V=diode,switch_ohm=switch_r,RA_sign=ra,CA_sign=ca,CB_sign=cb,
                       slew_us=slew,ton_scale=ron)
    return rows


def main():
    import sys
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("schematic",type=Path)
    parser.add_argument("csv",type=Path)
    parser.add_argument("--kicad-cli",default=os.getenv("KICAD_CLI","kicad-cli"))
    parser.add_argument("--baseline",action="store_true",help="verify the known failing R2C regression")
    args = parser.parse_args()
    with TemporaryDirectory() as temp:
        root = Path(temp)
        exe = root/"core"
        xml = root/"native.xml"
        subprocess.run([args.kicad_cli,"sch","export","netlist","--format","kicadxml","-o",xml,args.schematic],check=True)
        values = inputs(ET.parse(xml),args.baseline)
        subprocess.run(["c++","-std=c++17","-O3",HERE/"core_intervals.cpp","-o",exe],check=True)
        cases = list(product((8,16),(1.181,1.218),(0,.15),(0,1),(.85,.99),(5,2.5)))
        with ThreadPoolExecutor(max_workers=4) as pool:
            if args.baseline:
                data = list(pool.map(lambda c:run_case(exe,values,c),cases))
            else:
                # Keep the original 8 combinations, constant-current and stress cases, then
                # independently perturb the Type-3 components and the diode/switch loss.
                typical=("precharged",.5,.8,.0165,.65,.25,0,0,0,0,1)
                jobs=[(c,typical) for c in cases]
                for c in product((8,16),(1.181,1.218),(0,.15),(0,1),(.85,),(5,)):
                    for hot,signs in product((False,True),product((-1,1),repeat=3)):
                        cf,lf,dcr=(.35,.8,.0165*1.393) if hot else (1.1,1.2,.0165*.75)
                        jobs.append((c,("precharged",cf,lf,dcr,.65,.25,*signs,0,1)))
                    for diode,rs,cf,lf in product((.45,.9),(.15,.40),(.35,1.1),(.8,1.2)):
                        for signs in ((0,0,0),(-1,-1,1),(1,1,-1)):
                            jobs.append((c,("precharged",cf,lf,.0165*1.393,diode,rs,*signs,1,1)))
                for source,ref in product((8,16),(1.181,1.218)):
                    for bank_mode in ("hard_connected","controlled_fast","controlled_slow"):
                        jobs.append(((source,ref,.15,1,.85,5),(bank_mode,.5,.8,.0165,.65,.25,0,0,0,1,1)))
                data=list(pool.map(lambda job:run_case(exe,values,*job),jobs))
    rows = [row for group in data for row in group]
    with args.csv.open("w",newline="") as output:
        writer = csv.DictWriter(output,fieldnames=rows[0],lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)
    nominal = [g for g in data if (args.baseline or (g[0]["C_fraction"]==.5 and g[0]["bank_start"]=="precharged")) and g[0]["dt_ns"]==5 and g[0]["step_A"]==.85 and g[0]["model"]=="resistive"]
    passed = sum(all(row["passed"] for row in group) for group in nominal)
    low = min(row["min_V"] for g in nominal for row in g)
    high = max(row["max_V"] for g in nominal for row in g)
    print(json.dumps(dict(screen="load, settled, unload 6–9 ms; controlled discharged-bank cases through 130 ms",required=8,passed=passed,min_V=low,max_V=high,
                          tested_intervals=len(rows), normal_sensitivity_failures=sum(not r["passed"] for r in rows if r["step_A"]==.85 and r.get("bank_start")!="hard_connected"), csv_sha256=hashlib.sha256(args.csv.read_bytes()).hexdigest())))
    if args.baseline:
        return int(len(nominal)!=8 or passed!=3 or abs(low-4.8291)>.0001 or abs(high-5.1476)>.0001)
    return int(len(nominal)!=8 or any(not row["passed"] for row in rows if row["step_A"]==.85 and row.get("bank_start")!="hard_connected"))


if __name__=="__main__":
    raise SystemExit(main())
