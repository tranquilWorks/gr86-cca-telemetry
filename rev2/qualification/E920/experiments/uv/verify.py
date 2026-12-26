"""Replay the unfitted supply interlock, including independent native readback."""
import argparse
import json
import os
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

import parts
import power
import bidirectional
import k_routes as plots
from ten_stage import run, E, PARENT

HERE=parts.HERE


def compare(dual,work=None):
    prefix='split-' if dual else ''
    geometry,pins,nets,barrels,surfaces=(plots.SPLIT,1420,331,967,1386) if dual else (plots.UV,1408,329,957,1374)
    support=[359,2002,668,5074] if dual else [357,1979,656,5025]
    files={}
    for result,receipt in [('audit.json','layout-HOLD.json'),('returns.json','returns-HOLD.json')]:
        expected=(HERE/(prefix+receipt)).read_bytes()
        if work is not None:
            assert expected==(work/result).read_bytes(),receipt
        files[result]=json.loads(expected)
    a=files['audit.json']
    r=files['returns.json']
    assert a['board']==r['geometry']==geometry and a['parent']==PARENT
    assert a['tools']==['9.0.9','10.0.6'] and a['etch']==['as_drawn','foil80','extra75']
    assert all(a[key]==0 for key in ['erc','drc','parity','opens'])
    assert a['status']=='UNFITTED / HOLD' and r['status']=='DISPOSABLE / HOLD'
    assert a['nets']==r['continuity']['nets']==nets and a['pins']==pins
    assert r['continuity']['plated_barrels']==barrels
    assert r['continuity']['records']=={'317':barrels,'327':surfaces,'367':21}
    assert [r[k] for k in ('stitches','selected','selected_openings','all_segments')]==support
    assert len(r['ground'])==6 and all(x==y and x>0 and z==0 for x,y,z in r['ground'])
    assert r['audit']['secondary_USB_nonlaunch_mm']==r['audit']['primary_USB_nonlaunch_mm']==0
    import tap
    members=tap.ALL if dual else parts.ALL
    assert len(a['parts'])==len(members) and {x['reference'] for x in a['parts']}==set(members)
    if dual:
        w=json.loads((HERE/'split-wing-HOLD.json').read_bytes())
        assert w['name']=='RVB22_THERMAL_WING_TOP' and w['n']=='GND' and w['l']==2
    v=a['access']
    assert v['probes']==40 and min(x[0] for x in v['C407'])>=.5 and v['TP154'][0]>=1.45
    m=a['factory']
    assert (m['placements'],m['factory_TH'],m['via_faces'],m['physical'])==((461,10,70,69) if dual else (457,10,69,68))
    assert len(m['lands'])==(26 if dual else 18)
    assert sum(m['sides'][s]['prints']for s in ('Top','Bottom'))==(1345 if dual else 1333)
    assert m['sides']['DSE']['min_ratio_at_125um']>.75
    if dual:
        assert m['sides']['U156']['min_ratio_at_125um']>.75
        assert m['added']==[['Top','ISO_PERMIT',48.42,34.81,'confirm tent or cap']] and not m['removed']
    print('Interlock',a['board'][:10],nets,'nets,',barrels,'barrels, 40 probes,',m['placements'],'placements. HOLD.')


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--full',action='store_true')
    parser.add_argument('--scratch',type=Path)
    args=parser.parse_args()
    if not __debug__ or (args.scratch and not args.full):
        parser.error('Enable assertions. Use --full for scratch output.')
    for dual in (False,True):
        compare(dual)
    for name in power.CASES:
        power.check(name)
    bidirectional.test()
    if not args.full:
        return
    with TemporaryDirectory() as d:
        root=args.scratch.resolve() if args.scratch else Path(d)/'trials'
        if root.is_relative_to(E.parents[2]) or root.exists() or root.is_symlink():
            parser.error('New scratch directory outside the repository required.')
        root.mkdir()
        for dual in (False,True):
            work=root/('split' if dual else 'single')
            flags=['--split'] if dual else []
            run(E,sys.executable,'-B',HERE/'stage.py',work,*flags)
            run(work,os.environ['CAM'],'-B',HERE/'reader.py',work,*flags)
            run(work,os.environ['CAM'],'-B',HERE.parent/'k_routes.py',work)
            compare(dual,work)
        power.full(root)


if __name__=='__main__':
    main()
