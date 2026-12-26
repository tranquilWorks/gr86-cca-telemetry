"""Reproduce the AC load trial. The simulated sink is not installed hardware."""
import argparse
from collections import Counter
import csv
import math
from pathlib import Path
from tempfile import TemporaryDirectory

import study as s


def read(path):
    with path.open(newline='') as src:
        return list(csv.DictReader(src))


def match(a,b):
    if a!=b:
        assert math.isclose(float(a),float(b),abs_tol=2e-7,rel_tol=2e-8),(a,b)


def batch(n,name,events,full):
    file=name+str(n)+'-HOLD.csv'
    rows=read(s.HERE/file)
    assert len(rows)==len({x['id'] for x in rows})==(360 if name=='survey' else 144)
    for row in rows:
        assert row['status']=='HOLD' and int(row['branches'])==n and float(row['samples'])==27
        f=lambda k:float(row[k])
        match(f('extra_load_mA'),1000*max(0.,f('load_peak_A')-.45793*f('step_fraction')))
        match(f('port_mV'),1000*min(f('host_min_V')-3.005,3.455-f('host_max_V'),
                                         f('card_min_V')-3.005,3.455-f('card_max_V')))
        match(f('spare_mA'),244-max(f('peak_feed_mA'),-f('trough_mA')))
        match(f('spare_mV'),50-f('peak_drop_mV'))
        assert f('sink_A')<=f('max_A')+1e-7
    if full:
        with TemporaryDirectory() as tmp:
            path=Path(tmp)/file
            s.export(path,s.solve(n,events))
            for first,second in zip(rows,read(path),strict=True):
                assert first.keys()==second.keys()
                for key in first:
                    match(first[key],second[key])
    return rows


def test(n,full):
    survey=batch(n,'survey',s.survey,full)
    grid=batch(n,'balance',s.pick,full)
    service=read(s.MESH/f'transfer-service{n}-HOLD.csv')
    def group(panel,mode):
        return [a for a in survey if a['id'][0]==panel and '-'+mode+'_' in a['id']]
    # Match every unmodified timing and charge observation. The command
    # label and the extra sink settings necessarily change its checksum.
    assert len(service)==72
    for a,b in zip(group('s','off'),service,strict=True):
        for key in list(b)[1:list(b).index('feed_at_drop_mA')+1]:
            if key!='stimulus':
                match(a[key],b[key])
    for panel,modes in [('s',('off','near','short','slow')),('c',s.BANK)]:
        for mode in modes:
            rows=group(panel,mode)
            assert len(rows)==(72 if panel=='s' else 12)
            for row in rows:
                assert tuple(float(row[k]) for k in s.SETTINGS)==s.BANK[mode]
            a,b,c=(min(float(row[k]) for row in rows) for k in ('spare_mA','spare_mV','port_mV'))
            load=max(float(row['extra_load_mA']) for row in rows)
            print(n,panel,mode,'mA, mV, rail mV, peak extra mA',*(round(x,5) for x in (a,b,c,load)))
            assert c>0
            if mode=='off':
                assert max(float(r['sink_A']) for r in rows)==0 and a<0 and b<0
            elif mode in ('near','short','slow'):
                assert min(a,b)>0 and load>0
            elif mode=='feed':
                assert a<0
            elif mode=='far':
                assert (n==8 and 0<a<.04) or (n==17 and a<0)
    assert Counter(r['id'][0] for r in grid)=={'u':72,'v':72}
    assert sum(float(r['spare_mA'])<0 for r in grid)==(33 if n==8 else 47)
    for a,b in zip(grid[::2],grid[1::2],strict=True):
        assert a['id'][0]=='u' and b['id'][0]=='v'
        assert all(a[k]==b[k] for k in s.SETTINGS)
    print(n,'adverse widths retained, HOLD')


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--full',action='store_true')
    args=parser.parse_args()
    if not __debug__:
        parser.error('Enable Python assertions')
    for network in (8,17):
        test(network,args.full)
