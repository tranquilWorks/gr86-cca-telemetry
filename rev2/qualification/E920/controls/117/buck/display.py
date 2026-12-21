"""Cross warning overhead, display and converter demand at the loaded inlet."""
from concurrent.futures import ProcessPoolExecutor
from itertools import product
from pathlib import Path
import os
import sys
from enabled import install
from inlet import spice,write
from protection import follower


def trial(item):
    folder,i,demand,disp,monitor,sign=item
    f=follower(9.9 if sign>0 else 20.,1.,'junction',.8 if sign>0 else 2.4,
               30e-6,.10 if sign>0 else .04,.003 if sign>0 else .01)
    ov,values=install(f,(sign,-sign,-sign,-sign),2000*(1+.04*sign),680000*(1-.04*sign),-.2e-6*sign)
    rows,_,_=spice(folder/str(i),subset=(5,6,16,17,23),
                   power=demand*5.10/.80+.100,overlay=ov,monitor_mA=monitor,display_A=disp)
    return [dict(demand_A=demand,display_A=disp,monitor_mA=monitor,**values,**q)for q in rows]


def run(dest,folder):
    cases=[(folder,i,*q)for i,q in enumerate(product((.38,.930),(0.,.7,.9),(0.,1.),(-1,1)))]
    with ProcessPoolExecutor(max_workers=int(os.environ.get('EN_JOBS','2')))as pool:
        rows=[r for group in pool.map(trial,cases)for r in group]
    write(dest/'display-HOLD.csv',rows)


if __name__=='__main__':
    run(Path(sys.argv[1]),Path(sys.argv[2]))
