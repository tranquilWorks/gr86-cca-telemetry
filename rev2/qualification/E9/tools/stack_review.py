"""Compare the requested and review-supplied catalog stack on unchanged E9 routes."""
from pathlib import Path
import json,sys,csv
root=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(root.parent))
import rails

data=json.loads(Path(sys.argv[1]).read_text())
out=root/'checks/routing'
def midplanes(foil,dielectric):
    z=[0.]
    for a,b,d in zip(foil,foil[1:],dielectric):
        z.append(z[-1]+(d+(a+b)/2)*.001)
    return z
e9=midplanes([70,35,35,35,35,70],[203,160,574,160,203])
assert all(abs(x-y)<1e-9 for x,y in zip(e9,rails.Z))
alt=midplanes([70,30,30,30,30,70],[203,150,624,150,203])
assert abs(alt[-1]-1.520)<1e-8
rails.LOADS['+3V3'][1]['U202.5']=0.
with (out/'stack-drop.csv').open('w') as f:
    writer=csv.writer(f,lineterminator='\n')
    writer.writerow('net source load A copper_C min_foil E9_mV catalog_mV delta_mV E9_net_mW catalog_net_mW'.split())
    for temp,corner in [(25,False),(100,False),(100,True),(125,True)]:
        a=rails.solve(data,temp,corner)[0]
        b=rails.solve(data,temp,corner,inner_scale=30/35,z=alt)[0]
        for old,new in zip(a,b,strict=True):
            assert old[:4]==new[:4]
            writer.writerow([*old[:4],temp,int(corner),*[round(x,6) for x in
                (old[5],new[5],new[5]-old[5],old[6],new[6])]])
with (root/'checks/paths.csv').open() as f:
    paths=list(csv.DictReader(f))
rails.LOADS={}
for r in paths:
    rails.LOADS.setdefault(r['net'],(r['source'],{}))[1][r['load']]=1.
with (out/'catalog-paths.csv').open('w') as f:
    w=csv.writer(f)
    w.writerow('net source load mOhm'.split())
    check=rails.solve(data,125,True)[0]
    trial=rails.solve(data,125,True,inner_scale=30/35,z=alt)[0]
    for r,a,b in zip(paths,check,trial,strict=True):
        assert a[:4]==b[:4] and a[2]==r['load'] and round(a[4],5)==float(r['mOhm'])
        w.writerow([*b[:3],round(b[4],5)])
assert len(paths)==25 and len({r['load'] for r in paths})==25 and any(r['load']=='U202.5' for r in paths)
assert sum(len(v[1]) for v in rails.LOADS.values())==25
print('PASS 68 stack stress comparisons and 25 independent load paths')
