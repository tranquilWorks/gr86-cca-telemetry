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
# Compare native geometry against E9.19 at nm resolution, including
# multiplicities. Retagged SD branches are copper changes on both nets.
from hashlib import sha256
prev=data(W/'baseline/evidence/board.json')
place=data(E/'placement.json')
assert [len(prev[k]) for k in 'tvpz']==[4444,749,1275,79]
def items(x,k):
    # Fill tessellations are checked separately by rebuild.py.
    return Counter(json.dumps({name:v for name,v in t.items() if name!='fill'},
                              sort_keys=True,separators=(',',':')) for t in x[k])
def digest(rows):return sha256(('\n'.join(sorted(rows.elements()))+'\n').encode()).hexdigest()
delta=[];details['geometry']={};gone=Counter()
for key,name in zip('tvpz',['segment','via','land','zone']):
    a,c=items(prev,key),items(d,key)
    if key=='z':assert a<=c and c.total()==99
    common=a&c
    details['geometry'][name]=dict(inherited=common.total(),removed=(a-c).total(),
        added=(c-a).total(),original_sha256=digest(a),current_sha256=digest(c))
    for change,rows in [('removed',a-c),('added',c-a)]:
        by_net=defaultdict(Counter)
        for line,number in rows.items():
            net=json.loads(line)['n']
            by_net[net][line]=number
            if key in 'tv' and change=='removed':gone[net]+=number
        for net,ls in sorted(by_net.items()):
            delta.append(dict(feature=name,change=change,net=net,count=ls.total(),sha256=digest(ls)))
save('geometry-delta-HOLD.csv',delta)
removed=Counter(place['withdrawn_copper_items'])
details['withdrawn_by_generator']=removed
# An inherited GND-to-+3V3 repair and the card half of each bidirectional
# signal are net reassignments rather than physical withdrawals.
assert gone-removed==Counter(SD_DAT0=9,SD_CMD=9,GND=1) and not removed-gone,(gone-removed,removed-gone)
details['untouched_footprint_coordinates']=0
for r in f.keys() & prev['fp'].keys():
    if r in place['positions_mm_deg_side']:continue
    assert all(f[r][key]==prev['fp'][r][key]for key in ('xy','l','angle')),r
    details['untouched_footprint_coordinates']+=1
court={r:poly(m['court']) for r,m in f.items()}
assert all(not g.is_empty for g in court.values())
assert items(b,'z')<=items(d,'z')
def frozen(x,k,names):
    return sorted(json.dumps(t,sort_keys=True)for t in x[k]if t['n']in names)
for k in ['t','v']:
    for n in ['USB_DP','USB_DM','SD_CLK_MCU','SD_DAT1','GPS_EXT_ANT']:
        if k=='t' and n in ('USB_DP','USB_DM'):
            previous=Counter(frozen(b,k,[n]))
            current=Counter(frozen(d,k,[n]))
            count=3 if n=='USB_DP' else 7
            assert (previous-current).total()==(current-previous).total()==count
            for entry in (previous-current)+(current-previous):
                p=json.loads(entry)
                assert p['l']==0 and p['w']==(.22 if n=='USB_DP' else .18)
                assert all((66<=x<=70 and 5<=y<=10) if n=='USB_DP' else
                           (18<=x<=21 and -3.5<=y<=-1.5) for x,y in (p['a'],p['b']))
        elif n=='SD_CLK_MCU' and k=='t':
            # Move the termination onto the Vishay E912 lands.
            assert {(tuple(t['a']),tuple(t['b']),t['l'],t['w']) for t in d[k] if t['n']==n}=={
                ((76.604766,31.75),(76.604766,32.490234),0,.20),
                ((76.604766,32.490234),(75.25,33.845),0,.20)}
        else:
            assert frozen(d,k,[n])==frozen(b,k,[n]),(n,k)
        if k=='t':assert frozen(d,k,[n]),n
for r,v in b['fp'].items():
    if not (r.startswith(('MH','TP','J'))or r in ['F1','U401','U201','R1401','R1403','C127','C128','D501']):continue
    if r=='TP304':
        assert v['xy']==[29.,9.9] and f[r]['xy']==[28.95,9.30] and f[r]['l']==5
    elif r=='J401':
        assert v['xy']==[65.3,8.8] and f[r]==dict(v,xy=[65.775,8.8])
    elif r=='R1401':
        # Preserve every probe and land attribute. Only the fitted TCR
        # changes from the historical 5 ppm/K part.
        assert v['value']=='4.99k /0.01% 5ppm'
        assert parts[r]['MPN']=='RNCF0603TKW4K99'
        assert f[r]==dict(v,value='4.99k /0.01% 2ppm')
    else:assert f[r]==v,r
    original=[p.copy() for p in b['p'] if p['ref']==r]
    for p in original:
        if r=='J801' and p['num'] in ('3','7'):p['n']+='_CARD'
        if r=="U201" and p["num"] in ("19","20","33"):p["n"]="/ESP32/"+{"19":"MOSI_OUT","20":"SCK_OUT","33":"CS_OUT_N"}[p["num"]]
        if not p['num']:continue
        if r=='TP304' or r in REFS or r in ('J202','J203') or (r=='J1201' and p['num']=='S1'):
            now,=[z for z in match(r) if z['num']==p['num'] and (r=='TP304' or z['xy']==p['xy'])]
            if r=='TP304':p['xy']=f[r]['xy']
            elif r in REFS:p['size']=[1.85,1.85]
            elif r=='J1201':p['size']=[fmt(u+.2) for u in p['size']]
            else:p.update(size=[2.,2.],drill=[1.2,1.2])
            p['poly']=now['poly']
    assert match(r)==original,r
assert min(t['w']for t in d['t']if t['l']in (0,5))>=.16
assert min(t['w']for t in d['t'])>=.15
assert min(v['d']for v in d['v'])>=.20
assert all(min(p['size'])>=.25 for p in d['p'] if p['num'] and p['l'] and max(p['drill'])==0)
details['track_counts_L1_to_L6']=[sum(t['l']==i for t in d['t'])for i in range(6)]
details['vias']=len(d['v'])
details['zone_layers']=len(d['z'])
details['zone_fill_areas_mm2']=[{n:fmt(poly([ring for z in d['z'] if z['n']==n and z['l']==layer for ring in z['fill']]).area)
    for n in sorted(set(z['n']for z in d['z']if z['l']==layer and z['fill']))}for layer in range(6)]
layers=copper(d)
pins={p['ref']+'.'+p['num']:p for p in d['p']if p['ref']in REFS and p['num']}
assert len(pins)==42 and all(p['size']==[1.85,1.85] and p['drill']==[1.02,1.02] for p in pins.values())
assert sum(1 for p in d['p']if p['ref']in REFS and not p['num'] and p['drill']==[3.,3.])==9
details['connector_clearance_mm']={}
for ref in sorted(set(REFS)|{'J202','J203','J1201'}):
    gap,z=min((court[ref].distance(g),r) for r,g in court.items()if f[r]['l']==f[ref]['l'] and r!=ref)
    details['connector_clearance_mm'][ref]=dict(nearest=z,courtyard=fmt(gap),paired_150um=fmt(gap-.3))
gap=court['J706'].distance(court['R1215'])
assert fmt(gap-.3)>=.095
details['J706_R1215_paired_150um_mm']=fmt(gap-.3)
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
details['bores']=dict(round_plated=len(d['v'])+sum(p['drill'][0]==p['drill'][1]>0 and bool(p['num']) for p in d['p']),
                      plated_slots=sum(p['drill'][0]!=p['drill'][1] and bool(p['num'])for p in d['p']),
                      npth=sum(max(p['drill'])>0 and not p['num'] for p in d['p']))
assert details['bores']==dict(round_plated=48+len(d["v"]),plated_slots=4,npth=21)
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
        g=mask[tree.nearest(sh.Point(x,-y))]
        delta=fmt(max(0.,g.distance(sh.Point(x,-y))-v['d']/2))
        if delta>.251:continue
        annulus=fmt(delta-(v['w']-v['d'])/2)
        exposed=h.intersection(g).area
        if exposed>0:
            ref,no=('U121','31') if layer==0 else ('U151','17')
            pad,=[p for p in match(ref) if p['num']==no]
            assert v['n']=='GND' and v['d']==.2 and poly(pad['poly']).contains(sh.Point(x,y).buffer(.1)),(v,layer)
        via_rows.append(dict(side=face(layer),net=v['n'],x=x,y=y,drill=v['d'],od=v['w'],drill_mask_mm=fmt(delta),
            exposed_mm2=fmt(exposed),annulus_mask_mm=fmt(annulus),action='fill and cap' if annulus<=.05 else 'confirm tent or cap'))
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
assert details['via_exposed']==12
oldvia=read(E.with_name('E919')/'checks/via-requests-HOLD.csv')
def via_keys(rows):
    return {(r['side'],r['net'],float(r['x']),float(r['y'])):r['action'] for r in rows}
oldk,newk=map(via_keys,(oldvia,via_rows))
assert len(oldk)==79 and len(set(z[2:] for z in oldk))==78
assert len(newk)==len(via_rows)
for keys in (oldk,newk):assert sum(z[2:]==(45.625,19.) for z in keys)==2
save('via-transition-HOLD.csv',[dict(face=k[0],net=k[1],x=k[2],y=k[3],
    previous=oldk.get(k,'-'),present=newk.get(k,'-'),status='HOLD') for k in sorted(oldk.keys()|newk.keys())])
details['via_distinct_drills']=len(set(z[2:] for z in newk))
details['connector_clearance_mm']=dict(sorted(details['connector_clearance_mm'].items()))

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
    if key=='TP304':
        assert (r['X_native_mm'],r['Y_native_mm'])==('29.00','9.90')
        r.update(X_native_mm='28.95',Y_native_mm='9.30')
    assert p['l']==[{'Top':0,'Bottom':5}[r['side']]] and f[key]['l']==p['l'][0],r
    assert p['n']==r['net'] and p['xy']==[float(r['X_native_mm']),float(r['Y_native_mm'])]
    r['connection']={'TP123':'U121.24','TP124':'U121.16','TP152':'U151.17','TP153':'U151.14','TP507':'R509.1'}.get(key,r['connection'])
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
added=set(data(E/'placement.json')['positions_mm_deg_side'])|{'C132','R153','R156','C170','C802','C805','Q121','C140','R174','R125','R126','C407','L121','C156','C204','C139','R138','U405','U801','R155','C134','R122','R123'}
added |= {r for r,p in parts.items() if p.get("Footprint","").startswith(("RevB:E920_","RevB:E921_"))}
assert {r for r,v in court.items() if v.intersects(patch)}=={"U401"}
assert {p['ref']for p in d['p'] if p['num']}>=added
assert all(court[r].disjoint(patch) for r in added),[r for r in added if court[r].intersects(patch)]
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
