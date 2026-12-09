"""Try alternate passive distributions using the sensor_loop.py 2.5 kHz decks."""
import argparse
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
import csv
from itertools import product
import os
from pathlib import Path
import re
import subprocess
from tempfile import TemporaryDirectory


def simulate(job):
    (reg,switched,port,series),deck=job
    edge,fraction,_,_,_,_=deck.stem.split("-")
    fraction=float(fraction)
    text=deck.read_text()
    for name,value in (("Creg",reg),("Cef",switched),("Crail",port)):
        text,count=re.subn(r"^("+name+r" \w+ 0 )\S+",lambda m:m[1]+str(value*1e-6*fraction),text,flags=re.M)
        if count!=1:raise ValueError(f"Missing {name} in source deck")
    text=re.sub(r"^Rs ef rail .*",f"Rs ef rail {series+.017997}",text,flags=re.M)
    before=.075 if edge=="release" else 0.
    text=re.sub(r"^(Crail .* IC=)([\d.]+)",lambda m:m[1]+str(float(m[2])+before*(.303-series)),text,flags=re.M)
    with TemporaryDirectory() as tmp:
        model=Path(tmp)/"trial.cir";model.write_text(text)
        run=subprocess.run([os.environ.get("NGSPICE","ngspice"),"-b",model],capture_output=True,text=True,check=True)
    values={k:float(v) for k,v in re.findall(r"^(vmin|vmax)\s*=\s*([-0-9.eE+]+)",run.stdout,re.M)}
    return (reg,switched,port,series),(values["vmin"],values["vmax"])


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("source_decks",type=Path);p.add_argument("csv",type=Path)
    a=p.parse_args();decks=sorted(a.source_decks.glob("*-2500-*-1.cir"))
    if len(decks)!=16:raise ValueError("Run tools/sensor_loop.py to generate the 16 source decks")
    jobs=[(vals,deck) for vals in product((76.1,151.,220.,302.),(66.01,141.,201.,300.),(22.,47.),(.02,.1,.303))
          if sum(vals[:3])<=390 for deck in decks]
    groups=defaultdict(list)
    with ThreadPoolExecutor(max_workers=4) as pool:
        for key,limits in pool.map(simulate,jobs):groups[key].append(limits)
    with a.csv.open("w",newline="") as target:
        w=csv.writer(target,lineterminator="\n")
        w.writerow(["reg_uF","efuse_output_uF","port_uF","series_ohm","min_V","max_V","span_V","centering_shift_V"])
        for key,observations in sorted(groups.items()):
            lo=min(x[0] for x in observations);hi=max(x[1] for x in observations)
            w.writerow([*key,lo,hi,hi-lo,5-(lo+hi)/2])


if __name__=="__main__":main()

