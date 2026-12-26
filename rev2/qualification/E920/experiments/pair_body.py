"""Maximum review bodies against all neighbours on both replay boards."""
import csv, io, json, math, re, sys
from pathlib import Path
E=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(E/'factory'))
import os
os.chdir(E)
import model_check as M
import body_screen as B
trial = Path(sys.argv[1]).resolve()
if not __debug__ or trial.is_relative_to(E) or not (trial/'unfitted-scratch').is_file():
    raise ValueError('Requires a scratch project with assertions')
from ten_stage import GEO,HERE
from hashlib import sha256
assert len(sys.argv)==3 and sys.argv[2] in ('mixed','paired','precision','kemet','balanced','spread','aged')
pair = sys.argv[2]=='paired'
precision = sys.argv[2]=='precision'
aged = sys.argv[2]=='aged'
spread = sys.argv[2]=='spread' or aged
balanced = sys.argv[2]=='balanced' or spread
kemet = sys.argv[2]=='kemet' or balanced
if kemet:
    import k_native as K
    if aged:
        import d_native as D
    elif spread:
        import c_native as D
    else:
        import b_native as D
    IDENTITY=D.IDENTITY if balanced else K.IDENTITY
elif precision:
    from precision_native import IDENTITY,ALL
elif pair:
    from pair_native import IDENTITY
else:
    IDENTITY=GEO
assert sha256((trial/'sorted.json').read_bytes()).hexdigest()==IDENTITY
fp = json.loads((trial/'evidence/board.json').read_bytes())['fp']
parts = json.loads((trial/'parts.json').read_bytes())
old = {r['ref'] for r in csv.DictReader(Path('factory/landmarks-HOLD.csv').read_text().splitlines())}
ten = {k for k,p in parts.items() if p.get('MPN') == (K.PART if kemet else 'MCAST32MSB7106KPNA01')}
if balanced:
    assert len(ten)==15 and set(ten)==set(K.BASE+K.EXTRA)
    for ref,spec in D.CHANGES.items():
        assert parts[ref]['MPN']==spec[0]
    ten.update(D.CHANGES)
assert (len(old),len(ten),len(old|ten)) == ((451,18,461) if balanced else (451,15,459) if kemet else (451,0,451) if precision else (451,19,462) if pair else (451,15,460))
sites, boxes = {}, {}
for chunk in (trial/'cad/GR86_Rev1.kicad_pcb').read_text().split('\n\t(footprint "')[1:]:
    k = re.search(r'\(property "Reference" "([^"]+)"',chunk)[1]
    if k not in old|ten:
        continue
    models = [Path(n).name for n in re.findall(r'\(model\s+"([^"]+)"',chunk)]
    assert models and k not in sites and not parts[k]['dnp']
    if precision and k in ALL:
        assert models == ['REVIEW_E920_R_0805_2012Metric.step']
    if aged and k in ('C801','C185'):
        assert models == ['REVIEW_E920_KEMET_J3.step']
    elif spread and k in ('C801','C216'):
        assert models == ['REVIEW_E920_KEMET_1210.step']
    elif balanced and k in D.CHANGES:
        assert models == ['REVIEW_E920_KEMET_0805.step']
    elif k in ten:
        assert models == (['REVIEW_E920_KEMET_J3.step'] if kemet else ['REVIEW_E920_C_1210_3225Metric.step'])
    for n in models:
        if Path(n).stem in boxes:
            continue
        data = (trial/'cad/models'/n).read_bytes()
        if kemet and n=='REVIEW_E920_KEMET_J3.step':
            assert sha256(data).hexdigest()=='66def0828ed0dd27560a8a12755a4aadcd3d3d8db119a40ab4b370a32a5cead2'
        else:
            assert data == (Path('cad/models')/n).read_bytes()
        db = dict(re.findall(r'^#(\d+)\s*=\s*([^;]*);',data.decode(),re.M))
        ids = re.findall(r'VERTEX_POINT\([^#]*#(\d+)',data.decode())
        boxes[Path(n).stem] = M.bounds({M.xyz(db[i]) for i in ids})
    x,y = fp[k]['xy']
    a = math.radians(fp[k]['angle'])
    z = {0:1,5:-1}[fp[k]['l']]
    sites[k] = dict(ref=k,face='F' if z>0 else 'B',step_normal_z=z,
        origin_x_mm=x,origin_y_mm=-y,axis_x=math.cos(a),axis_y=math.sin(a),
        review_models=' '.join(models))
assert set(sites) == old|ten
M.verify_sources(trial/'cad' if kemet else Path('cad'),boxes)
if kemet:
    assert boxes['REVIEW_E920_KEMET_J3'] == ((-1.75,1.75),(-1.36,1.36),(0,2.8))
else:
    assert boxes['REVIEW_E920_C_1210_3225Metric'] == ((-1.75,1.75),(-1.35,1.35),(0,2.7))
if pair:
    assert sites['C409']['review_models']=='REVIEW_E920_CGA4.step',sites['C409']
    assert boxes['REVIEW_E920_CGA4']==((-1.1,1.1),(-.725,.725),(0,1.45))
body = {k:B.project(r,boxes,parts[k]) for k,r in sites.items()}
sweep = {k:B.swept(r,*body[k][:2]) for k,r in sites.items()}
assert round(sweep['C157'].distance(sweep['R153']),6) == (1.087822 if kemet else 1.088171), sweep['C157'].distance(sweep['R153'])
active = set(ALL) if precision else (ten|{'R163','R167','C411','C409'}) if pair else ten
nearest = {k:[] for k in active}
pairs = set()
for k in sorted(active):
    for j in sites:
        if k == j or sites[k]['face'] != sites[j]['face']:
            continue
        pairs.add(tuple(sorted((k,j))))
        d = body[k][0].distance(body[j][0])
        c = d-sum(B.allowance(body[h][1],.10,2) for h in (k,j))
        g = sweep[k].distance(sweep[j])
        assert min(g,c)>0, (k,j,g,c)
        nearest[k].append((g,j,d,c))
assert len(pairs)==(3985 if aged else 4059 if balanced else 3267 if kemet else 1300 if precision else 4983 if pair else 3273)
buf = io.StringIO()
w = csv.writer(buf,lineterminator='\n')
w.writerow('ref,change,face,x_native_mm,y_native_mm,angle_deg,swept_neighbor,nominal_mm,radial_spare_mm,swept_gap_mm,status'.split(','))
for k in sorted(active):
    g,j,d,c = min(nearest[k])
    w.writerow([k,'land' if precision and k!='R415' else 'move' if k in ('R163','R167','C411') else 'replace' if k in old else 'add',sites[k]['face'],*fp[k]['xy'],fp[k]['angle'],j,
        *(f'{n:.6f}' for n in (d,c,g)),'HOLD'])

dest=HERE/('d-clearance-HOLD.csv' if aged else 'c-clearance-HOLD.csv' if spread else 'b-clearance-HOLD.csv' if balanced else 'k-clearance-HOLD.csv' if kemet else 'precision-clearance-HOLD.csv' if precision else 'pair-clearance-HOLD.csv' if pair else 'ten-source/clearance-HOLD.csv')
if kemet:(trial/'clearance.csv').write_bytes(buf.getvalue().encode())
else:assert buf.getvalue().encode()==dest.read_bytes()
print('Maximum-body screen',len(pairs),'same-face pairs',len(nearest),'controlled sites',sys.argv[2])
