"""Replay the instrumented LM5013 candidate against actual fitted BOM and KiCad nets."""
import argparse
import csv
import gzip
import json
import os
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import re
import subprocess
from xml.etree import ElementTree

HERE = Path(__file__).resolve().parent
E2 = HERE.parent / "ASC-R2D-power-eco"


def read_csv(path):
    with path.open(newline="") as stream:
        return list(csv.DictReader(stream))


def bind(xml, bom):
    design = ElementTree.parse(xml)
    contract = json.loads((HERE / "model-contract.json").read_text())
    fitted = {}
    for row in read_csv(bom):
        for reference in row["Designator"].split(","):
            if reference in fitted:
                raise ValueError("Duplicate BOM reference " + reference)
            fitted[reference] = row
    nets = {}
    for net in design.findall("nets/net"):
        for node in net.findall("node"):
            nets.setdefault(node.get("ref"), {})[node.get("pin")] = net.get("name")
    values = {}
    for ref, spec in contract.items():
        row = fitted[ref]
        component = design.find(f'components/comp[@ref="{ref}"]')
        part = component.findtext('fields/field[@name="SupplierMPN"]')
        value = component.findtext("value")
        if (part != row["MPN"] or part != component.findtext('fields/field[@name="MPN"]')
                or row["Comment"] != value or component.findtext("footprint") != row["Footprint"]
                or row["Footprint"] != spec["footprint"] or spec["pins"] != nets[ref]
                or spec["parts"].get(part) != value.split()[0]):
            raise ValueError(f"Unsupported fitted identity, terminals or value at {ref}")
        if ref[0] in "RCL":
            match = re.fullmatch(r"([\d.]+)([Rkunp]?)", value.split()[0])
            values[ref] = float(match[1]) * {"":1,"R":1,"k":1e3,"u":1e-6,"n":1e-9,"p":1e-12}[match[2]]
        if ref == "L121":
            if part != spec["winding"]["mpn"]:
                raise ValueError("Missing inductor DCR or saturation data")
            values.update(spec["winding"])
    return values


def arguments(v, case):
    def n(key):
        return float(case[key])
    sign = -1 if n("reference_V") < 1.2 else 1
    cf, load, timing = n("C_fraction"), n("step_A"), n("ton_scale")
    rsign = float(case.get("resistor_sign", -1 if timing < 1 else 1 if timing > 1 else 0))
    ron = v["R121"] * (1 + rsign * (.001 + 125*25e-6))
    feed = v["R110"] * (1 + rsign * (.01 + 125*75e-6))
    factor = {.012375:.75, .0165:1., .0229845:1.393, .024605625:1.49125}[n("coil_DCR_ohm")]
    inductance = v["L121"] * {.8:1-v["tolerance"], 1.2:1+v["tolerance"]}[n("L_fraction")]
    return [
        n("source_V"), n("reference_V"), n("bank_ohm"), n("dt_ns"),
        v["R122"]*(1+sign*.0006), v["R123"]*(1-sign*.0006), v["R124"]*(1+n("RA_sign")*.0035),
        v["C125"]*(1+n("CA_sign")*.013), v["C126"]*(1+n("CB_sign")*.013),
        (v["C127"]+v["C128"])*cf, inductance, ron, feed, (v["C1401"]+v["C1402"]+v["C1408"])*cf,
        (v["C121"]+v["C122"]+v["C123"]+v["C129"])*cf, v["C401"]*cf, int(case["model"]=="constant_current"),
        .15 if load==.99 else .6, load, v["C131"]*(n("poly_uF")/220), n("poly_ESR"), 0,
        v["dcr_max_ohm"]*factor, n("diode_V"), n("switch_ohm"),
        ["precharged","hard_connected","controlled_fast","controlled_slow"].index(case["bank_start"]),
        n("slew_us"), timing, 2.5+sign*.010, v["R129"], .275, v["C130"]*n("shunt_cap_nF")/10,
        n("shunt_delay_us"), 120e-6, n("soft_start_ms"), n("loop_nH"),
        v["R125"]*float(case.get("en_top",100000))/100000, v["R126"]*float(case.get("en_bottom",27400))/27400,
        v["C132"]*1e9*float(case.get("en_cap_nF",10))/10,
        case.get("en_rise",1.5), case.get("en_fall",1.4), case.get("en_bias_nA",0), v["C162"]
    ]


def simulate(engine, values, case, environment=None):
    p = subprocess.run([engine, *map(str, arguments(values, case))], text=True, capture_output=True,
                       env=environment, check=True)
    rails = [list(map(float,line.split())) for line in p.stdout.splitlines()]
    metrics = [list(map(float,line.split())) for line in p.stderr.splitlines()]
    if len(rails) != 3 or len(metrics) != 11:
        raise ValueError("Incomplete switching record")
    groups = ["startup","pre","loaded","unloaded","regulated","late","plateau","recovery","falling_in_band"]
    fields = ["starts","Hz","period_min_ns","period_max_ns","ton_min_ns","ton_max_ns","off_min_ns",
              "off_slack_ns","zero_current_starts"]
    r = {phase+"_"+name:value for phase,data in zip(groups,metrics) for name,value in zip(fields,data)}
    settled = ["pre","loaded","unloaded"]
    if case["bank_start"].startswith("controlled"):
        settled.append("late")
    r.update(min_V=min(t[0] for t in rails), max_V=max(t[1] for t in rails), cold_peak_V=rails[0][6],
             min_shunt_mA=1000*rails[0][7], whole_peak_A=rails[0][9], enables=int(rails[0][10]),
             resets=int(rails[0][11]), VIN_min_V=min(t[3] for t in rails), VIN_max_V=max(t[4] for t in rails),
             settled_max_Hz=max(r[k+"_Hz"] for k in settled), loaded_rms_A=metrics[9][2],
             complete_FB_cycles=int(metrics[9][3]), cycle_FB_min_mV=metrics[9][4], cycle_FB_max_mV=metrics[9][5])
    if environment and "U121_SAG" in environment:
        r.update(zip(["hold_min_V","hold_max_V","hold_local_min_V","hold_local_max_V",
                      "recovery_min_V","recovery_max_V"],metrics[10]))
    r["pass"] = (4.9 <= r["min_V"] <= r["max_V"] <= 5.1 and r["cold_peak_V"] <= 5.1 and
                 r["min_shunt_mA"] >= .12 and r["whole_peak_A"] < 3.7 and r["enables"] == 1 and r["resets"] == 0 and
                 r["settled_max_Hz"] <= 1e6 and all(r[k+"_starts"]>=2 for k in settled) and
                 50 < r["regulated_ton_min_ns"] <= r["regulated_ton_max_ns"] <= 1000 and
                 r["regulated_off_slack_ns"] >= -.0001)
    return r


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("xml", type=Path)
    parser.add_argument("bom", type=Path)
    parser.add_argument("engine", type=Path)
    parser.add_argument("suite", choices=["main","uvlo","timing"])
    parser.add_argument("output", type=Path)
    parser.add_argument("--jobs", type=int, default=4)
    args = parser.parse_args()
    values = bind(args.xml,args.bom)
    cases = read_csv(E2 / (args.suite+".csv"))
    def one(indexed):
        number, case = indexed
        return dict(issued_csv_line=number, bank_start=case["bank_start"]) | simulate(args.engine.resolve(), values, case)
    with ThreadPoolExecutor(args.jobs) as pool, gzip.open(args.output,"wt",newline="") as stream:
        writer = None
        for row in pool.map(one,enumerate(cases,2)):
            if writer is None:
                writer = csv.DictWriter(stream,row.keys(),lineterminator="\n")
                writer.writeheader()
            writer.writerow(row)


if __name__ == "__main__":
    main()
