"""Bound both KiCad 9 tessellations before meshing a trial.

No change to any native file. Keep the exact incoming vertices for the
DRC, parity, terminal and etch tests. Replace one zone only for the solver,
after proving the fills give the same occupancy on every applicable mesh.
"""
from hashlib import sha256
import json
import lzma
import numpy as np
from pathlib import Path
import shapely as sh
import sys
sys.path.insert(0, str(Path(__file__).resolve().parents[1]/'design'))
from rebuild import bound
from foil import shape

A = '07aab7c373eb85b6d4984b0f6838f9d4f2e1a09be47480717d00ee58c29df706'
B = '810b700999e0276767e623740948b1eacc7192c671fb4ec7159a3a29b82f27b4'
MODES = {False: [(.12,0.),(.096,.5)],
         True: [(.12,.25),(.096,.5),(.135,.17),(.115,0.),(.10,.31),(.125,.23)]}


def digest(fill):
    return sha256(json.dumps(fill,separators=(',',':')).encode()).hexdigest()


def wing(zones):
    row, = [z for z in zones if (z['n'],z['l'],z['name'])==('GND',2,'RVB22_THERMAL_WING_TOP')]
    return row


def compare(a,b):
    assert [digest(wing(v)['fill']) for v in (a,b)] == [A,B]
    area, distance = bound(*(shape(wing(z)['fill']) for z in (a,b)))
    assert area < 1.10e-7 and distance < 5.1e-7
    # Same union and etch order as foil.py. Other copper and terminals
    # are identical by the full geometry pin in readback. Sampling the
    # pour alone is stricter than ORing in any lands, traces or barrels.
    regions = [sh.union_all([shape(z['fill']) for z in rows
                              if z['n']=='GND' and z['l']==2 and not z['keep']])
               for rows in (a,b)]
    for hot, steps in MODES.items():
        x0,y0,x1,y1 = sh.total_bounds(regions)
        u,v = [g.buffer(-.05) if hot else g for g in regions]
        sh.prepare(u)
        sh.prepare(v)
        for h, shift in steps:
            x = h*(np.arange(np.floor(x0/h)-1,np.ceil(x1/h)+2)+shift)
            y = h*(np.arange(np.floor(y0/h)-1,np.ceil(y1/h)+2)+shift)
            cells = [sh.intersects_xy(g,x[None,:],y[:,None]) for g in (u,v)]
            assert np.array_equal(*cells),(h,shift,hot)
    print('KiCad wing equivalence %.6f µm² / %.6f nm across eight raster checks'%(area*1e6,distance*1e6))


def canonical(raw):
    z = wing(raw['z'])
    if digest(z['fill']) == A:
        return raw
    assert digest(z['fill']) == B
    c = Path(__file__).resolve().parents[1]/'design/controls/253.json.xz'
    base = wing(json.loads(lzma.decompress(c.read_bytes()))['z'])
    assert {**z,'fill':base['fill']}==base
    new = [base if r is z else r for r in raw['z']]
    compare(new,raw['z'])
    return dict(raw,z=new)
