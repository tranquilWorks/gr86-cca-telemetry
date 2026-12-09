"""Measure the passive sensor distribution response during an imposed regulator-current hold."""
import argparse
import csv
from itertools import product
import json
import os
from pathlib import Path
import re
import subprocess
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parents[1]
TIMES_US = (.5, 1., 2., 5., 10., 20.)


def bank_values(xml):
    parts = {part.get("ref"): part for part in xml.findall("components/comp")}
    pins = {(node.get("ref"), node.get("pin")): net.get("name")
            for net in xml.findall("nets/net") for node in net}
    banks = {}
    for net in ("SENSOR_REG", "OIL_EFUSE_OUT", "OIL_5V"):
        total = 0.
        for (ref, pin), name in pins.items():
            if name != net or not ref.startswith("C"):
                continue
            if pin != "1" or pins[ref, "2"] != "GND":
                raise ValueError(f"Review capacitor topology at {ref}")
            unit = re.fullmatch(r"([0-9.]+)([un])\s.*", parts[ref].findtext("value"))
            if not unit:
                raise ValueError(f"Review capacitor value at {ref}")
            total += float(unit[1]) * {"u": 1e-6, "n": 1e-9}[unit[2]]
        if total <= 0:
            raise ValueError(f"No fitted capacitor bank at {net}")
        banks[net] = total
    if (pins["R507", "1"], pins["R507", "2"], parts["R507"].findtext("value")) != (
            "OIL_EFUSE_OUT", "OIL_5V", "0.47R /1%"):
        raise ValueError("Unexpected R507 series path")
    return banks


def run(work, output):
    work.mkdir(parents=True, exist_ok=False)
    netlist = work / "schematic.xml"
    subprocess.run([os.environ.get("KICAD_CLI", "kicad-cli"), "sch", "export", "netlist",
                    "--format", "kicadxml", "-o", netlist, ROOT / "cad/GR86_Rev1.kicad_sch"], check=True)
    banks = bank_values(ET.parse(netlist))
    model = json.loads((ROOT / "verification/power.json").read_text())
    vmin, vmax = model["excitation"]["cases"]["delta_T_100K"]["regulator_V"]
    copper = model["excitation"]["positive_leg_copper"]
    rows = []
    for fraction, efuse, edge in product((.35, .50, 1.), (.001, .25), ("apply", "release")):
        before, after, voltage = (0., .075, vmin) if edge == "apply" else (.075, 0., vmax)
        resistor = .47*1.01 + copper["post_efuse_ohm_100C"] + max(copper["port_ohm_100C"].values())
        upstream = efuse + copper["feed_ohm_100C"]
        cap = {name: farads * fraction for name, farads in banks.items()}
        # Start each node at its own loaded DC voltage. The source supplies the
        # previous load until the selected observation instant. This isolates the
        # passive network; no assumption about the TPS63070 loop bandwidth follows.
        deck = f"""Sensor distribution, fixed converter current across a 75 mA load edge
Ireg 0 reg {before}
Creg reg 0 {cap["SENSOR_REG"]} IC={voltage}
Rf reg ef {upstream}
Cef ef 0 {cap["OIL_EFUSE_OUT"]} IC={voltage-before*upstream}
Rs ef j {resistor}
Cj j 0 {cap["OIL_5V"]} IC={voltage-before*(upstream+resistor)}
Iload j 0 PWL(0 {before} 0.1u {before} 0.101u {after})
.tran 2n 20.2u uic
"""
        for i, delay in enumerate(TIMES_US):
            deck += f".meas tran j{i} FIND V(j) AT={delay+.101}u\n"
        path = work / f"{edge}-{fraction}-{efuse}.cir"
        path.write_text(deck + ".end\n")
        log = path.with_suffix(".log")
        subprocess.run([os.environ.get("NGSPICE", "ngspice"), "-b", "-o", log, path],
                       check=True, stdout=subprocess.DEVNULL)
        values = dict(re.findall(r"^j(\d+)\s*=\s*([-+0-9.eE]+)", log.read_text(), re.M))
        for i, delay in enumerate(TIMES_US):
            observed = float(values[str(i)])
            rows.append([edge, fraction, efuse, delay, observed, 4.90 <= observed <= 5.10])
    with output.open("w") as stream:
        writer = csv.writer(stream, lineterminator="\n")
        writer.writerow(["edge_75mA","effective_C_fraction","efuse_ohm","hold_after_edge_us",
                         "connector_V","in_board_window"])
        writer.writerows(rows)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("work", type=Path)
    cli.add_argument("csv", type=Path)
    args = cli.parse_args()
    run(args.work, args.csv)
