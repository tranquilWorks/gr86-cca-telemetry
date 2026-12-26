"""Build a non-releasable E9.21 quote set. No network, CAM submission or automatic approval."""
import argparse,csv,hashlib,io,json,math,re,sys,tempfile,zipfile
from collections import defaultdict,Counter
from pathlib import Path

Q=Path(__file__).resolve().parent
E=Q.parent
F=E/'factory'
sys.path.insert(0,str(F))
import model_check

def rows(file):
    with file.open(encoding='utf-8',newline='') as f:
        data=csv.DictReader(f,strict=True)
        out=list(data)
        assert out and all(len(r)==len(data.fieldnames) and None not in r and None not in r.values() for r in out)
        return out

def table(lines):
    f=io.StringIO()
    w=csv.DictWriter(f,list(lines[0]),lineterminator='\n')
    w.writeheader()
    w.writerows(lines)
    return f.getvalue().encode()

def put(name,raw,write):
    path=Q/name
    if write:path.write_bytes(raw)
    assert path.read_bytes()==raw,name

def digest(data):
    return hashlib.sha256(data).hexdigest()

# Shared identities with position-specific functional legends. A single
# ordering group cannot take a function label from an arbitrary first ref.
SHARED={
    '0430450402':'4-position right-angle header',
    '61300211121':'2-pin 2.54mm header',
    'APT1608SGC':'Green LED',
    'BSS123Q-7':'BSS123Q-7',
    'C0805C106J8RACAUTO':'10u /10V X7R 5%',
    'CL10B225KP8NNNC':'2.2u /10V X7R 10%',
    'CRCW06030000Z0EA':'0R',
    'CRCW0603100KFKEA':'100k /1%',
    'CRCW060310K0FKEA':'10k /1%',
    'CRCW06031K00FKEA':'1k /1%',
    'CRCW06035K10FKEA':'5.1k /1%',
    'CS2012X7R475K250NRE':'4.7u /25V X7R 10%',
    'DMG2302UKQ-7':'DMG2302UKQ-7',
    'GCM188R71H104KA57D':'100n /50V X7R 10%',
    'GCM188R71H224KA64D':'220n /50V X7R 10%',
    'GRM1885C1H103JA01D':'10n /50V C0G 5%',
    'MCAST32MSB7226KPNA01':'22u /25V X7R 10%',
    'TNPW060312K0BEEA':'12k /0.1% 25ppm',
}

def extents(file):
    s=file.read_text()
    db=dict(re.findall(r'^#(\d+)\s*=\s*([^;]*);',s,re.M))
    pts=[model_check.xyz(db[i]) for i in re.findall(r'VERTEX_POINT\([^#]*#(\d+)',s)]
    assert len(pts)>=8
    return pts

def prepare(write):
    parts=json.loads((E/'parts.json').read_bytes())
    intake=rows(F/'intake-20261226-HOLD.csv')
    contacts={r['ref']:r for r in rows(F/'landmarks-HOLD.csv')}
    pos={r['ref']:r for r in rows(F/'positions-HOLD.csv')}
    lookup={v['mpn']:v for v in intake}
    assert len(lookup)==len(intake)==len(set(r['public_lookup'] for r in intake))==217
    model={}
    assemble=defaultdict(list)
    cpl=[]
    anchors=[]
    for ref,r in sorted(pos.items()):
        p=parts[ref]
        line=lookup[r['mpn']]
        land=p['Footprint'].split(':',1)[1]
        assert ref in line['refs'].split() and r['native_footprint']==p['Footprint']
        assert p['Assembly'].startswith('FACTORY_') and p['Assembly']==r['role']
        assert not p['dnp'] and not r['jlc_rotation_deg'] and r['status']=='HOLD'
        assemble[(line['mpn'],land)].append(ref)
        angle=float(r['native_rotation_deg'])%360
        x,y=float(r['x_mm']),float(r['y_mm'])
        cpl.append({'Designator':ref,'Mid X':r['x_mm'],'Mid Y':r['y_mm'],
                    'Layer':r['side'].title(),'Rotation':f'{angle:.6f}'})
        d=contacts[ref]
        pts=[]
        for name in d['review_models'].split():
            if name not in model:model[name]=extents(E/'cad/models'/name)
            pts.extend(model[name])
        # Projected mechanical extents including lead ends. This is a
        # geometric centroid convention, never a nozzle or pin datum.
        u,v=(sum(ab)/2 for ab in model_check.bounds(pts)[:2])
        nx,ny=float(d['axis_x']),float(d['axis_y'])
        side=float(d['step_normal_z'])
        dx,dy=nx*u-side*ny*v,ny*u+side*nx*v
        anchors.append(dict(ref=ref,face=d['face'],native_x_mm=r['x_mm'],native_y_mm=r['y_mm'],
            native_angle_deg=r['native_rotation_deg'],pad=d['reference_pad'],pad_net=d['pad_net'],
            pad_x_mm=d['pad_x_mm'],pad_y_mm=d['pad_y_mm'],envelope_center_x_mm=f'{x+dx:.6f}',
            envelope_center_y_mm=f'{y+dy:.6f}',offset_mm=f'{math.hypot(dx,dy):.6f}',
            witness='noncentral origin' if math.hypot(dx,dy)>.000001 else 'central envelope',
            supplier_library_zero='UNCONFIRMED',status='HOLD'))
        cpl[-1].update({'Mid X':anchors[-1]['envelope_center_x_mm'],
                        'Mid Y':anchors[-1]['envelope_center_y_mm']})
    bom=[]
    for (mpn,land),refs in sorted(assemble.items()):
        line=lookup[mpn]
        desc={parts[ref]['Value']for ref in refs}
        assert len(desc)==1 or mpn in SHARED
        value=SHARED.get(mpn,next(iter(desc)))
        bom.append({'Comment':mpn if value==mpn else mpn+' | '+value,'Designator':','.join(refs),'Footprint':land,
                    'JLCPCB Part #':line['public_lookup'],'Manufacturer':line['maker'],
                    'Manufacturer Part Number':mpn,'Quantity':str(len(refs))})
    assert len(cpl)==450 and len(bom)==224 and sum(int(r['Quantity']) for r in bom)==450
    assert sum(a['witness']=='noncentral origin' for a in anchors)==11
    for name,data in [('BOM',bom),('CPL',cpl),('datums',anchors)]:
        put(name+'-HOLD.csv',table(data),write)

def stack(write):
    src=(E/'cad/GR86_Rev1.kicad_pcb').read_text()
    section=src.split('\t\t(stackup\n',1)[1].split('\n\t\t)',1)[0]
    layers=[]
    for name,body in re.findall(r'\(layer "([^"]+)"\n(.*?)\n\t\t\t\)',section,re.S):
        def prop(key):
            m=re.search(r'\('+key+r' ([^)]*)\)',body)
            return m[1].strip('"') if m else ''
        layers.append(dict(layer=name,kind=prop('type'),thickness_mm=prop('thickness'),
                   material=prop('material'),Dk=prop('epsilon_r'),loss_tangent=prop('loss_tangent'),
                   color=prop('color'),status='HOLD'))
    def dims(condition):
        return [round(float(r['thickness_mm'])*1000) for r in layers if condition(r)]
    assert dims(lambda r:r['kind']=='copper')==[70,35,35,35,35,70]
    assert dims(lambda r:r['layer'].startswith('dielectric'))==[203,160,574,160,203]
    assert len(layers)==15 and '(copper_finish "ENIG")' in section and '(thickness 1.6)' in src
    put('stack-HOLD.csv',table(layers),write)

def normalize(raw):
    data=raw.splitlines(keepends=True)
    # Drop the actual two volatile date records, never invent a build date.
    volatile=(b'%TF.CreationDate,',b'G04 Created by KiCad ',b'; DRILL file ',b'; #@! TF.CreationDate,')
    keep=[s for s in data if not s.startswith(volatile)]
    assert len(data)==len(keep)+2 and b'9.0.9' in b''.join(keep)[:250]
    return b''.join(keep)

def archive(source,write):
    files={f.name:normalize(f.read_bytes()) for f in (source/'films').iterdir()
           if f.suffix!='.gbrjob'}
    assert len(files)==15
    buf=io.BytesIO()
    with zipfile.ZipFile(buf,'w') as z:
        for n,item in sorted(files.items()):
            info=zipfile.ZipInfo(n)
            info.external_attr=0o100644<<16
            z.writestr(info,item,zipfile.ZIP_DEFLATED,compresslevel=9)
    put('CAM-HOLD.zip',buf.getvalue(),write)
    put('electrical-HOLD.d356',(source/'test.d356').read_bytes(),write)

def store(write):
    files=sorted(p for p in Q.iterdir() if p.name.endswith(('.zip','.csv','.d356','.json')))
    required={'BOM-HOLD.csv','CAM-HOLD.zip','CPL-HOLD.csv','datums-HOLD.csv',
              'electrical-HOLD.d356','fill-HOLD.csv','readback-HOLD.json','stack-HOLD.csv'}
    assert {f.name for f in files}==required and all(f.is_file() and not f.is_symlink() for f in files)
    put('HOLD.sha256',''.join(f"{digest(f.read_bytes())}  {f.name}\n" for f in files).encode(),write)

if __name__=='__main__':
    assert __debug__
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('readback',type=Path,help='private readback folder from design/replay.sh')
    ap.add_argument('--write',action='store_true')
    arg=ap.parse_args()
    prepare(arg.write);stack(arg.write);archive(arg.readback,arg.write)
    import examine
    evidence=examine.run(arg.readback/'geometry.json')
    put('readback-HOLD.json',(json.dumps(evidence,indent=2,sort_keys=True)+'\n').encode(),arg.write)
    import fill
    fill.verify(write=arg.write)
    store(arg.write)
