"""Recheck both RUN returns and the two moved enable returns in the bypass trials."""
from pathlib import Path
import csv
import io
from hashlib import sha256
import json
from itertools import product
import sys
import tempfile
import subprocess
import os
from ten_stage import GEO,HERE,E
from pair_native import IDENTITY as PAIR
from precision_native import IDENTITY as PRECISION
sys.path[:0]=[str(E/'auxiliary'),str(E/'design')]
import run_cross as run

NEW=(('ISO','GND','U152.5','R163.2',(28,-12,48,12),.080,.065),
     ('LDO','GND','U405.2','C409.2',(40,-13,61,2),.080,.065))
CONTACTS=run.CONTACTS+NEW


def points(tag,path):
    import foil
    raw=path.read_bytes()
    identity=sha256(raw).hexdigest()
    assert identity=={'mixed':GEO,'paired':PAIR,'precision':PRECISION}[tag]
    board=json.loads(raw)
    ports=list(run.PORTS)+(['C184.1'] if tag=='paired' else [])
    assert set(ports)|{'C162.1'}=={p['ref']+'.'+p['num']for p in board['p'] if p['n']=='3V3_VIN'}
    with tempfile.TemporaryDirectory() as d:
        solver=Path(d)/'foil'
        subprocess.run([os.environ.get('CXX','g++'),'-O3','-std=c++17','-ffp-contract=off',
                        E/'design/foil.cpp','-o',solver],check=True)
        for kind,net,source,pin,window,h,k in CONTACTS+(
                ('transfer','3V3_VIN','C162.1','R164.1',None,.06,.05),):
            box=foil.box(*window) if window else None
            if window:
                for req in source,pin:
                    pad,=[p for p in board['p'] if p['ref']+'.'+p['num']==req]
                    assert box.buffer(-1.).contains(foil.Point(pad['xy']))
            probes=ports if kind=='transfer' else [pin]
            for pitch,phase in ((h,0.),(k,.37)):
                m,edges=foil.mesh(board,net,source,probes,h=pitch,temp=125,corner=True,
                  stack='7628B',track_width=.80,offset=phase,clip=box)
                R,info=foil.solve(solver,m,edges,len(probes),runs=(0,))
                print(tag,kind,pitch,R[0,0],flush=True)
                for j,q in enumerate(probes):
                    yield dict(trial=tag,route=kind,net=net,source=source,sense=q,pitch_mm=pitch,
                        offset=phase,nodes=m,edges=len(edges),mOhm=format(R[0,j],'.9g'),geometry=identity)


def table(r):
    out=io.StringIO()
    w=csv.DictWriter(out,fieldnames=list(r[0]),lineterminator='\n')
    w.writeheader()
    w.writerows(r)
    return out.getvalue().encode()


IDENTITIES={'mixed':GEO,'paired':PAIR,'precision':PRECISION}


def observations(tag):
    with (HERE/(tag+'-enable-HOLD.csv')).open() as f:
        rows=list(csv.DictReader(f))
    assert all(r['trial']==tag and r['geometry']==IDENTITIES[tag] for r in rows)
    ports=list(run.PORTS)+(['C184.1'] if tag=='paired' else [])
    assert len(rows)==2*(len(CONTACTS)+len(ports))
    peak={}
    for name,net,src,probe,clip,h,k in CONTACTS+(
            ('transfer','3V3_VIN','C162.1','R164.1',None,.060,.050),):
        for pin in (ports if name=='transfer' else [probe]):
            test=[r for r in rows if r['route']==name and r['source']==src and
                  r['net']==net and r['sense']==pin]
            assert [(float(q['pitch_mm']),float(q['offset'])) for q in test]==[(h,0.),(k,.37)]
            assert all(0.<float(q['mOhm']) and int(q['nodes'])>1000 for q in test)
            peak[pin if name=='transfer' else name]=max(float(q['mOhm']) for q in test)
    assert max(peak[p] for p in ports)<=1.01*peak['feed']
    peak['other']=max(peak[p] for p in ports[3:])
    return peak


def replay(tag):
    # Hold every imposed starting voltage and load from the 5,040
    # issued controls constant. Only the copper changes in this comparison.
    from math import exp
    from functools import lru_cache
    with (E/'auxiliary/RUN-separate-HOLD.csv').open() as f:
        cases=list(csv.DictReader(f))
    assert len(cases)==5040
    links=observations(tag)
    bias=lru_cache(maxsize=None)(run.bias)
    results=[]
    for row in cases:
        case=row['case']
        v,scale,amps,level,src,load=(float(row[key]) for key in
                ('Y_cap_V','scale','GND_A','V3_V','extra_uA','other_Y_A'))
        def drop(key):return .001*scale*amps*links[key]
        pin,gate=bias(src*1.e-6,level,drop('EN'),row['high_Z']=='True')
        delta={'pinned50mV':.05,'plus15mV':.015+drop('signal'),'copper':drop('signal')}[case]
        conductance=2.e-8+min(2.,.000625*exp((gate+delta-.4)/.035))
        rg=run.CONFIG[3]*1.0125
        gain=1./(1.+conductance*rg)
        demand=(2.50+drop('FET'))/gain+11.e-6*rg-drop('FET')
        pos=.001*scale*(.0012*links['feed']+.001*links['R160.1']+
                        .525*links['R415.1']+load*links['other'])
        y=v-pos-drop('return')
        gain_room=1.e3*(y-demand)*gain
        results.append(dict(case=case,storage=row['storage'],service=src==50. and amps<=4.25,
                    pin=pin,micro=conductance*1e6,room=gain_room,source=1.e3*(y-2.738),
                    shift=gain_room-float(row['Q152_spare_mV'])))
    for case,storage,service in product(('copper','plus15mV','pinned50mV'),
            sorted({d['storage'] for d in results}),(True,False)):
        grp=[d for d in results if d['case']==case and d['storage']==storage and d['service']==service]
        room=min(d['room'] for d in grp)
        source=min(d['source'] for d in grp)
        peak=max(d['pin'] for d in grp)
        leakage=max(d['micro'] for d in grp)
        if service and storage in ('loaded_extra','second500','second100'):
            assert len(grp)==72 and source>0. and peak<=.30 and leakage<20.
            assert (room<0. if case=='pinned50mV' and storage=='loaded_extra' else room>0.)
        yield dict(trial=tag,case=case,storage=storage,reference_currents=service,
            controls=len(grp),Q152_min_mV=format(room,'.8f'),Y_min_mV=format(source,'.8f'),
            Q153_max_uS=format(leakage,'.8f'),RUN_max_V=format(peak,'.8f'),
            min_Q152_delta_mV=format(min(d['shift'] for d in grp),'.8f'),
            max_Q152_delta_mV=format(max(d['shift'] for d in grp),'.8f'),status='HOLD')


def summary():
    all_rows=[row for tag in IDENTITIES for row in replay(tag)]
    assert sum(row['controls'] for row in all_rows)==15120
    assert any(float(q['RUN_max_V'])>.30 for q in all_rows)
    return table(all_rows)


if __name__=='__main__':
    if not __debug__:
        raise SystemExit('Enable assertions')
    if len(sys.argv)>1:
        for name,path in zip(IDENTITIES,sys.argv[1:],strict=True):
            d=Path(path).resolve()
            assert not d.is_relative_to(E) and (d/'unfitted-scratch').is_file()
            assert table(list(points(name,d/'sorted.json')))==(HERE/(name+'-enable-HOLD.csv')).read_bytes()
    assert summary()==(HERE/'pair-run-HOLD.csv').read_bytes()
    print('RUN return comparison, 15,120 cases. External storage, lift and bounce limits remain.')
