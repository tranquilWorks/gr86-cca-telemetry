"""Check the actual 12 KEMET ceramic placements against individual package limits."""
from csv import DictReader
from itertools import product
import json
from pathlib import Path
import re

E=Path(__file__).resolve().parents[1]
# Exact ordering drawing limits in mm. Each is linked in MOUNTING.md.
# low length, high length, low width, high width, high thickness, minimum wrap.
BOUNDS={
    'C0603C152F5GACAUTO':('C132 C1411',1.45,1.75,.65,.95,.87,.20),
    'C0603C221F5GACAUTO':('C170',1.45,1.75,.65,.95,.87,.20),
    'C0603C750F1GACTU':('C178',1.45,1.75,.65,.95,.87,.20),
    'C0603X472F5GACAUTO':('C802 C805',1.43,1.77,.65,.95,.95,.30),
    'C0805C106J8RACAUTO':('C501 C801 C1408',1.70,2.30,1.05,1.45,1.45,.25),
    'C0805X223J5GECAUTO':('C138',1.70,2.30,.95,1.55,1.20,.25),
    'C1210C105K1RACAUTO':('C1102',3.,3.40,2.30,2.70,1.90,.25),
    'C1210C224J3GACAUTO':('C1409',3.,3.40,2.30,2.70,2.30,.25),
}


def covers(d,spec):
    _,lo,hi,w,_,_,wrap=spec
    return d[0]<=lo and d[1]>=hi and d[2]<=w and d[3]<=wrap


def corners(name):
    raw=(E/'cad/models'/name).read_text()
    pattern=r"^#(\d+) = CARTESIAN_POINT\('',\(([^()]*)\)\);"
    pts={i:tuple(map(float,v.split(','))) for i,v in re.findall(pattern,raw,re.M)}
    c={pts[n] for n in re.findall(r"VERTEX_POINT\('',#(\d+)\)",raw)}
    xyz=[set(axis) for axis in zip(*c)]
    assert len(c)==8 and set(product(*xyz))==c
    assert min(xyz[2])==0
    return tuple(max(a)-min(a) for a in xyz)


def rows(name):
    with (E/name).open() as f:
        return list(DictReader(f))


def check():
    if not __debug__:
        raise ValueError('Use Python with assertions enabled')
    parts=json.loads((E/'parts.json').read_bytes())
    sites={k:p for k,p in parts.items() if p.get('Manufacturer')=='KEMET'}
    exact={k:p for p,v in BOUNDS.items() for k in v[0].split()}
    assert len(exact)==12 and {k:p['MPN'] for k,p in sites.items()}==exact
    contacts=rows('checks/contact-HOLD.csv')
    land=rows('checks/reflow-HOLD.csv')
    build={r['ref']:r for r in rows('factory/landmarks-HOLD.csv')}
    old={'0603':(1.45,1.75,.65,.20),'0805':(1.8,2.2,1.05,.25)}
    rejects=set()
    for ref,code in exact.items():
        part=sites[ref]
        assert not part['dnp'] and part['Assembly']=='FACTORY_SMT'
        spec=BOUNDS[code]
        size=code[1:5]
        pkg='E920_KEMET_'+size
        assert part['Footprint']=='RevB:'+pkg and build[ref]['review_models']=='REVIEW_'+pkg+'.step'
        ext=corners(build[ref]['review_models'])
        assert all(x>=y for x,y in zip(ext,(spec[2],spec[4],spec[5]),strict=True))
        assert float(build[ref]['swept_gap_mm'])>0
        if size in old and not covers(old[size],spec):
            rejects.add(ref)
        for data in (contacts,land):
            hits=[r for r in data if r['ref']==ref]
            assert sorted(r['pin'] for r in hits)==['1','2']
            for r in hits:
                assert r['MPN']==code and r['status']=='HOLD'
                if data is land:
                    assert r['group']=='KEMET'+size[:2] and r['land']==part['Footprint']
                    assert float(r['registered_overlap_mm2'])>0 and float(r['area_ratio_120um'])>=.66
                else:
                    d=tuple(float(r[k]) for k in ('Lmin','Lmax','Wmin','wrap_min'))
                    assert covers(d,spec) and float(r['margin_175um'])>0
                    assert float(r['min_extent_at_175um_mm'])>.075
    assert rejects==set('C138 C501 C801 C802 C805 C1408'.split())
    print('KEMET package coverage, 8 MPNs, 24 lands, 6 inherited misses rejected. HOLD.')


if __name__=='__main__':
    check()
