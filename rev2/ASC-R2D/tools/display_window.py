"""Evaluate the two native protection dividers at their respective ground references."""
import argparse
from itertools import product
import json
from pathlib import Path
import sys
import xml.etree.ElementTree as ET

MODELS = Path(__file__).resolve().parent / "system_models"
sys.path.insert(0, str(MODELS))
from accessory_feed import evaluate as feed, PASS_R_HOT
from display_divider import input_voltage, thresholds

# MPN-specific nominal ohms and absolute TCR. All divider resistors have 0.1% initial tolerance.
PARTS = {
    "RT1206BRD07549KL": (549000, 25), "RT1206BRC07590KL": (590000, 15),
    "TNPW060324K3BEEA": (24300, 25), "RT0603BRD0714K7L": (14700, 25),
    "PTFR0603B3K01N9": (3010, 10), "RT0805BRD07130KL": (130000, 25),
    "RT0805BRD07137KL": (137000, 25), "RT0603BRD0716K9L": (16900, 25),
    "TNPW060310K0BEEA": (10000, 25),
}
UP = ("R1121", "R1122", "R1123", "R1131")
DOWN = ("R1101", "R1102", "R1103")
EDGES = {"uv_fall": (.4925,.5075), "uv_rise": (.4925+.020,.5075+.032),
         "ov_rise": (.4925,.5075), "ov_fall": (.4925-.032,.5075-.020)}


def evaluate(doc, path_ohm=.030):
    parts = {p.get("ref"): p for p in doc.findall("components/comp")}
    pins = {(p.get("ref"),p.get("pin")):n.get("name") for n in doc.findall("nets/net") for p in n.findall("node")}
    def mpn(ref):
        return parts[ref].findtext("fields/field[@name='MPN']")
    def check(ref, expected):
        if any(pins.get((ref,str(k))) != n for k,n in expected.items()):
            raise ValueError(f"Unexpected terminal at {ref}")
    devices = {"U1103": ("LTC4367HMS8#TRPBF",{2:"DISPLAY_CTRL_UV",3:"DISPLAY_CTRL_OV",4:"GND"}),
               "U1101": ("TPS26600PWPR",{1:"DISPLAY_LIMITED",3:"DISPLAY_UV",5:"DISPLAY_OV",8:"DISPLAY_EFUSE_RTN"}),
               "D1111": ("S5JHE3_A/H",{1:"DISPLAY_RECTIFIED",2:"DISPLAY_FUSED_RAW"})}
    for ref,(part,terms) in devices.items():
        if mpn(ref)!=part: raise ValueError(f"Unknown {ref} grade")
        check(ref,terms)
    groups = [(UP,("DISPLAY_RECTIFIED","DISPLAY_CTRL_UV","DISPLAY_CTRL_OV","DISPLAY_DIV_RTN","GND")),
              (DOWN,("DISPLAY_LIMITED","DISPLAY_UV","DISPLAY_OV","DISPLAY_EFUSE_RTN"))]
    for refs, nets in groups:
        for ref,left,right in zip(refs,nets,nets[1:]):
            check(ref,{1:left,2:right})
            if parts[ref].findtext("value").split()[0] != f"{PARTS[mpn(ref)][0]/1000:g}k":
                raise ValueError(f"Value and MPN disagree at {ref}")
    def limits(ref):
        value,ppm=PARTS[mpn(ref)]
        return [value*(1+s*(.001+ppm*100e-6)) for s in (-1,1)]
    uvov = {}
    for edge,band in EDGES.items():
        values = [input_voltage(edge,c,top,mid,r1+r2,iu,io)
                  for c,top,mid,r1,r2,iu,io in product(band,*map(limits,UP),(-1e-8,1e-8),(-1e-8,1e-8))]
        uvov[edge] = [min(values),max(values)]
    down = {k:[v["minus40_to_125C"]["min_V"],v["minus40_to_125C"]["max_V"]]
            for k,v in thresholds([PARTS[mpn(r)][0] for r in DOWN]).items()}
    power = json.loads((MODELS/"power-allocation.json").read_text())
    loads = feed(doc,power,path_ohm)["low_corner"]
    before = .078+PASS_R_HOT+path_ohm    # Includes all display copper as a conservative pre-IN allocation.
    display_a = loads["core_and_display"]["display_A"]
    recover = []
    for vmain, diode, initial in product((9.5,13.5,16.),(0.,.45,.95),("discharged","running")):
        rect = vmain-diode
        upstream = min(rect-uvov["uv_rise"][1],uvov["ov_fall"][0]-rect)
        downstream = min(rect-before*display_a-down["uv_rise"][1],down["ov_fall"][0]-rect)
        recover.append(dict(main_V=vmain, diode_drop_sensitivity_V=diode, initial=initial,
                            upstream_margin_V=upstream, efuse_margin_V=downstream,
                            static_return_pass=min(upstream,downstream)>0))
    fuse_amp = {"0885001.DR":1., "08851.25DR":1.25}
    fuses = {}
    for ref,load in (("F101",loads["core_and_display"]["core_A"]),("F1101",display_a)):
        rating=fuse_amp[mpn(ref)]
        fuses[ref]=dict(mpn=mpn(ref), modeled_load_A=load, rated_A=rating, limit_25C_A=.75*rating,
                        limit_85C_A=.71*rating, hot_margin_A=.71*rating-load)
    return dict(ltc4367_rectified_to_ground_V=uvov,tps26600_IN_to_RTN_V=down,return_cases=recover,
                static_coordination_margin_V=down["ov_rise"][0]-uvov["ov_rise"][1],
                fuses=fuses, divider_mpns={r:mpn(r) for r in (*UP,*DOWN)},
                gated_scope="Static threshold, separate local references and assumed diode/copper bounds. Initial-state rows share a DC end point. Actual temperatures, startup load, delay, overshoot, FET SOA, repeated fuse pulses and screen limits require correlation.")


if __name__ == "__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("xml",type=Path)
    p.add_argument("output",type=Path)
    p.add_argument("--baseline",action="store_true")
    a=p.parse_args()
    result=evaluate(ET.parse(a.xml))
    a.output.write_text(json.dumps(result,indent=2)+"\n")
    healthy=all(r["static_return_pass"] for r in result["return_cases"])
    hot=result["fuses"]["F1101"]["hot_margin_A"]>0
    if a.baseline:
        raise SystemExit(int(healthy or hot or abs(result["ltc4367_rectified_to_ground_V"]["ov_fall"][0]-15.256)>.002))
    raise SystemExit(int(not (healthy and hot and result["static_coordination_margin_V"]>0)))
