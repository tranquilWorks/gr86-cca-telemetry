"""Regenerate four isolated capacitor layouts from issue 256 and compare evidence."""
import argparse
import csv
from hashlib import sha256
import json
import os
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

import k_native as K
import b_native as B
import c_native as C
import d_native as D
import k_routes as routes
import ten_stage as stage

HERE=stage.HERE
TRIALS={'k':('kemet',K,5008,361,72),
        'b':('balanced',B,5017,360,73),
        'c':('spread',C,5017,361,72),
        'd':('aged',D,5018,361,72)}


def verify(key,work=None):
    name,t,segments,earth,faces=TRIALS[key]
    paths={}
    for f,u in [('audit.json','layout-HOLD.json'),('clearance.csv','clearance-HOLD.csv'),
                ('returns.json','returns-HOLD.json')]:
        p=HERE/(key+'-'+u)
        if work:
            assert (work/f).read_bytes()==p.read_bytes(),(work,p)
        paths[f]=p
    a,b=[json.loads(paths[k].read_bytes())for k in ('audit.json','returns.json')]
    assert a['parent']==stage.PARENT==sha256((stage.E/stage.PCB).read_bytes()).hexdigest()
    assert a['geometry']==b['geometry']==t.IDENTITY
    assert a['nets']==b['continuity']['nets']==324
    assert a['tools']==['9.0.9','10.0.6'] and a['status']=='UNFITTED / HOLD'
    assert a['etches']==['as_drawn','foil80','extra75']
    assert all(a[x]==0 for x in ('DRC','ERC','opens','parity'))
    assert a['codes']==dict(part=K.PART,fitted_in_trial=15,approved=False)
    assert a.get('additional_codes',{})=={p:list(q)for p,q in getattr(t,'CHANGES',{}).items()}
    assert a['probe']['contact_count']==40 and a['probe']['closest_probe'][0]>=1.254999
    film=a['film']
    assert film['via_faces']==faces and film['physical']==faces-1
    assert len(film['added'])-len(film['removed'])==faces-69
    sheets=film['Top'],film['Bottom']
    assert sum(f['positions'] for f in sheets)==(458 if t==K else 460)
    assert sum(f['new_code'] for f in sheets)==len(t.BASE+t.EXTRA)
    for r in sheets:
        assert r['mask_web_mm']>=.14-2.e-6
        assert r['axial_margin_175_mm']>0 and r['ratio_120']>=.66
    with paths['clearance.csv'].open(newline='') as handle:
        body=list(csv.DictReader(handle))
    assert sorted(r['ref']for r in body)==sorted(t.BASE+t.EXTRA)
    for r in body:
        assert r['status']=='HOLD' and r['face']==('B' if r['ref']in t.BACK else 'F')
        assert min(float(r[j])for j in ('swept_gap_mm','radial_spare_mm'))>0
    assert b['status']=='DISPOSABLE / HOLD'
    assert b['all_segments']==segments and b['selected']==(1964 if key in ('k','d') else 1965)
    assert b['stitches']==earth and b['stitch_population']+earth+52==b['continuity']['plated_barrels']
    assert b['continuity']['plated_barrels']==(965 if t==D else 964)
    assert len(b['ground'])==6 and all(x==y>0 and z==0 for x,y,z in b['ground'])
    assert b['selected_openings']==653 and b['field']['solutions']==663
    assert b['field']['max_residual']<.001 and b['worst_slow_excess_mm']<.085
    assert b['audit']['longest_clock_mm']<.5 and b['audit']['longest_continuous_mm']<5.
    assert b['audit']['primary_USB_nonlaunch_mm']==b['audit']['secondary_USB_nonlaunch_mm']==0
    assert sum(b['audit']['all_inventory'].values())==b['all_openings']
    for bus,limit in [('USB_D',1.82),('SD_',3.67),('CAN2_SCK',1.151)]:
        assert b['stitch_max_mm'][bus]['trial']<=limit
    print(name,segments,earth,'routed, assembly and field comparisons HOLD',flush=True)


def rebuild(key,root):
    name,t,*_=TRIALS[key]
    d=root/name
    stage.prepare(d,kemet=True,balance=t!=K,spread=t in (C,D),aged=t==D)
    stage.films(d,kemet=t)
    cam=os.environ['CAM']
    stage.run(d,cam,'-B',HERE/'k_read.py',d,*([] if t==K else [name]))
    stage.run(d,cam,'-B',HERE/'pair_body.py',d,name)
    routes.plot(d)
    stage.run(d,cam,'-B',HERE/'k_routes.py',d)
    verify(key,d)
    source='compare.py' if t in (K,B) else 'extend.py'
    stage.run(d,sys.executable,'-B',HERE/'k-source'/source,'--trial',d)


def controls():
    first=b'P  CODE 00\nP  UNITS CUST 0\nP  arrayDim   N\n'
    a=b'317+3V3 A\n'
    b=b'327GND B\n'
    def h(*rows):
        return routes.record_digest(first+b''.join(rows)+b'999\n')
    assert h(a,a,b)==h(a,b,a)
    assert len({h(a,a,b),h(a,b),h(a,b,b),h(a,a,b.replace(b'B',b'C'))})==4
    for malformed in (first[1:]+a+b'999\n',first+b'118GND B\n999\n',first+b):
        try:
            routes.record_digest(malformed)
        except AssertionError:
            continue
        raise AssertionError('bad test record accepted')


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--deep',action='store_true')
    p.add_argument('--only',choices=TRIALS)
    p.add_argument('--scratch',type=Path,help='New disposable directory outside the repository')
    args=p.parse_args()
    if not __debug__ or (args.scratch and not args.deep):
        p.error('Enable assertions. Only --deep uses scratch space.')
    controls()
    keys=[args.only] if args.only else TRIALS
    for k in keys:
        verify(k)
    if args.deep:
        with TemporaryDirectory() as tmp:
            root=args.scratch.resolve() if args.scratch else Path(tmp)/'models'
            if root.is_relative_to(stage.E.parents[2]):
                p.error('Use a new directory outside the repository.')
            root.mkdir()
            for k in keys:
                rebuild(k,root)


if __name__=='__main__':
    main()
