"""Read the actual post-drill copper on a disposable alternative. No assembly outputs."""
import json
import os
from pathlib import Path
import subprocess
import sys
from hashlib import sha256
from ten_stage import E, HERE, PCB, run, scratch
import b_native as B
import k_native as K
import c_native as C
import d_native as D

BASE=E.parents[1]/'reviews/ASC-R2D-B3-E6-engineering'


def plot(work):
    scratch(work)
    for n in (9,10):
        k=os.environ[f'K{n}']
        out=work/f'plate{n}'
        film=out/'films'
        film.mkdir(parents=True)
        run(work,k,'pcb','export','gerbers','--layers',
            'F.Cu,In1.Cu,In2.Cu,In3.Cu,In4.Cu,B.Cu,F.Mask,B.Mask,F.Silkscreen,B.Silkscreen,Edge.Cuts',
            '--precision','6','--subtract-soldermask','-o',str(film)+'/',PCB)
        run(work,k,'pcb','export','drill','--format','excellon','--drill-origin','absolute',
            '--excellon-separate-th','--excellon-units','mm','-o',str(film)+'/',PCB)
        run(work,sys.executable,'-B',BASE/'tools/export_electrical_test.py',PCB,out/'test.d356','--kicad-cli',k)
        (out/'geometry.json').write_bytes((work/'evidence/board.json').read_bytes())


def record_digest(raw):
    records=raw.splitlines(keepends=True)
    assert records[:3]==[b'P  CODE 00\n',b'P  UNITS CUST 0\n',b'P  arrayDim   N\n']
    assert records[-1:]==[b'999\n']
    body=records[3:-1]
    assert all(x[:3] in (b'317',b'327',b'367') and x.endswith(b'\n') for x in body)
    return sha256(b''.join(records[:3]+sorted(body)+records[-1:])).hexdigest()


def normalized(work,result):
    # A fresh KiCad build assigns new object IDs to additions. This changes
    # record order in D-356. Require both raw exports to be byte-identical
    # within the same build, then compare *every* full record across builds,
    # preserving duplicates, headers, lengths, digits and line endings.
    primary=(work/'plate9/test.d356').read_bytes()
    assert primary==(work/'plate10/test.d356').read_bytes()
    assert sha256(primary).hexdigest()==result['test_sha256']
    fields={k:v for k,v in result.items() if k!='test_sha256'}
    fields['sorted_test_sha256']=record_digest(primary)
    return fields


UV='53b1708a276b4f7925138824dfe574060ec58ec28687ce0555104f83be153cd2'
SPLIT='9f9c379f5e6baf99f8316436d811842d9283ea1f166d38847fa98dbfdd732264'

def electrical(work):
    sys.path.insert(0,str(E/'design'))
    import shapely as sh
    from plotted import compare
    scratch(work)
    geometry=(work/'sorted.json').read_bytes()
    fp=sha256(geometry).hexdigest()
    assert fp in (B.IDENTITY,K.IDENTITY,C.IDENTITY,D.IDENTITY,UV,SPLIT)
    population=967 if fp==SPLIT else 957 if fp==UV else 965 if fp==D.IDENTITY else 964
    distributed=fp!=K.IDENTITY
    b=json.loads(geometry)
    sides=[]
    result=[]
    for k in (9,10):
        folder=work/f'plate{k}'
        g=[]
        def visit(l,islands,names):
            assert len(g)==l-1
            ground=sh.union_all([p for p,n in zip(islands,names,strict=True) if n=={'GND'}])
            g.append(sh.affinity.scale(ground,xfact=1,yfact=-1,origin=(0,0)))
        r=compare(folder/'films',folder/'test.d356',visit)
        for key in ('opens','shorts','unmatched','unprobed_conductive_groups','unprobed_islands'):
            assert not r[key],(k,key,str(r[key])[:370])
        assert len(g)==6 and r['nets']==(331 if fp==SPLIT else 329 if fp==UV else 324)
        assert r['records']=={'317':population,'327':1386 if fp==SPLIT else 1374 if fp==UV else 1376 if distributed else 1372,'367':21}
        assert r['plated_barrels']==len(b['v'])+52==population
        for i,poly in enumerate(g):
            (folder/f'ground-{i}.wkb').write_bytes(sh.to_wkb(poly))
        sides.append(g)
        result.append({x:r[x] for x in ('nets','records','plated_barrels','test_sha256')})
        print('Plated',k,result[-1],flush=True)
    assert result[0]==result[1]
    ground=[]
    for p,q in zip(*sides,strict=True):
        delta=0. if sh.equals_exact(p,q,0.) else p.symmetric_difference(q).area
        assert delta<1.e-10
        ground.append((round(p.area,8),round(q.area,8),round(delta,8)))
    report=dict(geometry=fp,ground=ground,continuity=normalized(work,result[0]))
    (work/'plated.json').write_text(json.dumps(report,sort_keys=True))


def reference_check(work):
    import csv
    sys.path.insert(0,str(E/'design'))
    import returns as R
    scratch(work)
    report=json.loads((work/'plated.json').read_bytes())
    raw=(work/'sorted.json').read_bytes()
    token=sha256(raw).hexdigest()
    assert token==report['geometry'] and token in (K.IDENTITY,B.IDENTITY,C.IDENTITY,D.IDENTITY,UV,SPLIT)
    b=json.loads(raw)
    g=R.copper(work/'plate9')
    earthing=359 if token==SPLIT else 357 if token==UV else 360 if token==B.IDENTITY else 361
    bridges=R.stitches(b,g,expected_stitches=earthing)
    runs,gaps,usb,joined,outside=R.study(b,g,uv=token in (UV,SPLIT),dual=token==SPLIT)
    chosen=2002 if token==SPLIT else 1979 if token==UV else 1964 if token in (K.IDENTITY,D.IDENTITY) else 1965
    stats=R.scrutiny(b,runs,gaps,usb,joined,outside,expected_selected=chosen,
                     uv_gaps=668 if token==SPLIT else 656 if token==UV else None,dual=token==SPLIT)
    print('Return',token[:9],stats,flush=True)
    report.update(audit=stats,all_segments=len(runs),selected=chosen,stitches=earthing)
    # Compare both GND foil shapes per layer. Run the original E9.20
    # projection and field solver on the first set after strict agreement.
    selected=[r for r in gaps if r['selected']]
    R.profiles(g,selected,work/'profiles.txt')
    def observe(name,rows,write):
        assert name=='si/fields-HOLD.csv' and len(rows)==(678 if token==SPLIT else 666 if token==UV else 663) and not write
        report['solved_sections']=sha256((work/'fields.csv').read_bytes()).hexdigest()
    report['field']=R.fields(work,selected,False,sink=observe)
    # Preserve full geometry and new stitch distances as well as the
    # USB/SD/SCK maxima. Subdivision cannot hide a missing reference.
    with (E/'checks/si/return-stitches-HOLD.csv').open() as f:
        old=list(csv.DictReader(f))
    def near(rows,key):
        matches=[r for r in rows if r['net'].startswith(key)]
        assert matches
        return round(max(float(r['centers_mm']) for r in matches),7)
    groups=['USB_D','SD_','CAN2_SCK','CORE_RAILS_GOOD','CAN_TX_MCU']
    report['stitch_max_mm']={name:{'issue':near(old,name),'trial':near(bridges,name)}
                             for name in groups}
    report['stitch_population']=len(bridges)
    assert len(bridges)+earthing==(915 if token==SPLIT else 905 if token==UV else 913 if token==D.IDENTITY else 912)
    report['longest']=max(joined)[1]
    report['all_openings']=len(gaps)
    report['selected_openings']=len(selected)
    report['worst_slow_excess_mm']=round(max(r['beyond_clearance_mm'] for r in gaps if
                                            r['inventory']=='excess at clearance edge'),8)
    report['status']='DISPOSABLE / HOLD'
    (work/'returns.json').write_text(json.dumps(report,indent=2,sort_keys=True,allow_nan=False)+'\n')
    print('Field results',report['field'],flush=True)
    return report


if __name__=='__main__':
    if not __debug__ or len(sys.argv)!=2:
        raise SystemExit('Pass a new isolated layout with both sets of post-drill films')
    directory=Path(sys.argv[1]).resolve()
    electrical(directory)
    reference_check(directory)
