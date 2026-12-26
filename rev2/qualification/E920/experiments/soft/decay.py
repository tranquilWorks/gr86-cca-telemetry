"""Compare the shutter current and signed FB when the dump gets stronger."""
import csv
from pathlib import Path
import sys
from itertools import product
import math

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parents[1]/'launch_study'))
import plant


def rows():
    for r,c,ff,leak,hold,delay in product((.625,4.7,8.2,10.,12.,13.7,15.,16.,18.4,20.2,22.5),
                                         (49.528,172.802),(.2068,.2332),(0.,.0001),
                                         (11000.,12000.),(0.,300.)):
        powered=.085 if c<100 else 0.
        a=plant.timeline(0.,r,c,ff,[(delay,False),(hold,True)],port=powered,
                         leak=leak,hi=5355.4215,bottom=1013.131975)
        yield dict(ohm=r,cap_uF=c,ff_uF=ff,injection_A=leak,port_A=powered,
                   hold_us=hold,delay_us=delay,**a)


if __name__=='__main__':
    data=list(rows())
    assert len(data)==352
    for r in data:
        assert all(math.isfinite(float(x))for x in r.values())
    with open(sys.argv[1],'w',newline='')as f:
        w=csv.DictWriter(f,fieldnames=data[0],lineterminator='\n')
        w.writeheader()
        w.writerows(data)
    for r in data:
        if r['injection_A']==0. and r['ff_uF']==.2332 and r['delay_us']==300. and r['hold_us']==11000. and r['cap_uF']<100:
            print(r['ohm'],r['FB_min'],r['dump_peak_A'])
