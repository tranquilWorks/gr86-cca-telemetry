"""Prove identical native records and bound the KiCad 9 zone tessellation.

Only the generated filled_polygon records are permitted to differ. Compare
each zone separately to catch lapses in fill, priorities and returns, then
challenge the checks with missing metal and a small new hole. All geometry
is millimetres, with native coordinates on KiCad's one-nanometre grid.
"""
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import re
import sys

import numpy as np
import shapely as sh

if not __debug__:
    raise SystemExit("Enable assertions for native comparison")

def stable(board):
    source=board.read_bytes()
    text,n=re.subn(rb'^\t\t\(filled_polygon\n.*?^\t\t\)\n',b'',source,flags=re.M|re.S)
    assert n>0 and not b'(filled_polygon' in text
    return text,n

def files(root):
    return {str(p.relative_to(root)):p.read_bytes() for p in root.rglob('*')
            if p.is_file() and p.suffix not in ('.kicad_pcb','.kicad_prl')}

def fills(items):
    x={}
    for z in items:
        key=json.dumps({k:v for k,v in z.items() if k!='fill'},sort_keys=True)
        assert key not in x
        x[key]=z['fill']
    return x

def shape(items):
    # KiCad serialized polygons include slit edges around voids.
    return sh.union_all([sh.Polygon(p).buffer(0)for p in items if len(p)>2])

def signature(g):
    return Counter(len(p.interiors) for p in sh.get_parts(g)if not p.is_empty)

def gap(a,b):
    # Match both vertices and segment midpoints against indexed exact segments.
    def segments(v):
        # get_coordinates returns the source geometry index. Explode rings
        # first to avoid any artificial link between separate boundaries.
        pts,idx=sh.get_coordinates(sh.get_parts(sh.boundary(v)),return_index=True)
        i=np.where(idx[:-1]==idx[1:])[0]
        return np.stack((pts[i],pts[i+1]),axis=1)
    u,v=map(segments,(a,b))
    def dist(s,t):
        pts=sh.points(np.concatenate((s[:,0],s.mean(axis=1))))
        tree=sh.STRtree(sh.linestrings(t))
        indices,d=tree.query_nearest(pts,return_distance=True,all_matches=False)
        assert len(d)==len(pts) and len(np.unique(indices[0]))==len(pts)
        return d.max()
    return max(dist(u,v),dist(v,u))

def bound(a,b):
    assert signature(a)==signature(b),'fill islands/voids'
    if a.equals(b): return 0.,0.
    area=a.symmetric_difference(b).area
    assert area<1e-5,('zone area changed',area)
    distance=gap(a,b)
    assert distance<=5.01e-6,('zone boundary displaced',distance)
    return area,distance

def compare(candidate,issued):
    path=Path('cad/GR86_Rev1.kicad_pcb')
    assert files(candidate/'cad')==files(issued/'cad')
    a,n=stable(candidate/path)
    b,m=stable(issued/path)
    assert a==b and n==m,'serialized board outside fill polygons'
    def model(k):
        raw=json.loads((k/'evidence/board.json').read_bytes())
        fill=fills(raw.pop('z'))
        return fill,{key:Counter(json.dumps(t,sort_keys=True)for t in v)
                     if isinstance(v,list)else v for key,v in raw.items()}
    u,x=model(candidate)
    v,y=model(issued)
    assert x==y and u.keys()==v.keys()
    out=[(0.,0.)]
    for k in u:
        if u[k]!=v[k]:
            assert len(u[k])==len(v[k]),k
            out.append(bound(shape(u[k]),shape(v[k])))
    print('Native records',sha256(a).hexdigest(),n,'fills',len(u),'zones.')
    print('Rebuilt fill max symmetric difference %.5g µm², max boundary error %.4g nm.'%(
          max(p for p,d in out)*1e6,max(d for p,d in out)*1e6))

def population(issued):
    """Bind the 189 → 190 comparison to the full issued extraction."""
    src=(issued/'evidence/board.json').read_bytes()
    assert sha256(src).hexdigest()=='2ca30bf04be1961a51e13ecac992bbe3883c6889eccff2010efbd78eccf24f36'
    raw=json.loads(src)
    for ref,old,new in (('R810','7.15','7.50'),('R811','4.64','4.53')):
        f=raw['fp'][ref]
        assert f['value']==new+'k /0.1% 25ppm'
        f['value']=old+'k /0.1% 25ppm'
    previous=json.dumps(raw).encode()
    assert sha256(previous).hexdigest()=='1ff515ca021f090b952a96cb9645a12b576eb79d72ac91c8a91abc1c34583847'
    print('All extracted copper, fill, holes and pads identical to issue 189. Two value changes.')

def controls():
    a=sh.box(0,0,1,1)
    bound(a,sh.box(0,0,1,1.000001))
    for b in [sh.box(.001,0,1,1),a-sh.box(.11,.1,.110001,.101),
              a-sh.box(-.01,.1,.00002,.101)]:
        try:bound(a,b)
        except AssertionError:continue
        raise AssertionError('undetected fill change')

if __name__=='__main__':
    controls()
    if len(sys.argv)==3:
        compare(*map(Path,sys.argv[1:]))
    else:
        assert len(sys.argv)==1
        compare(Path('regenerated'),Path('issued'))
        population(Path('issued'))
