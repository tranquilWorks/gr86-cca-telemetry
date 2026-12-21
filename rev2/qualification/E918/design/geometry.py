"""Read native K9 polygons and temporary mask/paste plots. No fabrication outputs."""
import sys,json,csv,math,io
from pathlib import Path
from collections import Counter,defaultdict
import shapely as sh
from shapely.affinity import scale,rotate
from gerbonara import GerberFile

E=Path(__file__).resolve().parents[1]
W=Path(sys.argv[1]).resolve()
assert __debug__ and sys.argv[2:] in ([],['--write'])
sys.path.insert(0,str(E.parents[1]/'reviews/ASC-R2D-B3-E6-engineering/tools'))
sys.path.insert(0,str(E.with_name('E915')/'tools'))
from cam_geometry import object_shape
from headers import copper,REFS
def save(name,rows):
    dst=E/'checks'/name
    if isinstance(rows,dict):s=json.dumps(rows,indent=2,sort_keys=True,allow_nan=False)+'\n'
    else:
        out=io.StringIO()
        w=csv.DictWriter(out,fieldnames=rows[0],lineterminator='\n')
        w.writeheader();w.writerows(rows);s=out.getvalue()
    if sys.argv[2:]:dst.write_text(s)
    else:assert dst.read_text()==s,name
def read(path):
    with path.open() as f:return list(csv.DictReader(f))
def data(path):return json.loads(path.read_bytes())
def face(l):return {0:'Top',5:'Bottom'}[l]
def poly(seq):return sh.union_all([sh.Polygon(x).buffer(0) for x in seq if len(x)>2])
def fmt(v):return round(float(v),6)
def plot(ext):return GerberFile.open(next((W/'readback/films').glob('*.'+ext))).objects
def match(name):return [p for p in d['p']if p['ref']==name]
d=data(W/'evidence/board.json')
b=data(W/'original.json')
f=d['fp']
parts=data(E/'parts.json')
details={'status':'HOLD'}
# Verify every retained route, not only high-speed nets. A net-count
# comparison alone cannot catch a moved segment or a like-for-like swap.
prev=data(W/'baseline/evidence/board.json')
assert len(prev['t'])==4463 and len(prev['v'])==750
assert [dict(z,fill=[]) for z in d['z']]==[dict(z,fill=[]) for z in prev['z']]
removed=[]
for k in ['t','v']:
    def packed(x):return Counter(json.dumps(t,sort_keys=True) for t in x[k])
    old=packed(prev);new=packed(d)
    assert not new-old
    for line in sorted((old-new).elements()):
        t=json.loads(line)
        removed.append(dict(kind='via' if k=='v'else 'trace',net=t['n'],geometry=line,status='retired'))
m=Counter(r['net']for r in removed)
assert m==data(E/'placement.json')['withdrawn_copper_items']=={'+3V3':11,'3V3_BULK_CT':3,'SD_QOD':4,'GND':2}
assert [r['net']for r in removed if r['kind']=='via']==['+3V3']
save('retired-copper.csv',removed)
details['withdrawn']=dict(m)
details['untouched_footprint_coordinates']=0
for r in f.keys() & prev['fp'].keys():
    if r in data(E/'placement.json')['positions_mm_deg_side']:continue
    assert all(f[r][key]==prev['fp'][r][key]for key in ('xy','l','angle')),r
    details['untouched_footprint_coordinates']+=1
court={r:poly(m['court']) for r,m in f.items()}
assert all(not g.is_empty for g in court.values())
assert [dict(z,fill=[])for z in d['z']]==[dict(z,fill=[])for z in b['z']]
assert len(d['z'])==79
def frozen(x,k,names):
    return sorted(json.dumps(t,sort_keys=True)for t in x[k]if t['n']in names)
for k in ['t','v']:
    for n in ['USB_DP','USB_DM','SD_CLK','SD_CLK_MCU','SD_DAT0','SD_DAT1','SD_DAT2','SD_DAT3','GPS_EXT_ANT']:
        assert frozen(d,k,[n])==frozen(b,k,[n]),(n,k)
        if k=='t':assert frozen(d,k,[n]),n
for r,v in b['fp'].items():
    if r.startswith(('MH','TP','J'))or r in ['F1','U401','U201','R1401','R1403','C127','C128','D501']:
        assert f[r]==v,r
        assert match(r)==[p for p in b['p'] if p['ref']==r],r
assert min(t['w']for t in d['t'])>=.15
assert min(v['d']for v in d['v'])>=.20
assert all(min(p['size'])>=.25 for p in d['p'] if p['num'] and p['l'] and max(p['drill'])==0)
details['track_counts_L1_to_L6']=[sum(t['l']==i for t in d['t'])for i in range(6)]
details['vias']=len(d['v'])
details['zone_layers']=len(d['z'])
details['zone_fill_areas_mm2']=[{n:fmt(poly([ring for z in d['z'] if z['n']==n and z['l']==layer for ring in z['fill']]).area)
    for n in sorted(set(z['n']for z in d['z']if z['l']==layer and z['fill']))}for layer in range(6)]
# Repeat the OD sensitivity on this actual refill, matching historical traces by geometry.
layers=copper(d)
pins={p['ref']+'.'+p['num']:p for p in d['p']if p['ref']in REFS and p['num']}
assert len(pins)==42
pegs=[p for p in d['p']if p['ref'] in REFS and not p['num'] and p['drill']==[3.,3.]]
assert len(pegs)==9
olds=read(E.with_name('E916')/'manufacturing/all-conflicts-HOLD.csv')
hist=[r for r in olds if r['feature'].startswith('seg')]
assert (len(hist),len({r['feature']for r in hist}),len({r['pin']for r in hist}))==(31,27,14)
oldidx={json.dumps(t,sort_keys=True):i for i,t in enumerate(b['t'])}
trials=[]
for name,p in sorted(pins.items()):
    assert p['size']==[1.55,1.55]and p['drill']==[1.02,1.02]
    pt=sh.Point(p['xy'])
    square=p['num']=='1'
    pat=poly(p['poly']) if square else pt
    for layer,(items,idx) in enumerate(layers,1):
        for j in idx.query(pt,predicate='dwithin',distance=5):
            key,n,r,g=items[j]
            if n==p['n'] or key==name:continue
            gap=fmt(pat.distance(g)-r-(0 if square else .775))
            assert gap>=.15,(name,gap)
            if gap>=.225:continue
            legacy=''
            if key.startswith('seg'):
                t=d['t'][int(key[3:])]
                legacy='seg'+str(oldidx[json.dumps(t,sort_keys=True)])
            point=sh.shortest_line(pat,g).coords[-1]
            trials.append(dict(pin=name,layer=layer,issue=legacy or 'refill',net=n,near_x=fmt(point[0]),near_y=fmt(point[1]),
                       actual_mm=gap,trial_mm=fmt(gap-.075),shortfall_mm=fmt(.225-gap),status='HOLD'))
trials.sort(key=lambda x:tuple(x.values()))
seen={(t['pin'],t['issue'],t['net'],t['actual_mm'])for t in trials if t['issue']!='refill'}
expect={(t['pin'],t['feature'],t['net'],float(t['old_mm']))for t in hist}
assert seen==expect,(expect-seen,seen-expect)
save('header-growth-HOLD.csv',trials)
details['header']={'pairs':len(trials),'fixed_pairs':len(seen),'distinct_traces':len({v[1]for v in seen}),
 'pins_with_fixed_obstruction':len({v[0]for v in seen}),'trial_min_mm':min(r['trial_mm']for r in trials)}
print('header',details['header'])
# PTH, NPTH and via spacings. Use the actual oblong drill centreline.
drills=[]
for v in d['v']:drills.append(('via',v['d']/2,sh.Point(v['xy'])))
for p in d['p']:
    w,h=p['drill']
    if max(w,h)==0:continue
    x,y=p['xy']
    r=min(w,h)/2
    if w==h:g=sh.Point(x,y)
    else:
        assert max(w,h)>=2*min(w,h) and min(w,h)>=.5
        u=abs(w-h)/2
        g=rotate(sh.LineString([(x-u,y),(x+u,y)]),-p['ang']+(90 if h>w else 0),origin=(x,y))
    if p['num']:assert min((a-b)/2 for a,b in zip(p['size'],p['drill']))>=.254
    drills.append((p['ref']+'.'+p['num'],r,g))
tree=sh.STRtree([x[-1]for x in drills])
mins={};mins2={}
for i,(name,r,g) in enumerate(drills):
    for j in tree.query(g,predicate='dwithin',distance=4):
        if i>=j:continue
        name2,r2,g2=drills[j]
        n=('via-via' if name2=='via'else 'via-pad' if name=='via' else 'pad-pad')
        gap=fmt(g.distance(g2)-r-r2)
        mins[n]=min(gap,mins.get(n,10))
        assert gap>=(.20 if n=='via-via'else .45),(name,name2,gap)
    for layer,(items,idx) in enumerate(layers,1):
        if name=='via':
            net=d['v'][i]['n'];kind='via';minimum=.20
        else:
            ref,num=name.split('.');net=next(p['n'] for p in match(ref) if p['num']==num)
            kind='pth' if num else 'npth';minimum=(.28 if layer in (1,6) else .30) if num else .20
        for j in idx.query(g,predicate='dwithin',distance=2.5):
            key,n,rad,other=items[j]
            if n==net and kind!='npth':continue
            gap=fmt(g.distance(other)-rad-r)
            mins2[kind]=min(mins2.get(kind,10),gap)
            assert gap>=minimum-.000002,(name,key,gap,layer)
details['drill_spacing_mm']=mins;details['drill_to_unlike_copper_mm']=mins2
print('drills',mins,mins2)
# Mask and paste come from an isolated plot. Keep all contacts and five DNIs paste free.
assert set(data(W/'excluded.json'))==set('C203 D1203 R1006 R1217 R306 U401'.split())
via_rows=[];ap=defaultdict(list);mask_results={}
for layer,ext in [(0,'t'),(5,'b')]:
    openings=plot('g'+ext+'s')
    assert all(o.polarity_dark for o in openings)
    mask=list(sh.get_parts(sh.union_all([object_shape(o) for o in openings])))
    tree=sh.STRtree(mask)
    gaps=[fmt(g.distance(mask[j]))for i,g in enumerate(mask) for j in tree.query(g,predicate='dwithin',distance=.35) if i<j]
    for v in d['v']:
        x,y=v['xy'];h=sh.Point(x,-y).buffer(v['d']/2,quad_segs=48)
        g=mask[tree.nearest(h)]
        delta=g.distance(h)
        if delta>=.251:continue
        annulus=delta-(v['w']-v['d'])/2
        exposed=h.intersection(g).area
        if exposed>0:assert layer==0 and v['n']=='GND' and abs(abs(x-47.1)-.5)<1e-6 and abs(y-25.625)<1.72,(v,layer)
        via_rows.append(dict(side=face(layer),net=v['n'],x=x,y=y,drill=v['d'],od=v['w'],drill_mask_mm=fmt(delta),
            exposed_mm2=fmt(exposed),annulus_mask_mm=fmt(annulus),action='fill and cap' if annulus<.05 else 'confirm tent or cap'))
    stencil=plot('g'+ext+'p')
    expect_sites={r for r,p in parts.items()if p.get('Assembly')=='FACTORY_SMT' and f[r]['l']==layer}
    assert {o.attrs['.C'][0]for o in stencil}==expect_sites
    for o in stencil:
        assert o.polarity_dark
        ap[o.attrs['.C'][0]].append(object_shape(o))
    mask_results[face(layer)]={'openings':len(mask),'min_web_mm':min(gaps),'webs_under_200um':sum(g<.199999 for g in gaps),
      'smt_sites':len(expect_sites),'paste_objects':len(stencil),'paste_regions':len(sh.get_parts(sh.union_all([object_shape(o)for o in stencil])))}
print('paste',mask_results)
save('via-requests-HOLD.csv',sorted(via_rows,key=lambda r:(r['side'],r['x'],r['y'])))
details.update(mask_paste=mask_results,via_requests=dict(Counter(x['action']for x in via_rows)),via_exposed=sum(t['exposed_mm2']>0 for t in via_rows))
assert details['via_exposed']==8
assert len(ap)==sum(1 for p in parts.values() if p.get('Assembly')=='FACTORY_SMT')
assert all(len(ap[k])==2 and all(abs(g.area-2.474)<.002 for g in ap[k])for k in ['C127','C128'])
ep=next(p for p in match('U121')if p['num']=='31')
assert ep['size']==[1.8,4.5] and ep['n']=='GND'
epg=scale(poly(ep['poly']),1,-1,origin=(0,0))
regs=[g for g in ap['U121'] if epg.covers(g.centroid)]
assert len(regs)==8 and len(ap['U121'])==38
details['EP_coverage_percent']=fmt(100*sum(g.area for g in regs)/(1.8*4.5))
details['U121_min_area_ratio_120um']=fmt(min(o.area/(o.length*.12)for o in ap['U121']))
print(details['via_requests'],'EP',details['EP_coverage_percent'])
# Check negative controls and retain the canonical net membership at every former probe.
probes=read(E.with_name('E914')/'package/review/probes.csv')
for r in probes:
    key=r['reference']
    p,=match(key)
    assert p['n']==r['net'] and p['xy']==[float(r['X_native_mm']),float(r['Y_native_mm'])]
    r['connection']={'TP123':'U121.24','TP124':'U121.16'}.get(key,r['connection'])
    ref,pin=r['connection'].split('.')
    assert any(x['num']==pin and x['n']==p['n']for x in match(ref)),r
    dist,ref=min((sh.Point(p['xy']).distance(g),z)for z,g in court.items() if z!=key and f[z]['l']==f[key]['l'])
    r.update(nearest_court=ref,center_to_court_mm=fmt(dist),status='HOLD')
save('probe-access-HOLD.csv',probes)
details['probe_min_court_mm']=min(p['center_to_court_mm']for p in probes)
for r in ['R1401','R1403']:
    for pin in match(r):
        if not pin['num']:continue
        assert any(p['reference']==r and p['pad']==pin['num'] and
            poly(pin['poly']).contains(sh.Point(float(p['x_mm']),float(p['y_mm'])).buffer(.08))
            for p in read(E.with_name('E914')/'package/review/fixture.csv'))
joints=[]
for p in d['p']:
    ref=p['ref']
    if not p['num']or max(p['drill'])==0:continue
    assert parts[ref].get('Assembly')=='FACTORY_THT' or (ref=='J1201' and p['num']=='S1')
    joints.append(dict(ref=ref,mpn=parts[ref]['MPN'],face=face(f[ref]['l']),pin=p['num'],net=p['n'],x=p['xy'][0],y=p['xy'][1],
             drill_x=p['drill'][0],drill_y=p['drill'][1],status='HOLD'))
assert len(joints)==52
save('manual-joints-HOLD.csv',sorted(joints,key=lambda r:tuple(r.values())))
patch=sh.box(47.7,0,61.3,17.4)
added=set(data(E/'placement.json')['positions_mm_deg_side'])|{'L121','C156','C204','C139','R138','U405','U801','R155','C134','R122','R123'}
assert {p['ref']for p in d['p'] if p['num']}>=added
assert all(court[r].disjoint(patch) for r in added)
details['distance_to_patch_mm']={r:fmt(court[r].distance(patch))for r in sorted(added)}
details['nearest_courts']={}
for r in sorted(added|{'J201','U401','J706','D501','J701','R1401','R1403','C127','C128'}):
    dist,near=min((court[r].distance(g),z)for z,g in court.items()if z!=r and f[z]['l']==f[r]['l'])
    details['nearest_courts'][r]=[near,fmt(dist)]
details['C407_top_tool_clearance_mm']={}
for p in match('C407'):
    dist,r=min((poly(p['poly']).distance(g),z)for z,g in court.items()if f[z]['l']==0)
    details['C407_top_tool_clearance_mm'][p['num']]=[r,fmt(dist)]
print('probe min',details['probe_min_court_mm'],'C407 tool',details['C407_top_tool_clearance_mm'])
# Nominal C407 bore and annular geometry. Measure unrelated copper on
# the actual refill, including every inner layer and both outer layers.
c407=[]
for p in match('C407'):
    i=p['num'];pt=sh.Point(p['xy']);pad=poly(p['poly'])
    assert p['size']==[2.60,2.60] and p['drill']==[1.50,1.50]
    assert p['xy']==[42.08 if i=='1' else 30.28,-4.57]and f['C407']['l']==5
    assert pad.covers(pt.buffer(1.295))
    for level,(its,idx) in enumerate(layers,1):
        neighbors=[]
        for j in idx.query(pt,predicate='dwithin',distance=20):
            key,n,r,g=its[j]
            if n==p['n'] or key=='C407.'+i:continue
            neighbors.append((pt.distance(g)-r-.75,pad.distance(g)-r,key,n))
        nearest=min(neighbors)
        ng=min(neighbors,key=lambda w:w[1])
        c407.append(dict(pin=i,layer=level,bore_neighbor=nearest[3],bore_gap_mm=fmt(nearest[0]),
            land_neighbor=ng[3],land_gap_mm=fmt(ng[1]),status='HOLD'))
assert len(c407)==12 and min(x['land_gap_mm']for x in c407)>=.15
save('C407-clearance-HOLD.csv',c407)
details['C407_min_bore_copper_mm']=min(x['bore_gap_mm']for x in c407)
details['C407_min_pad_copper_mm']=min(x['land_gap_mm']for x in c407)
details['C407_courtyard']=list(map(fmt,court['C407'].bounds))
details['C407_back_neighbors']={r:fmt(court['C407'].distance(g)) for r,g in court.items()
    if f[r]['l']==5 and r!='C407' and court['C407'].distance(g)<1}
details['C407_center']=f['C407']['xy']
details['C407_closest_top_tool_radius_mm']=fmt(min(sh.Point(p['xy']).distance(g)
    for p in match('C407') for r,g in court.items() if f[r]['l']==0))
save('geometry-HOLD.json',details)
