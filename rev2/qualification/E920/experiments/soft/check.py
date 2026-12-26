"""Rebind each soft-start stimulus and recompute the discharge controls."""
import csv
import math
from pathlib import Path
from dataclasses import asdict
import explore as model
import decay

HERE=Path(__file__).resolve().parent


def load(name):
    with (HERE/(name+'.csv')).open() as f:
        return list(csv.DictReader(f))


index={}
for label in ('initial','gates','drains','diagnosis'):
    for (name,p,edit),row in zip(getattr(model,label)(),load(label),strict=True):
        assert row['status']=='complete' and name not in index
        assert row['index']==name and int(row['points'])>1000
        for k,v in {**asdict(p),**asdict(edit)}.items():
            assert row[k]==('' if v is None else str(v)),(name,k,v,row[k])
        assert row['sha256']==model.drive.digest(model.circuit(p,edit).encode()),name
        index[name]=[float(row[k])for k in ('first_mA','maxterm_mA','slide_mA')]
assert len(index)==44
assert all(math.isfinite(x)for row in index.values()for x in row)
assert min(index['p0'])>480
assert max(index['c1'])<10 and index['c2'][2]>510 and min(index['c3'])>480
assert all(index[k][0]>640 for k in ('forced0','forced1','forced2','d0','d1','c9'))
assert all(index['p'+str(i)][2]>480 for i in range(8,15))
assert all(index['b'+str(i)][2]>480 for i in range(7))
assert all(max(index['g'+str(i)])<10 for i in range(3))
cases=load('decay')
assert len(cases)==352
for calc,stored in zip(decay.rows(),cases,strict=True):
    assert set(calc)==set(stored)
    assert all(math.isclose(float(stored[k]),float(x),rel_tol=5e-10,abs_tol=1e-10)
               for k,x in calc.items()),stored
assert min(float(r['FB_min'])for r in cases if float(r['ohm'])==10)<-.55
print('44 current screens bound to regenerated decks, 352 shutdown controls recomputed')
