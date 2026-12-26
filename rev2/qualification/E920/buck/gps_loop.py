"""Directed independent C408 and C411 extremes on the routed AC circuit."""
import csv
from itertools import product
from pathlib import Path
import shutil
import sys
from tempfile import TemporaryDirectory
from inlet import HERE,write,require


def read(name):
    with (HERE/name).open() as f:
        return list(csv.DictReader(f))


def probes(width):
    bank=[r for r in read('pwm'+width+'-network-HOLD.csv')
          if r['matrix']=='hot' and r['kind']=='connected' and r['stress']in('base','swapped-C408')]
    require(bank,'connected AC coverage')
    selected=set()
    for metric,sign in (('PM_deg',1),('clockwise_dB',1),('fc_over_fsw',-1),('min_distance',1)):
        cases=[r for r in bank if r[metric] and int(r['index'])not in selected]
        index=int(min(cases,key=lambda r:sign*float(r[metric]))['index'])
        selected.add(index)
        yield metric,index


def corners(width):
    cap=(7.70,34.32)
    for (metric,i),r,c1,c2,e1,e2,ls in product(probes(width),
            (2.9,2.97,3.,3.70,3.90),cap,cap,(.002,.120),(.002,.180),(2.,16.)):
        yield dict(heavy_width=width or '90',driven_by=metric,index=i,R415=r,
                C408_uF=c1,C411_uF=c2,ESR408=e1,ESR411=e2,L411_nH=ls)


def generate():
    import input_network as circuit
    import loop
    from installed import passes
    for width in ('80',''):
        with TemporaryDirectory() as tmp:
            root=Path(tmp)
            for k in ('native','terminals','returns'):
                shutil.copyfile(HERE/('pwm'+width+'-'+k+'-HOLD.csv'),root/('pwm-'+k+'-HOLD.csv'))
            p=circuit.Ports(root,'hot')
            orig=loop.plant
            try:
                loop.plant=p.plant
                for task in corners(width):
                    tag,ff,bank,esr,g,fs,tau,gain,delay=circuit.grid()[task['index']]
                    require(tag=='connected' and g is not None,'detached load')
                    b=list(bank)
                    require(b[5] in (8.127,36.2232),'upstream ceramic')
                    b[5]=7.777 if b[5]==8.127 else 34.6632
                    p.extra_gps=task['C411_uF'],task['ESR411'],task['L411_nH']
                    b.extend([task['C408_uF'],task['R415'],task['ESR408']])
                    args=(ff,tuple(b),esr,g,fs,tau,gain,delay)
                    row=loop.measure(*args)
                    row['RHP_at_plus6dB']=loop.contour(p.plant(*args),fs,scale=10**.3)[1]
                    yield dict(**task,**row,within=passes(row))
            finally:
                loop.plant=orig


def inspect(rows):
    import installed
    require(len(rows)==1280,'GNSS AC count')
    wanted=[q for w in ('80','')for q in corners(w)]
    require(len(wanted)==len(rows),'grid coverage')
    for expected,r in zip(wanted,rows,strict=True):
        for k,v in expected.items():
            require(r[k]==v if type(v)==str else float(r[k])==v,'GNSS loop input '+k)
        require(installed.passes(r) and r['within']=='True','GNSS loop failure')


def quick():
    rows=read('sensor-gps-loop-HOLD.csv')
    inspect(rows)
    for k,bad in (('PM_deg','44.99999'),('RHP_at_plus6dB','1'),
                    ('ESR411','0.117'),('R415','3.3')):
        try:
            inspect([dict(rows[0],**{k:bad}),*rows[1:]])
        except ValueError:
            continue
        raise ValueError('missed GPS loop mutation '+k)
    print('1280 split GNSS AC cases',min(float(q['PM_deg'])for q in rows),
          min(float(q['clockwise_dB'])for q in rows if q['clockwise_dB']))


if __name__=='__main__':
    require(sys.argv[1:]in ([],['--write']),'options')
    with TemporaryDirectory() as tmp:
        path=Path(tmp)/'sensor-gps-loop-HOLD.csv'
        write(path,list(generate()))
        out=HERE/path.name
        if sys.argv[1:]:shutil.copyfile(path,out)
        require(path.read_bytes()==out.read_bytes(),'GPS loop drift')
    quick()
