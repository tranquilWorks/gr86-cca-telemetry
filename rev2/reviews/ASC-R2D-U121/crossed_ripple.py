"""Cross EN, feedback timing and losses at the low-line boundary, then refine the limiting CCM case."""
import csv
from concurrent.futures import ThreadPoolExecutor
from itertools import product
import os
from pathlib import Path
import sys
from replay import E2,bind,read_csv,simulate

def run(xml,bom,engine,output):
    base=read_csv(E2/"uvlo.csv")[0]
    values=bind(xml,bom)
    cases=[(*x,5) for x in product([6.18,6.25,6.5,7.5,8],[1.181,1.218],[.15,.4],[.45,.9],[.85,1.15])]
    cases.extend((6.25,1.218,.4,.45,.85,dt) for dt in (2.5,1.25,.625))
    def one(params):
        floor,reference,switch,diode,scale,dt=params
        case=base | dict(source_V=16,step_A=.99,reference_V=reference,switch_ohm=switch,diode_V=diode,
                         ton_scale=scale,dt_ns=dt,coil_DCR_ohm=.024605625,RA_sign=1,CA_sign=1,CB_sign=-1)
        env=os.environ | dict(U121_SAG=str(floor),U121_RAMP_MS="1",U121_SAG_LOAD=".99")
        if dt==.625:
            env["U121_WAVE"]=str(output.parent/"limiting-ripple.csv")
        result=simulate(engine,values,case,env)
        return dict(floor_V=floor,reference_V=reference,switch_ohm=switch,diode_V=diode,
                    timing_scale=scale,dt_ns=dt) | result
    with ThreadPoolExecutor(4) as pool,output.open("w",newline="") as f:
        rows=list(pool.map(one,cases))
        w=csv.DictWriter(f,rows[0].keys(),lineterminator="\n")
        w.writeheader()
        w.writerows(rows)
if __name__=="__main__":
    run(*(Path(x).resolve() for x in sys.argv[1:]))
