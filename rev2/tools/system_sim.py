"""Rebuild the quantitative ASC-R2B system screens from the current native schematic."""
import argparse
import csv
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parents[1]
MODEL = ROOT / "tools/system_models"
sys.path.insert(0, str(MODEL))
import accessory_feed
import asc_ignition
import asc_supply
import check_circuits
import display_divider
import display_limiter
import display_startup
import core_events
import downstream
import regulation
import sensors


def key_cycle(work, exe):
    source = (MODEL / "keycycle.cir").read_text()
    cases = {}
    for sense in (5,9,12):
        folder = work / f"key-{sense}V"
        folder.mkdir()
        deck = source.replace("16m 12 85m 12", f"16m {sense} 85m {sense}")
        (folder / "model.cir").write_text(deck)
        result = subprocess.run([exe,"-b","model.cir"],cwd=folder,check=True,text=True,capture_output=True)
        log = result.stdout + result.stderr
        (folder / "spice.log").write_text(log)
        names = re.findall(r"^\.meas tran (\w+)",deck.lower(),re.M)
        readings = {k: float(v) for k,v in re.findall(r"^(\w+)\s*=\s*([-+\d.eE]+)",log,re.M) if k in names}
        if set(readings) != set(names) or "aborted" in log.lower():
            raise ValueError(f"Incomplete ignition analysis at {sense} V")
        cases[sense] = readings
    return cases


def bindings(tree):
    circuit = check_circuits.check(tree)
    circuit.pins("F1",{1:"GND",2:"GND",3:"RAW_12V",4:"VEH_IGN_SENSE",5:"CANL",6:"CANH",
                        **{i:f"unconnected-(F1-Pad{i})" for i in range(7,13)}})
    circuit.pins("J705",{1:"DISPLAY_VIN_PROTECTED",2:"GND",3:"RS485_A",4:"RS485_B",
                         5:"unconnected-(J705-Pad5)",6:"unconnected-(J705-Pad6)"})
    for i, signal in enumerate(("OIL_SIG","AUX1_SIGNAL_RAW","AUX2_SIGNAL_RAW","AUX3_SIGNAL_RAW"),701):
        circuit.pins(f"J{i}",{1:"OIL_5V",2:"GND",3:signal,4:f"unconnected-(J{i}-Pad4)"})
    with (MODEL/"power-bindings.csv").open() as file:
        for row in csv.DictReader(file):
            ref=row["reference"]
            if circuit.parts[ref].findtext("fields/field[@name='MPN']") != row["mpn"]:
                raise ValueError(f"Revisit fitted power model for {ref}")
            circuit.value(ref,row["value"])
            circuit.pins(ref,dict(pair.split("=",1) for pair in row["pins"].split("|")))
    return circuit


def run(work):
    work.mkdir(parents=True,exist_ok=False)
    net = work/"current.xml"
    subprocess.run([os.getenv("KICAD_CLI","kicad-cli"),"sch","export","netlist","--format","kicadxml",
                    "-o",net,ROOT/"cad/GR86_Rev1.kicad_sch"],check=True)
    tree=ET.parse(net)
    power=json.loads((MODEL/"power-allocation.json").read_text())
    circuit=bindings(tree)
    gnss=sensors.antenna(circuit)
    display_limiter.check_native(tree)
    asc_ignition.check_candidate(tree)
    shared=accessory_feed.evaluate(tree,power)
    exe=os.getenv("NGSPICE","ngspice")
    limited=display_limiter.run(work/"display",exe,power)
    rating=limited.pop("rating_screen")
    low=limited.pop("low_line")
    regulation_cases=regulation.run()
    return dict(native_component_and_pin_checks=circuit.checks,
                display_event_count=len(limited), display_ratings=rating, display_low_line=low,
                display_pulse_maxima={field:max((case[field],name) for name,case in limited.items())
                                      for field in ("pass_w","pass_j","fuse_i2t","clamp_j")},
                display_start=display_startup.evaluate(tree,power), display_thresholds=display_divider.evaluate(tree,power),
                asc_feed=shared, asc_returns=asc_supply.budget(shared), asc_ignition=asc_ignition.corner_screen(),
                core_events=core_events.run(work,exe), key_cycle=key_cycle(work,exe), cascade=downstream.run(work,exe), five_volt_corners=regulation_cases,
                excitation_budget=sensors.excitation_budget(regulation_cases),
                analog=sensors.evaluate(), external_antenna=gnss)


if __name__ == "__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("work",type=Path,help="New scratch directory for netlists, case decks and raw logs")
    parser.add_argument("report",type=Path)
    args=parser.parse_args()
    args.report.write_text(json.dumps(run(args.work.resolve()),indent=2,allow_nan=False)+"\n")
