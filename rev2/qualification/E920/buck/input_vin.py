"""Stamp native eight-terminal VIN resistances into the nonlinear input replay."""
from concurrent.futures import ThreadPoolExecutor
from itertools import product
import os
from pathlib import Path
import sys
import numpy as np

import inlet,vin_route as model
from input_check import read
from input_derate import bias,GATE
from inlet import write,require


def terminals(folder,label):
    raw=read(folder/'pwm-mesh-HOLD.csv')
    data={(r['A'],r['B']):float(r['mOhm'])*.001 for r in raw if r['case']==label and r['source']=='R110.2'}
    require(len(data)==64,'VIN positive matrix')
    keys=list(model.PORT)
    matrix=np.array([[data[a,b]for b in keys]for a in keys])
    require(np.max(np.abs(matrix-matrix.T))<1.e-9 and np.linalg.eigvalsh(matrix).min()>0,'passive VIN matrix')
    matrix=.5*(matrix+matrix.T)
    y=np.linalg.inv(matrix)
    require(np.max(abs(np.matmul(matrix,y)-np.identity(len(matrix))))<1.e-9,'ill conditioned VIN matrix')
    return y


def stamp(admittance,scale):
    nodes=tuple(model.PORT.values())
    # Drive is the voltage reference of this reciprocal 8-port,
    # independent of the board's ground terminal.
    return '\n'.join(f'Gmatrix{i}_{j} {node} drive {voltage} drive {admittance[i,j]/scale:.14g}'
             for i,node in enumerate(nodes)for j,voltage in enumerate(nodes))


def run(dest,work,pilot=False,only=None):
    labels=('fine',)if pilot else ('fine','process')
    if only:
        require(only in labels,'unknown route')
        labels=(only,)
    rows=[]
    old=model.build
    levels=model.WATCH
    try:
        model.WATCH=(6.780109979510042,6.520934657162)
        with bias(*GATE):
            for label in labels:
                y=terminals(dest,label)
                def source(case,scale,cold,shape):
                    s=old(case,scale,cold,shape)
                    require(s.count('Rmesh0 ')==1 and s.count('Rsignal tap 0 192k')==1 and
                         s.count('0.001*clip(v(VIN5)/3.5')==1,'monitor and rail')
                    a=s.index('Rmesh0 ')
                    b=s.index('Rsignal tap 0 192k')
                    # Include the full auxiliary burden separately from the
                    # now explicit input divider. Retain both feed losses.
                    s=s[:a]+stamp(y,scale)+'\n'+s[b:]
                    return s.replace('Rsignal tap 0 192k','Rsignal tap im_mid 100k\nR819 im_mid imon 10k\nR813 imon mon_return 10k\nR821 mon_return 0 14.3\nCreturn mon_return 0 1.5p\nCwire im_mid 0 1p\nCmon imon 0 25p').replace(
                         '0.001*clip(v(VIN5)/3.5','0.001084*clip(v(VIN5)/3.5')
                model.build=source
                tests=product((.5,1.,1.1)if not pilot else(1.,),(False,True),(
                      (12.6,'cold',6.3,.35,1,.125),(12.6,'cold',7.3,1.56,1,.5),
                      (12.6,'cold',6.3,.35,0,.125),(15.9,'low',6.3,.35,0,.125)),(0,95)if not pilot else (0,))
                callers=[(i,q,work/label)for i,q in enumerate(tests)]
                with ThreadPoolExecutor(max_workers=min(4,int(os.environ.get('SD_JOBS','2'))))as pool:
                    for r in pool.map(model.single,callers):
                        rows.append(dict(matrix=label,monitor_mA=1.084,explicit_ohm=120014.3,mid_pF=1,input_pF=25,
                             late_warning_V=model.WATCH[0],low_logic_warning_V=model.WATCH[1],**r))
    finally:
        model.build=old
        model.WATCH=levels
    write(work/('watch-vin-'+only+'-HOLD.csv')if only else dest/'watch-vin-route-HOLD.csv',rows)
    print('VIN',len(rows),min(r['warning_spare_us']for r in rows),
          min(r['low_logic_spare_us']for r in rows))


if __name__=='__main__':
    run(Path(sys.argv[1]),Path(sys.argv[2]),sys.argv[3:]==['pilot'])
