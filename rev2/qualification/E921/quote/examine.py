"""Read the quote files as delivered, against independent board, test and assembly witnesses."""
import csv,copy,hashlib,json,os,re,subprocess,sys,tempfile,zipfile
from collections import Counter,defaultdict
from pathlib import Path
from gerbonara import GerberFile

Q=Path(__file__).resolve().parent
E=Q.parent
F=E/'factory'
sys.path[:0]=[str(E.parents[1]/'reviews/ASC-R2D-B3-E6-engineering/tools'),str(E.parent),str(F)]
from copper6 import compare
import films

def read(p):
    with p.open(encoding='utf-8',newline='') as fd:
        reader=csv.DictReader(fd,strict=True)
        rows=list(reader)
        assert rows and set(reader.fieldnames)==set(rows[0]) and len(rows[0])==len(reader.fieldnames)
        assert all(None not in r and None not in r.values() for r in rows)
        return rows

def digest(b):return hashlib.sha256(b).hexdigest()

def check_tables(bom,cpl,marks,native,pop,codes):
    # Independent measured offsets in the absolute top view, not local CAD
    # axes. Detect false mirroring, pin-1 vs centre and wrong model choice.
    offsets={'F1':(-2.66,7.5),'J202':(1.27,0),'J203':(1.27,0),
             **{f'J70{i}':(-1.5,-3.965)for i in range(1,5)},
             'J705':(-3,-3.965),'J706':(-3.965,4.5),'Q101':(1,0),'Q1103':(-1,0)}
    orders=set()
    refs=set()
    for row in bom:
        item=row['Manufacturer Part Number']
        component=(item,row['Footprint'])
        assert component not in orders
        orders.add(component)
        names=row['Designator'].split(',')
        assert row['Quantity']==str(len(names)) and row['Comment'].split(' | ')[0]==item
        assert not row['Comment'][0] in '=+@-' and row['Comment'].isascii()
        assert codes[item]==row['JLCPCB Part #']
        for r in names:
            assert re.fullmatch('[A-Z]+[0-9]+',r) and r in pop and r not in refs,r
            refs.add(r)
            assert pop[r]['MPN']==item and pop[r]['Manufacturer']==row['Manufacturer']
            assert native[r]['part']==pop[r]['Footprint'] and not native[r]['dnp']
            assert native[r]['part'].split(':',1)[1]==row['Footprint']
    assert len(orders)==224 and refs==set(pop)
    assert len(cpl)==len(refs)==len(marks)==450
    witness={r['ref']:r for r in marks}
    assert set(witness)==refs
    for row in cpl:
        r=row['Designator']
        assert r in refs
        refs.remove(r)
        body=native[r]
        x,y=body['xy']
        angle=float(row['Rotation'])
        face={0:'F',5:'B'}[body['l']]
        assert face==pop[r]['side']==witness[r]['face']
        assert row['Layer']=={'F':'Top','B':'Bottom'}[face]
        dx,dy=offsets.get(r,(0,0))
        center=(round(x+dx,6),round(-y+dy,6))
        assert center==(float(row['Mid X']),float(row['Mid Y']))
        assert center==tuple(float(witness[r]['envelope_center_'+axis+'_mm'])for axis in 'xy')
        assert 0<=angle<360 and abs((body['angle']-angle+180)%360-180)<1e-7
        assert (x,-y,body['angle'])==tuple(float(witness[r][k]) for k in ('native_x_mm','native_y_mm','native_angle_deg'))
        assert witness[r]['status']=='HOLD' and witness[r]['supplier_library_zero']=='UNCONFIRMED'
    assert not refs

def tables(geo):
    pop=read(E/'inspection/population-HOLD.csv')
    allowed={v['Reference']:v for v in pop if v['Assembly'] in ('FACTORY_SMT','FACTORY_THT')}
    assert len(pop)==498 and 'U401' not in allowed
    routes=read(F/'intake-20261226-HOLD.csv')
    codes={r['mpn']:r['public_lookup'] for r in routes}
    assert all(r['status']=='HOLD' and not r['reserved'] and not r['confirmed_intake'] for r in routes)
    assert len(codes)==len(set(codes.values()))==217
    bom,cpl,marks=[read(Q/(name+'-HOLD.csv'))for name in ('BOM','CPL','datums')]
    def validate(*args):check_tables(*args,geo['fp'],allowed,codes)
    validate(bom,cpl,marks)
    r=bom[0]['Designator'].split(',')[0]
    adversaries=[(0,'Designator',v)for v in (r+','+r,' '+r,'U401','C203','TP1',r.lower())]
    adversaries.extend([(0,'Quantity','0'),(0,'JLCPCB Part #','C0'),(0,'Manufacturer','similar'),
        (0,'Footprint','0603'),(1,'Mid X',str(float(cpl[0]['Mid X'])+.001)),
        (1,'Mid Y',str(-float(cpl[0]['Mid Y']))),(1,'Rotation',str((float(cpl[0]['Rotation'])+180)%360)),
        (1,'Layer','Top'),(1,'Designator',cpl[1]['Designator']),(2,'supplier_library_zero','APPROVED')])
    for i,key,value in adversaries:
        trial=copy.deepcopy([bom,cpl,marks])
        assert trial[i][0][key]!=value
        trial[i][0][key]=value
        try:validate(*trial)
        except AssertionError:continue
        raise RuntimeError('accepted '+key)
    for r in ('F1','J701','J202','Q101','Q1103'):
        trial=copy.deepcopy(cpl)
        next(v for v in trial if v['Designator']==r)['Mid X']=str(geo['fp'][r]['xy'][0])
        try:validate(bom,trial,marks)
        except AssertionError:continue
        raise RuntimeError('accepted origin for '+r)
        # No alternate origin is automatically passed to a machine.
    return marks,dict(placements=len(cpl),sides=dict(Counter(r['Layer'] for r in cpl)),
          roles=dict(Counter(r['Assembly']for r in allowed.values())),bom_lines=len(bom),mpns=len(codes),
          alternate_lookup=sum(r['CAD_code']!=r['public_lookup']for r in routes),
          part_table_negatives=len(adversaries)+5,library_approved=0)

def verify_paste(path):
    group=films.get(path)
    expected=read(F/'stencil-HOLD.csv')
    assert len(group)==440 and set(group)=={r['ref']for r in expected if r['role']=='FACTORY_SMT'}
    def verify(ref,flashes):
        assert len(flashes)==int(ref['finished'])
        actual=sorted(films.key(side,g)for side,g in flashes)
        assert (digest(json.dumps(actual).encode()) if actual else '')==ref['shape_sha256']
    for r in expected:verify(r,group.get(r['ref'],[]))
    assert {r['ref']for r in expected if int(r['excluded'])}=={'U401','C203','R306','R1006','D1203','R1217','J1201'}
    assert next(int(r['excluded'])for r in expected if r['ref']=='J1201')==4
    # Missing paste, wrong side, duplicated cut, owner or DNP paste, stakes.
    one=group['C1001'][0]
    for name,test in [('C1001',[]),('C1001',[('F',v) for s,v in group['C1001']]),
        ('C1001',group['C1001']+[one]),('U401',[one]),('C203',[one]),('J1201',group['J1201']+[one]*4)]:
        try:verify(next(r for r in expected if r['ref']==name),test)
        except AssertionError:continue
        raise RuntimeError('wrong paste accepted '+name)
    return dict(pasted=len(group),flashes=sum(map(len,group.values())),dry=len(expected)-len(group),
        apertures=sum(int(r['physical_cuts'])for r in expected),paste_negatives=6)

def validate_pins(path,marks):
    physical=defaultdict(list)
    for side,ext in [('F','gtl'),('B','gbl')]:
        for item in GerberFile.open(next(path.glob('*.'+ext))).objects:
            if isinstance(item.attrs,dict) and item.attrs.get('.P') and hasattr(item,'x'):
                physical[side,*item.attrs['.P'][:2]].append((item.x,item.y))
    landmarks=read(F/'landmarks-HOLD.csv')
    index={r['ref']:r for r in marks}
    for r in landmarks:
        key=(r['face'],r['ref'],r['reference_pad'])
        xy=(float(r['pad_x_mm']),float(r['pad_y_mm']))
        assert any(max(abs(i-j) for i,j in zip(xy,pt))<.000002 for pt in physical[key]),key
        if r['ref']=='U401':continue
        m=index[r['ref']]
        assert (m['face'],m['ref'],m['pad'])==key and m['pad_net']==r['pad_net']
        assert xy==(float(m['pad_x_mm']),float(m['pad_y_mm']))
    assert len(landmarks)==451
    return len(landmarks)

def run(geometry):
    locks=json.loads((E/'checks/plated-HOLD.json').read_bytes())
    assert digest(geometry.read_bytes())==locks['native_extract_sha256']
    assert digest((E/'cad/GR86_Rev1.kicad_pcb').read_bytes())==locks['pcb_sha256']
    marks,evidence=tables(json.loads(geometry.read_bytes()))
    files={'GR86_Rev1-'+x for x in ['F_Cu.gtl','B_Cu.gbl','F_Mask.gts','B_Mask.gbs',
        'F_Silkscreen.gto','B_Silkscreen.gbo','F_Paste.gtp','B_Paste.gbp','PTH.drl',
        'NPTH.drl','Edge_Cuts.gm1',*(f'In{i}_Cu.g{i}'for i in range(1,5))]}
    with tempfile.TemporaryDirectory() as d:
        path=Path(d)
        with zipfile.ZipFile(Q/'CAM-HOLD.zip') as pack:
            assert len(pack.namelist())==15 and set(pack.namelist())==files
            for file in sorted(files):
                data=pack.read(file)
                assert b'9.0.9' in data[:250]
                (path/file).write_bytes(data)
        evidence['films']={f.name:digest(f.read_bytes())for f in path.iterdir()}
        evidence.update(verify_paste(path))
        evidence['X2_native_pin_witnesses']=validate_pins(path,marks)
        actual=compare(path,Q/'electrical-HOLD.d356')
        actual['film_without_dates_sha256']=actual.pop('film_sha256')
        actual['version']='9.0.9'
        assert json.loads(json.dumps(actual))==locks['K9']
        assert actual['nets']==324 and not actual['opens'] and not actual['shorts']
        evidence.update({k:actual[k] for k in ('nets','plated_barrels','opens','shorts','test_sha256')})
        subprocess.run([os.environ['CAM'],'-B',str(E/'case/mask.py'),str(geometry),d],check=True)
    evidence.update(pcb_sha256=locks['pcb_sha256'],status='HOLD')
    print(f"CAM nets {actual['nets']}, {evidence['flashes']} paste flashes, {len(marks)} placements. HOLD")
    return evidence
