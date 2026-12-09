"""Screen projected passive substitutions while keeping the measured 10 µH winding bound in the fitted run."""
import csv
from concurrent.futures import ThreadPoolExecutor
from itertools import product
from pathlib import Path
import sys
from replay import E2,bind,read_csv,simulate

def run(xml,bom,engine,output):
    values=bind(xml,bom)
    timing=read_csv(E2/"timing.csv")
    uvlo=read_csv(E2/"uvlo.csv")
    trials=[]
    for ron,inductance,i in product([14700,16200,16900,17100,17200,17300,17400],[1,2.2,4.7,10,22],[64,195]):
        trials.append(("timing",i,ron,inductance,.47,2.5))
    for ron,feed,i in product([17100,17200,17300],[.01,.033,.047,.10],[64,195]):
        trials.append(("timing",i,ron,10,feed,.625))
    for feed,dt in product([.01,.02,.03,.033,.047],[5,2.5,.625]):
        trials.append(("uvlo",1757,17200,10,feed,dt))
    def evaluate(trial):
        suite,i,ron,coil,feed,dt=trial
        case=(uvlo if suite=="uvlo" else timing)[i-2] | dict(dt_ns=dt)
        trial_values=values | dict(R121=ron,L121=coil*1e-6,R110=feed)
        return dict(suite=suite,input_line=i,R121_ohm=ron,L_uH=coil,R110_ohm=feed,dt_ns=dt) | simulate(engine,trial_values,case)
    with ThreadPoolExecutor(4) as pool,output.open("w",newline="") as stream:
        rows=list(pool.map(evaluate,trials))
        w=csv.DictWriter(stream,rows[0].keys(),lineterminator="\n")
        w.writeheader()
        w.writerows(rows)
if __name__=="__main__":
    run(*(Path(x).resolve() for x in sys.argv[1:]))
