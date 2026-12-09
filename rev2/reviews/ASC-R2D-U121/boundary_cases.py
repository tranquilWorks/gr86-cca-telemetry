"""Reproduce the reviewed steady, high-line, shutdown and brownout waveforms."""
import csv
from itertools import product
import os
from pathlib import Path
import sys
from replay import E2, bind, read_csv, simulate

def run(xml,bom,engine,output):
    vals=bind(xml,bom)
    timing=read_csv(E2/"timing.csv")
    startup=read_csv(E2/"uvlo.csv")
    rows=[]
    for i,volts,dt in ((211,16,5),(195,16,.625),(64,8,.625),(195,20.39521,.625),(211,20.39521,.625)):
        case=timing[i-2] | dict(source_V=volts,dt_ns=dt)
        env=os.environ | dict(U121_WAVE=str(output.parent/f"timing-{i}-{volts}V-{dt}ns.csv"))
        rows.append(dict(source="timing",line=i,feed_V=volts,ramp_ms="",load_A="") | simulate(engine,vals,case,env))
    for i,floor,ramp,load in product((2,17,1026,1041,2018,2033),(0,6,6.5,7,7.5,7.9,8,9.5),(0,1,10),(.15,.99)):
        case=startup[i-2] | dict(source_V=16,step_A=.99)
        env=os.environ | dict(U121_SAG=str(floor),U121_RAMP_MS=str(ramp),U121_SAG_LOAD=str(load))
        if floor==7.5 and ramp==1 and load==.99:
            env["U121_WAVE"]=str(output.parent/f"sag-{i}-7.5V.csv")
        rows.append(dict(source="uvlo",line=i,feed_V=floor,ramp_ms=ramp,load_A=load) | simulate(engine,vals,case,env))
    with output.open("w",newline="") as stream:
        keys=list(dict.fromkeys(k for row in rows for k in row))
        w=csv.DictWriter(stream,keys,lineterminator="\n")
        w.writeheader()
        w.writerows(rows)
if __name__=="__main__":
    run(*[Path(x).resolve() for x in sys.argv[1:]])
