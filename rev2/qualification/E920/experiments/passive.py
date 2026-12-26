"""Independent passive stamping of the sensor trial and the issued circuit.

The multi-terminal foil matrices are in milliohms. Rebuild a passive
resistor subnetwork per net, with its original source as a free node.
Do not connect the PS/SYNC pad to SPICE ground. Use U1401.10 for the
converter output current and U1401.4 for the differential FB measurement.
"""
from collections import defaultdict
import csv
from functools import lru_cache
from itertools import combinations, product
import json
import math
from pathlib import Path
import sys

import numpy as np

HERE=Path(__file__).resolve().parent
E=HERE.parent
sys.path[:0]=[str(E/'buck'),str(E/'design')]
import port_path as path

MODES=('nominal','fine','grid')
FOOT='SENSOR_DUMP_FOOT'
BASIC=('EXC_FB','EXC_DIV_TOP','EXC_DIV_BOT','SENSOR_REG','OIL_EFUSE_OUT',
       'OIL_5V','/Sensor_Supply/Sensor_Recovery/SENSOR_BLEED','GND')
AG='U1401.4'
PG='U1401.10'
BRANCH=('R1410','R1411')


def node(pin):
    return '0' if pin==PG else 'p'+pin.replace('.','_').lower()


def read(p):
    with p.open(newline='')as f:
        return list(csv.DictReader(f))


def reduce_net(net,rows,mode):
    """Recover all terminal voltages for every original 1 A test."""
    source,={r['source']for r in rows}
    terms=sorted({r['pin'] for r in rows})
    n=len(terms)
    assert n and len(rows)==n*n and source not in terms
    assert all(0<float(r['err_A'])<1.e-8 and int(r['iterations'])>0 and
               r['case']==mode and r['net']==net for r in rows)
    pairs={(r['pin'],r['other']):float(r['transfer_mOhm']) for r in rows}
    raw=np.array([[pairs[a,b]for b in terms]for a in terms])
    reciprocal=np.max(abs(raw-raw.T))
    matrix=path.symmetric(raw,1e-5)
    # Admittance of the source-referenced block. Restore the arbitrary
    # common-mode degree of freedom by imposing zero row and column sums.
    y=np.linalg.inv(matrix*.001)
    z=np.vstack([np.eye(n),-np.ones((1,n))])
    graph=z@y@z.T
    shunts=[]
    terminals=terms+[source]
    check=np.zeros_like(graph)
    for i,j in combinations(range(n+1),2):
        g=-.5*(graph[i,j]+graph[j,i])
        if g>1.e-10:
            shunts.append((terminals[i],terminals[j],1./g))
            check[i,i]+=g
            check[j,j]+=g
            check[i,j]-=g
            check[j,i]-=g
    modeled=np.linalg.inv(check[:-1,:-1])*1000.
    err=float(abs(modeled-raw).max())
    assert err<1.e-5,(mode,net,'failed passive restamp',err)
    return terminals,shunts,dict(mode=mode,net=net,n=n,branches=len(shunts),
                                asym_mOhm=reciprocal,error_mOhm=err,
                                max_self_mOhm=raw.diagonal().max())


def matrixfile(folder,issued,mode,array=False,candidate=False):
    assert not (issued and array) and (not candidate or issued)
    tag='candidate' if candidate else 'array' if array else 'board' if issued else 'trial'
    return folder/f'{tag}-{mode}-HOLD.csv'


@lru_cache(None)
def unpack(folder,issued,mode,array=False,candidate=False):
    rows=read(matrixfile(folder,issued,mode,array,candidate))
    groups=defaultdict(list)
    for r in rows:
        groups[r['net']].append(r)
    assert set(groups)==set(BASIC).union([] if issued else [FOOT])
    copper=[]
    counts=[]
    sites=set()
    for net in sorted(groups):
        terms,conductors,info=reduce_net(net,groups[net],mode)
        assert sites.isdisjoint(terms)
        sites.update(terms)
        copper.extend(conductors)
        counts.append(dict(issued=issued,array=array,candidate=candidate,**info))
    assert {AG,PG,'U1401.1','U1401.8','C1409.1','C1409.2','R1404.2','R1401.1'}<=sites
    assert ('C1416.2' in sites)==(not issued)
    for p in ('C1417.2','C1418.1'):
        assert (p in sites)==array
    return sites,copper,counts


def impedance(rows,net,a,b):
    selected=[r for r in rows if r['net']==net]
    source,={r['source']for r in selected}
    grid={(r['pin'],r['other']):float(r['transfer_mOhm']) for r in selected}
    def value(i,j):
        return 0. if source in (i,j) else grid[i,j]
    return value(a,a)+value(b,b)-value(a,b)-value(b,a)


def lamp(rows):
    z=lambda net,a,b:impedance(rows,net,a,b)
    foot_a=z(FOOT,'Q1402.2','R1410.1')
    foot_b=z(FOOT,'Q1402.2','R1411.1')
    sense=z(FOOT,'R1404.2','R1410.1')
    leg=z(FOOT,'R1410.1','R1411.1')
    reg=z('SENSOR_REG','U1401.8','R1401.1')
    byp=z('SENSOR_REG','U1401.8','C1416.1')
    lower=z('EXC_DIV_BOT','R1403.2','R1404.1')
    assert min(foot_a,foot_b,sense,leg,reg,byp,lower)>0.
    return dict(mode=rows[0]['case'],lead1_mOhm=foot_a,lead2_mOhm=foot_b,
                sense_mOhm=sense,top_bridge_mOhm=leg,pickup_mOhm=reg,
                shunt_mOhm=byp,lower_mOhm=lower,
                vs_50mOhm=50.-max(foot_a,foot_b),
                max_copper_mV_at_277mA=.277*max(foot_a,foot_b))


@lru_cache(None)
def coupling(mode):
    # The oil bus inductance topology is unchanged on the new drawing.
    # Re-solve it from both extractions on every deep replay.
    code='fine' if mode in ('fine','thin') else 'nominal'
    rows=read(E/'buck/sensor-term-matrix-HOLD.csv')
    vals={(r['drive'],r['read']):float(r['L_nH']) for r in rows
          if r['case']==code and not float(r['manual_nH_mm'])}
    assert len(vals)==len(path.ENDS)**2
    return path.symmetric(np.array([[vals[a,b]for b in path.ENDS]for a in path.ENDS]))


def check_graph(file):
    board=json.loads(file.read_bytes())
    for stack,mode in (('nominal','nominal'),('7628B','fine')):
        result=path.graph(board,stack,0.)
        diff=abs(result-coupling(mode)).max()
        assert diff<1.e-6,(stack,diff)
        print('Printed oil distribution',stack,'maximum difference nH',diff,flush=True)


def render(rows):
    import io
    rows=list(rows)
    assert rows
    out=io.StringIO()
    writer=csv.DictWriter(out,list(rows[0]),lineterminator='\n')
    writer.writeheader()
    for row in rows:
        writer.writerow({k:format(v,'.12g') if isinstance(v,float)else v for k,v in row.items()})
    return out.getvalue()


def summarize(folder):
    restamp=[result for issued,array,candidate in ((True,False,False),(False,False,False),
                                             (False,True,False),(True,False,True))
              for mode in (MODES if issued or array else (*MODES,'thin','wide'))
              for result in unpack(folder,issued,mode,array,candidate)[2]]
    foot=[dict(array=array,**lamp(read(matrixfile(folder,False,m,array))))
          for array in (True,False) for m in (MODES if array else (*MODES,'thin','wide'))]
    return {'restamp':restamp,'foot':foot}
