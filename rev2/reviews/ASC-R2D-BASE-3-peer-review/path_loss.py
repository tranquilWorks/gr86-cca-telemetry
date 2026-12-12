"""Observe where EN changes originate and test a loss budget, not a replacement FET."""
import csv
from concurrent.futures import ProcessPoolExecutor
from itertools import product
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

import numpy as np
from replay_front import original, model, directions


def run(case):
    label, r135, fall, rise, v, direction, budget = case
    harness = .10 if label=='loom_trial' else .25
    deck = original((v, .99, harness, 1, direction))
    for key,value in [
        ('R135 RELEASE SENSE 1.5Meg', f'R135 RELEASE SENSE {r135}k'),
        ('Vt=-.40275 Vh=.00275', f'Vt=-{(fall+rise)/2000:.9g} Vh={(rise-fall)/2000:.9g}'),
        ('.tran 5u 200m 0 5u', '.tran 1u 200m 0 1u'),
        ('i(vsense)', 'i(vsense) v(input_uv) v(allow) v(sense) v(release)'),
        ('Rq101 qsrc PROTECTED_12V {0.075*RDS_SCALE}', f'Rq101 qsrc PROTECTED_12V {budget}m')]:
        assert deck.count(key)==1
        deck=deck.replace(key,value)
    with TemporaryDirectory() as td:
        d = Path(td)
        (d/'test.cir').write_text(deck)
        subprocess.run([model.ng,'-b','test.cir'],cwd=d,capture_output=True,check=True,timeout=90)
        a=np.loadtxt(d/'trace.dat',skiprows=1)
    assert a[-1,0] >= .199999 and a.shape[1]==14
    hold=a[(a[:,0]>=.110)&(a[:,0]<.140)]
    edges=lambda y: int(np.count_nonzero(np.diff(y.astype(int))))
    return (label, r135, fall, rise, v, direction, harness, budget,
        min(hold[:,10]), min(hold[:,11]), edges(hold[:,13]>1), edges(hold[:,7]>.5),
        min(hold[:,5]), max(hold[:,5]), min(hold[:,6]), max(hold[:,6]),
        min(hold[:,8]), max(hold[:,8]), min(a[a[:,0]>=.180,8])>4.9)


if __name__ == '__main__':
    jobs=[('control',1500,400,405.5,8.26,'falling',250.5),
          ('R135_high',1515,400,405.5,8.26,'falling',250.5),
          ('min_hys',1500,400,402,8.20,'falling',250.5)]
    jobs += [('path_trial',1534,400,402,v,d,100)
        for v,d in product((8.05,8.10,8.15,8.18,8.19,8.20,8.21,8.23,8.25,8.26,8.30),directions)]
    jobs += [('loom_trial',1534,400,402,v,d,250.5)
        for v,d in product((8.05,8.10,8.15,8.18,8.19,8.20,8.21,8.23,8.25,8.26,8.30),directions)]
    jobs += [('stress_control',1534,400,402,v,d,250.5)
        for v,d in product((8.20,8.23,8.25),directions)]
    w=csv.writer(sys.stdout,lineterminator='\n')
    w.writerow('test R135_kohm fall_mV rise_mV battery_V direction harness_ohm Rq101_mohm U101_UV_min_V allow_min release_edges active_edges VIN_min_V VIN_max_V EN_min_V EN_max_V approx_rail_min_V approx_rail_max_V restored'.split())
    with ProcessPoolExecutor(6) as ex:
        for r in ex.map(run,jobs):
            w.writerow(r)
            sys.stdout.flush()
