"""Rebuild actual plated conductor groups, including internal pours and slots.

The only input authority is a fresh export from the issued editable source.
No Gerbers, IPC files, or serialized geometry caches are shipment outputs.
"""
from pathlib import Path
import hashlib
import io
import csv
import json
import sys
import shapely as sh
import shapely.affinity

E=Path(__file__).resolve().parents[1]
BASE=E.parents[1]/'reviews/ASC-R2D-B3-E6-engineering'
sys.path.insert(0,str(BASE/'tools'))
sys.path.insert(0,str(E.parent))
from copper6 import compare

F=['F.Cu','In1','In2','In3','In4','B.Cu']
VERSIONS={9:'9.0.9',10:'10.0.6'}
def sha(b):return hashlib.sha256(b).hexdigest()
def stable(data):
    # Exclude just the two timestamp records. Retain the actual exporter version.
    parts=data.splitlines(keepends=True)
    omit=(b'%TF.CreationDate,',b'G04 Created by KiCad ',b'; DRILL file ',b'; #@! TF.CreationDate,')
    lines=[r for r in parts if not r.startswith(omit)]
    assert len(lines)==len(parts)-2
    return sha(b''.join(lines))

def check(name,rows,write):
    target=E/'checks'/name
    if name.endswith('.json'):
        result=json.dumps(rows,sort_keys=True,indent=2,allow_nan=False)+'\n'
    else:
        s=io.StringIO()
        w=csv.DictWriter(s,fieldnames=list(rows[0]),lineterminator='\n')
        w.writeheader()
        for r in rows:
            assert list(r)==w.fieldnames
            w.writerow({k:round(v,7) if isinstance(v,float) else v for k,v in r.items()})
        result=s.getvalue()
    if write:
        target.parent.mkdir(exist_ok=True)
        target.write_text(result)
    assert target.read_bytes()==result.encode(),target

def authority(work):
    # sha on issued state, before any runtime refill, reserialization or exporter.
    board=(work/'cad/GR86_Rev1.kicad_pcb').read_bytes()
    assert board==(E/'cad/GR86_Rev1.kicad_pcb').read_bytes()
    src=(work/'evidence/board.json').read_bytes()
    b=json.loads(src)
    assert [len(b[k]) for k in ('fp','t','v','p','z')]==[463,4702,869,1404,99]
    return b,{'pcb_sha256':sha(board),'native_extract_sha256':sha(src)}

def plated(folder,version,b):
    g=[]
    def visit(l,islands,names):
        assert len(g)==l-1
        copper=sh.union_all([p for p,n in zip(islands,names,strict=True) if n=={'GND'}])
        g.append(sh.affinity.scale(copper,xfact=1,yfact=-1,origin=(0,0)))
    r=compare(folder/'films',folder/'test.d356',visit)
    for k in ('opens','shorts','unmatched','unprobed_conductive_groups','unprobed_islands'):
        assert not r[k],(version,k,str(r[k])[:512])
    assert len(g)==6 and r['nets']==301
    assert r['records']=={'317':921,'327':1244,'367':21}
    assert r['plated_barrels']==len(b['v'])+52==921
    r['version']=VERSIONS[version]
    canonical={}
    for fn,digest in r.pop('film_sha256').items():
        data=(folder/'films'/fn).read_bytes()
        assert sha(data)==digest and r['version'].encode() in data[:250]
        canonical[fn]=stable(data)
    assert len(canonical)==8
    r['film_without_dates_sha256']=canonical
    # The geometry cache, private to a replay, uses CAD-positive downward Y.
    for i,layer in enumerate(g):
        (folder/f'ground-{i}.wkb').write_bytes(sh.to_wkb(layer))
    print('K',version,r['layers'],r['records'],r['nets'],'nets',r['plated_barrels'],'barrels, zero opens or shorts')
    return r,g

def main(work,write):
    b,report=authority(work)
    a,ga=plated(work/'readback',9,b)
    z,gz=plated(work/'read10',10,b)
    for k in ('test_sha256','nets','records','plated_barrels'):
        assert a[k]==z[k],(k,a[k],z[k])
    delta=[]
    for i,(u,v) in enumerate(zip(ga,gz,strict=True)):
        area=0. if sh.equals_exact(u,v,0.) else u.symmetric_difference(v).area
        assert area<1e-8,(F[i],area)
        assert area<1e-10,(i,area)
        delta.append(dict(layer=F[i],K9_mm2=round(u.area,8),K10_mm2=round(v.area,8),xor_mm2=round(area,8)))
        print('Ground',F[i],round(u.area,5),round(v.area,5),'XOR mm²',round(area,8))
    report.update(K9=a,K10=z,ground=delta)
    check('plated-HOLD.json',report,write)

if __name__=='__main__':
    assert __debug__ and sys.argv[2:] in ([],['--write'])
    main(Path(sys.argv[1]).resolve(),len(sys.argv)>2)
