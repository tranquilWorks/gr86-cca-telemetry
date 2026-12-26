"""Check reflow registration at real lands in both axes, without solder self-alignment.

This is a procurement screen. Manufacturing must bound net displacement at the
joint, terminal engagement, paste transfer, component deflection and defects.
"""
import math
import sys
import json
from pathlib import Path
from collections import Counter
import shapely as sh
from shapely import affinity as aff
from gerbonara import GerberFile
from plotted import authority,check,E
sys.path.insert(0,str(E.with_name('E915')/'tools'))
from cam_geometry import object_shape

# Gap, metal length, width, minimum and maximum body length, minimum
# transverse width, minimum conductive wrap along the board. Dimensions in mm.
# See the linked mounting tables in the native design record. Cover both
# existing and revised members of each family, irrespective of refdes.
SPECS={
    'Murata18':(.70,.65,.75,1.5,1.7,.70,.20),
    'Murata31':(1.90,1.05,1.60,3.,3.4,1.40,.20),
    'CRCW12HP':(1.50,1.05,1.80,2.9,3.4,1.45,.20),
    'CRCW08HP':(1.,.95,1.45,1.85,2.15,1.10,.15),
    'Murata32':(2.05,1.05,2.20,2.9,3.5,2.30,.30),
    'CGA3':(.70,.75,.75,1.4,1.8,.60,.20),
    'CGA4':(1.,.85,1.15,1.8,2.2,1.05,.20),
    # The same library land covers both rigid and compliant terminations.
    # Combine independent, adverse part-specific dimensions (MOUNTING.md).
    'KEMET06':(.65,.95,1.,1.43,1.77,.65,.20),
    'KEMET08':(.65,1.15,1.45,1.7,2.3,.95,.25),
    'KEMET12':(1.85,1.15,2.70,3.,3.4,2.3,.25),
    "PTFR06":(.85,1.,1.06,1.4,1.8,.60,.10),
    'CRCW06':(.75,.75,1.,1.50,1.65,.75,.10),
    'CRCW06HP':(.75,.75,1.,1.50,1.70,.75,.10),
    'TNPW06':(.70,.90,1.,1.5,1.6,.75,.10),
    'RN73H1J':(1.,.50,.60,1.4,1.8,.70,.20),
    'RU73X2A':(1.,1.,1.35,1.85,2.15,1.10,.20),
}
def group(ref,p):
    m=p.get('MPN','')
    if m.startswith(('GRM188','GCM188')):return 'Murata18'
    if m=='GCM31C5C1H823FA16L':return 'Murata31'
    if m=='CRCW08053R30FKEAHP':return 'CRCW08HP'
    if m=='CRCW120620R0FKEAHP':return 'CRCW12HP'
    if m=='GRM32EC72A106KE05L':return 'Murata32'
    if m.startswith(('CGA3','CGA4')):return m[:4]
    if m.startswith(('C0603','C0805','C1210')) and p['Manufacturer']=='KEMET':return 'KEMET'+m[1:3]
    if ref in ('R511','R521'):
        assert m=='RU73X2A20KLTDF'
        return 'RU73X2A'
    if ref in ('R133','R814','R816'):
        assert m==('RN73H1JTTD4072A05' if ref=='R816' else 'RN73H1JTTD3322A05')
        return 'RN73H1J'
    if ref=='R203':
        assert m=='PTFR0603Q1K00N9'
        return 'PTFR06'
    if ref=='R1407':
        assert m=='CRCW06031K00FKEA'
        return 'CRCW06'
    if ref=='R807':
        assert m=='CRCW060347R0FKEA'
        return 'CRCW06'
    if ref in ('R822','R828'):
        assert m=={'R822':'CRCW0603150RFKEAHP','R828':'CRCW0603220RFKEAHP'}[ref]
        return 'CRCW06HP'
    if ref in ('R532','R416','R204','R201','R1104','R810','R829','R830','R159','R164','R166','R167','R509','R808','R809','R811','R818','R826','R827','R1405','R1406'):
        assert m.startswith('TNPW0603')
        return 'TNPW06'
    return None

def screen(cross,center,along,across,spec,shift=.175,yaw=2):
    """Certify a common rectangular patch. All errors oppose independently.

    cross is the intersection of actual extracted copper, mask opening
    and stencil in the part frame. For each trial inset, keep an inscribed
    rectangle that is inside all three. Each coordinate of the relative
    placement and registration error can take either sign independently.
    No credit for a rounded corner beyond the certified rectangle.
    """
    gap,length,width,lo,hi,breadth,term=spec
    assert abs(center*2-along-gap)<.000005 and abs(along-length)<1e-6 and abs(across-width)<1e-6
    assert abs(cross.centroid.x-center)<.0015 and abs(cross.centroid.y)<.0015
    x0,y0,x1,y1=cross.bounds
    assert max(abs(a-b)for a,b in zip((x0,y0,x1,y1),(center-length/2,-width/2,center+length/2,width/2)))<.007
    rad=math.radians(yaw)
    # Use a vertical chord on both sides. A convex hull is not substituted
    # for the actual plots. covers() must succeed on the entire rectangle.
    best=(0.,0.,0.,0.,0.)
    for i in range(21):
        dx=.003+min(length,width)*.25*(i/20)
        a=center-length/2+dx
        z=center+length/2-dx
        ys=[]
        for x in (a,z):
            chord=cross.intersection(sh.LineString([(x,-width),(x,width)]))
            if chord.is_empty:break
            ys.append(min(-chord.bounds[1],chord.bounds[3]))
        if len(ys)!=2:continue
        y=min(ys)-.002
        if y<=0 or not cross.covers(sh.box(a,-y,z,y)):continue
        # A point at (u,v) rotates by up to theta. In x bound the change
        # by u*(1-cos theta) + |v|*sin theta, in y by |u|*sin theta
        # relative to the full half-height of the patch.
        h=min(breadth/2,y-shift-hi/2*math.sin(rad))
        if h<=0:continue
        error=shift+hi/2*(1-math.cos(rad))+h*math.sin(rad)
        # Terminal x spans [end-term,end]. Intersection length with an
        # interval is trapezoidal vs end, so the smaller endpoint suffices.
        u=min(min(end,z-error)-max(end-term,a+error)for end in (lo/2,hi/2))
        if u>0:best=max(best,(2*h*u,u,2*h,dx,y))
    assert best[0]>0 and best[1]>.075 and best[2]>.10,best
    return best

def objects(folder,suffix):
    film=GerberFile.open(next(folder.glob('*.g'+suffix)))
    objects=film.objects
    assert all(o.polarity_dark for o in objects)
    return sh.STRtree([aff.scale(object_shape(o),yfact=-1,origin=(0,0))for o in objects])

def flash(tree,p):
    indices=tree.query(sh.Point(p),predicate='within')
    assert len(indices)==1,(p,indices)
    return tree.geometries[indices[0]]

def reject(*args,**kw):
    try:screen(*args,**kw)
    except AssertionError:return
    raise AssertionError('unsafe or stale land accepted')

def main(work,write):
    b,identity=authority(work)
    parts=json.loads((E/'parts.json').read_text())
    selected={r:group(r,p) for r,p in parts.items()if r.startswith(('C','R')) and not p['dnp'] and group(r,p)}
    by_group=Counter(selected.values())
    print('Reflow checks',by_group)
    assert by_group==dict(Murata18=75,Murata31=3,Murata32=2,CRCW12HP=1,CGA3=3,CGA4=5,KEMET06=6,KEMET08=4,KEMET12=2,TNPW06=21,RN73H1J=3,RU73X2A=2,CRCW08HP=1,CRCW06HP=2,CRCW06=2,PTFR06=1)
    plots={l:tuple(objects(work/'readback/films',e+s) for s in 'sp') for l,e in ((0,'t'),(5,'b'))}
    prior=json.loads((work/'e919.json').read_text())
    rows=[]
    for ref,g in sorted(selected.items()):
        a=b['fp'][ref]
        base=prior['fp'].get(ref)
        now=sorted((p for p in b['p'] if p['ref']==ref),key=lambda p:p['num'])
        assert [p['num'] for p in now]==['1','2'] and all(p['shape']==4 for p in now)
        n=0
        for pad,sign in zip(now,(-1,1),strict=True):
            x,y=pad['xy']
            mask,paste=(flash(t,(x,y))for t in plots[a['l']])
            copper=sh.Polygon(pad['poly'][0])
            assert len(pad['poly'])==1 and len(pad['l'])==1 and pad['l'][0]==a['l']
            assert copper.is_valid and all(g.covers(sh.Point(x,y))for g in (copper,mask,paste))
            assert abs(copper.area-paste.area)<.004
            overlap=paste.intersection(mask).intersection(copper)
            dx,dy=a['xy']
            def local(o):
                o=aff.translate(o,-dx,-dy)
                return aff.rotate(o,a['angle']+(180 if sign==-1 else 0),origin=(0,0))
            p=local(sh.Point(x,y));c=local(overlap)
            assert abs(p.y)<.000002
            ratio=paste.area/(.120*paste.length)
            assert ratio>=.66
            args=(c,p.x,*pad['size'],SPECS[g])
            tight=g=='RN73H1J'
            shift,yaw=(.05,1) if tight else (.175,2)
            area,length,width,inset,ystop=screen(*args,shift=shift,yaw=yaw)
            if tight:
                assert length>=.095 and width>=.340,(ref,length,width)
                reject(*args,shift=.175,yaw=2)
            reject(*args,shift=.7)
            reject(aff.translate(c,.025,0),*args[1:],shift=shift,yaw=yaw)
            reject(c,p.x+.01,*args[2:],shift=shift,yaw=yaw)
            n+=3
            old=next((q for q in prior['p']if q['ref']==ref and q['num']==pad['num']),None)
            loss=(sh.Polygon(old['poly'][0]).area-paste.area) if old else None
            rows.append(dict(ref=ref,pin=pad['num'],group=g,MPN=parts[ref]['MPN'],land=a['part'],side=a['l'],
                prior_land=base['part'] if base else '',gap_mm=2*p.x-pad['size'][0],length_mm=pad['size'][0],
                width_mm=pad['size'][1],paste_mm2=paste.area,old_copper_less_new_paste_mm2=loss,
                area_ratio_120um=ratio,registered_overlap_mm2=area,axial_mm=length,transverse_mm=width,
                shift_per_axis_mm=shift,yaw_deg=yaw,certificate_inset_mm=inset,certificate_half_width_mm=ystop,status='HOLD'))
        assert n==6
    by_pair={}
    for r in rows:
        area=r['paste_mm2']
        assert abs(area-by_pair.setdefault(r['ref'],area))<.00001
    for col in ('registered_overlap_mm2','area_ratio_120um','axial_mm','transverse_mm'):
        v=min(rows,key=lambda r:r[col])
        print(col,v['ref'],v[col])
    check('reflow-HOLD.csv',rows,write)
    check('reflow-HOLD.json',dict(**identity,groups=by_group,lands=len(rows),negative_tests=3*len(rows)+6,
          tight_group='RN73H1J',tight_axis_mm=.050,tight_yaw_degrees=1,shift_per_axis_mm=.175,yaw_degrees=2,manufacturing='HOLD'),write)

if __name__=='__main__':
    assert __debug__ and sys.argv[2:] in ([],['--write'])
    main(Path(sys.argv[1]).resolve(),len(sys.argv)==3)
