"""Slow TPS26600 output ramp, precharge, and compiled pressure-validity checks."""
import argparse
import csv
from itertools import product
import json
from pathlib import Path
import subprocess
import tempfile
from xml.etree import ElementTree
from sensor_screen import HERE,banks

def bounds(top,upper,lower):
    # 0.1% and 25 ppm/K over 100 K per divider part; include 100 nA pin current.
    error=.001+.000025*100
    return [v*(1+top*(1+sign*error)/(10000*(1-sign*error)))+sign*100e-9*top*(1+sign*error)
            for sign,v in ((-1,lower),(1,upper))]

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("netlist",type=Path);p.add_argument("csv",type=Path);args=p.parse_args()
    doc=ElementTree.parse(args.netlist)
    parts={c.get("ref"):c.findtext("value").split()[0] for c in doc.findall("components/comp")}
    if [parts[r] for r in ("R501","R502","R503","R504","R505","C501")]!=["27.4k","10k","36.5k","10k","120k","47u"]:
        raise ValueError("Unknown protection configuration")
    base=banks(doc)
    copper=json.loads((HERE/"copper.json").read_text())["sensor_forward"]
    ret=max(v["ohm_at_100C"] for name in ("returns-010","returns-015") for v in json.loads((HERE/(name+".json")).read_text())["ports"].values())
    rows=[]
    with tempfile.TemporaryDirectory() as tmp:
        exe=Path(tmp)/"pressure"
        subprocess.run(["c++","-O2","-std=c++17",HERE/"pressure_start.cpp","-o",exe],check=True)
        for fraction,drive,gain,bulk,sign,load,precharge in product((.35,1.2),(4.,5.5),(23.75,25.5),(160,264),(-1,1),(0.,.075),(0.,2.5,4.8)):
            slope=drive*gain/(47*fraction)
            cdown=1.2*(base["OIL_EFUSE_OUT"]+base["OIL_5V"])+bulk*1e-6
            current=load+cdown*slope
            rt=4990*(1+sign*.0006)+360*(1+sign*.002)
            rb=1000*(1-sign*.0012)+14.3*(1-sign*.0035)
            raw=.8*(1+sign*.01)*(1+rt/rb)+sign*100e-9*rt
            connector=raw-load*(copper["feed_ohm_100C"]+.25+copper["post_efuse_ohm_100C"]+.0202+max(copper["port_ohm_100C"].values())+ret)
            data=subprocess.check_output([exe,str(slope),str(precharge),str(connector)],text=True).split()
            rows.append(dict(timer_fraction=fraction,drive_uA=drive,gain=gain,bulk_uF=bulk,corner=sign,
                load_mA=load*1000,initial_V=precharge,slope_V_s=slope,ramp_current_mA=current*1000,
                reg_V=raw,final_board_V=connector,ramp_s=max(0.,connector-precharge)/slope,
                first_valid_ms=int(data[0]),invalid_pressure_leaks=int(data[1]),restored=int(data[2])))
    with args.csv.open("w",newline="") as out:
        w=csv.DictWriter(out,fieldnames=rows[0],lineterminator="\n");w.writeheader();w.writerows(rows)
    print(json.dumps(dict(rows=len(rows),maximum_ramp_mA=max(r["ramp_current_mA"] for r in rows),
        longest_ramp_s=max(r["ramp_s"] for r in rows),latest_valid_after_enable_ms=max(r["first_valid_ms"] for r in rows),
        invalid_pressure_leaks=sum(r["invalid_pressure_leaks"] for r in rows),restored=sum(r["restored"] for r in rows),
        UV_enable_V=bounds(27400,1.225,1.175),OV_trip_V=bounds(36500,1.225,1.17)),indent=2))
    return int(any(r["ramp_current_mA"]>=80 or r["invalid_pressure_leaks"] or r["restored"]!=4 for r in rows))

if __name__=="__main__":
    raise SystemExit(main())
