"""Enforce legacy instantaneous VIN tests separately from warning timing."""
from functools import partial
from pathlib import Path
import sys
import numpy as np
import input_edges as edge
import input_watch as watch
from inlet import require


def run(dest):
    require(np.__version__=='2.2.4' and sys.version_info[:3]==(3,13,5),'pinned numerical tools')
    with watch.alarm(watch.LEGS):
        _,late,_=watch.warning(watch.LEGS)
        _,_,early=watch.warning(watch.LEGS,3.46)
        _,abuse,_=watch.warning(watch.LEGS,3.)
        ratio=1.+watch.LEGS[0][0]/watch.LEGS[1][0]
        use=partial(edge.solve,warning_ratio=ratio,warning_upper=early)
        main,low,controls=edge.produce(dest,compute=use,demand=.870695775,
            low_lines=edge.LOW+(late,abuse),prefix='watch')
        for tag,rows in [('service',main),('near UV',low),('controls',controls)]:
            print(tag,len(rows),'instantaneous misses',
                  [sum(float(r[k])<0 for r in rows)for k in
                    ('rise_margin','fall_margin','peak16_spare_mV','return_rec_mV','return_abs_mV')])


if __name__=='__main__':run(Path(sys.argv[1]))
