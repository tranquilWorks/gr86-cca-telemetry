from geom import *
sys.path.insert(0,'src/evidence/native-tools')
from gerbonara import GerberFile
from check_copper_connectivity import film_islands
from shapely.geometry import GeometryCollection
from shapely.ops import nearest_points
sub=Path('cam/factory')
def layer(ext):return [affinity.scale(i,1,-1,origin=(0,0)) for i in film_islands(next(sub.glob('*.'+ext)),GeometryCollection())]
bom=table('BOM');pl=table('CPL');land=table('placement-datums');quote=[dict(references=r['refs'],mpn=r['mpn'],jlc_code=r['code']) for r in csv.DictReader(open('forms/material.csv'))];tp=[]
item=[(ref,r) for r in bom for ref in r['Designator'].split(',')]
byref=dict(item);cpl={r['Designator']:r for r in pl};dat={r['reference']:r for r in land};qref={ref:r for r in quote for ref in r['references'].split()};test={r['ref']:r for r in tp}
print('raw',len(item),len(byref),len(pl),len(cpl),len(dat),len(quote),len(qref),len(set(r['MPN'] for r in bom)),len(tp))
expected={r for r,f in fp.items() if not (f['dnp'] or f['exc'] or f['nopos'])}
assert expected==set(byref)==set(cpl)==set(dat) and len(item)==len(pl)==len(expected)
print('quote diff',set(qref)^expected)
print('missing code',sum(not r['LCSC Part #'] for r in bom),sum(not r['LCSC Part #'] for r in byref.values()),len({r['MPN'] for r in bom if not r['LCSC Part #']}))
print('unique code',len(set(r['LCSC Part #'] for r in bom if r['LCSC Part #'])),'different value strings',[(n,sorted(a)) for n,a in ((k,{r['Comment'] for r in bom if r['MPN']==k}) for k in {r['MPN'] for r in bom}) if len(a)>1][:14])
fitted=expected|{'U401'}
diff=[];rows=[];padissues=[];masknear=[];pasteaudit=[];ch=Counter();mingap=defaultdict(lambda:999)
for l,(ps,ms) in [(0,('gtp','gts')),(3,('gbp','gbs'))]:
 paste=layer(ps);mask=layer(ms);print(L[l],len(paste),len(mask))
 psidx=STRtree(paste);msidx=STRtree(mask)
 for k,m in enumerate(mask):
  for a in msidx.query(m,'dwithin',.2):
   if k<a:mingap[l]=min(mingap[l],m.distance(mask[a]))
  for a in via_tree.query(m,'dwithin',.38):
   dist=m.distance(Vpts[a])-V[a]['d']/2
   if dist<.10:
    hits=[info(i) for i in pad_tree.query(m,'intersects') if l in P[i]['l']]
    masknear.append([L[l],';'.join(hits),*V[a]['xy'],V[a]['n'],V[a]['d'],rd(dist,4)])
 for k,u in enumerate(paste):
  padrefs=[i for i in pad_tree.query(u,'intersects') if l in P[i]['l'] and u.intersection(A[i]).area>.0005]
  owner=set(P[i]['ref'] for i in padrefs)
  nearest=min((u.distance(Vpts[a])-V[a]['d']/2 for a in via_tree.query(u,'dwithin',1.)),default=2.)
  ratio=u.area/(u.length*.12)
  pasteaudit.append([L[l],rd(u.centroid.x),rd(u.centroid.y),';'.join(sorted({info(i) for i in padrefs})),rd(u.area,5),rd(u.length),rd(ratio),rd(nearest,4) if nearest<2 else '>0.8'])
  if len(owner)!=1 or not owner<=expected:padissues.append(('aperture',L[l],owner,rd(u.centroid.x),rd(u.centroid.y)))
 for i,p in enumerate(P):
  if l not in p['l'] or not p['num'] or fp[p['ref']]['l']!=l:continue
  a=A[i];aps=[paste[m] for m in psidx.query(a,'intersects') if a.intersection(paste[m]).area>.001]
  msk=[mask[m] for m in msidx.query(a,'intersects') if a.intersection(mask[m]).area>.001]
  ch[p['ref']]+=len(aps)
  if p['ref'] in expected and p['attr']==1 and not aps:padissues.append(('no paste',info(i)))
  if not msk:padissues.append(('covered?',info(i)))
  if p['ref'] in fitted and p['attr']==1 and p['num'] in ['9','15','17','41','11'] and p['ref'].startswith('U') and a.area>1:
   print('EP',info(i),rd(a.area),rd(sum(a.intersection(m).area for m in msk)),rd(sum(a.intersection(m).area for m in aps)),len(aps))
print('mask min',dict(mingap),'near',len(masknear),'overlap',sum(r[-1]<=0 for r in masknear),masknear[:7])
print('paste #',len(pasteaudit),'area minimum',sorted(pasteaudit,key=lambda r:r[6])[:3],'paste over via',sum(float(r[-1])<=0 for r in pasteaudit if r[-1]!='>0.8'))
print('pad exceptions',len(padissues),padissues[:15])
wr('stencil','side x_mm y_mm lands aperture_mm2 perimeter_mm area_ratio_at_120um via_bore_gap_mm',pasteaudit)
wr('mask-vias','side lands via_x via_y net drill_mm gap_to_opening_mm',sorted(masknear,key=lambda r:r[-1]))
placement=[];court=[];candidates=[]
for r in sorted(fp):
 f=fp[r];c=parts.get(r);p=byref.get(r);face=L[f['l']];ox,oy=f['xy']
 reason=('factory' if p else 'DNP' if f['dnp'] else 'owner' if r=='U401' else 'mechanical' if r.startswith('MH') else 'fixture/open')
 if c is not None:
  dnp=c.find('property[@name="dnp"]') is not None
  ex=c.find('property[@name="exclude_from_bom"]') is not None
  if (dnp,ex)!=(f['dnp'],f['exc']):diff.append((r,'population',dnp,ex,f['dnp'],f['exc']))
  if c.findtext('footprint')!=f['part'] or c.findtext('value')!=f['value']:diff.append((r,'fp/val',c.findtext('footprint'),f['part'],c.findtext('value'),f['value']))
 if r in test:
  t=test[r];pp=pad(r+'.1')
  assert pp['n']==t['net'] and math.dist(pp['xy'],[float(t['KiCad_X_mm']),float(t['KiCad_Y_mm'])])<.00001 and t['probing_side']==face
 if p:
  fields={u.get('name'):u.text or '' for u in c.findall('fields/field')}
  for key,t in [('MPN',fields['SupplierMPN']),('Footprint',f['part']),('Comment',f['value']),('LCSC Part #',fields.get('LCSC',''))]:
   if p[key]!=t:diff.append((r,key,p[key],t))
  q=qref.get(r,{})
  if q.get('mpn')!=p['MPN'] or q.get('jlc_code')!=p['LCSC Part #']:diff.append((r,'quote',q.get('mpn'),p['MPN'],q.get('jlc_code'),p['LCSC Part #']))
  h=cpl[r];datum=dat[r];contact=datum['contact']
  assert math.dist([float(h['Mid X'][:-2]),-float(h['Mid Y'][:-2])],f['xy'])<.000002 and h['Layer']==('Top' if face=='F.Cu' else 'Bottom') and abs((float(h['Rotation'])-f['angle']+180)%360-180)<.00001
  assert any(pp['ref']==r and pp['num']==contact and pp['n']==datum['contact_net'] and math.dist([float(datum['contact_x_mm']),-float(datum['contact_y_mm'])],pp['xy'])<=.000002 for pp in P)
  points=[Point(pp['xy']) for pp in P if pp['ref']==r and pp['num'] and pp['l']]
  center=MultiPoint(points).envelope.centroid
  offset=center.distance(Point(f['xy']))
  pth=any(pp['attr']==0 and pp['ref']==r for pp in P)
  placement.append([r,h['Layer'],ox,-oy,f['angle'],contact,datum['contact_net'],datum['contact_x_mm'],datum['contact_y_mm'],rd(offset),pth,ch[r]])
  if offset>.5:candidates.append((r,rd(offset)))
 others=[(C[r].distance(C[o]),o) for o in fitted if o!=r and fp[o]['l']==f['l']]
 d,other=min(others)
 if r in fitted and d<.25:court.append([r,other,face,rd(d,4),rd(C[r].intersection(C[other]).area,5)])
 rows.append([r,reason,face,ox,oy,f['angle'],f['value'],p['MPN'] if p else c.findtext("fields/field[@name='MPN']",'') if c is not None else '',p['LCSC Part #'] if p else '',f['part'],f['models'],f['refvisible'],other,rd(d,4),ch[r]])
print('diffs',len(diff),Counter(r[1] for r in diff),diff[:6]);print('anchor offsets',len(candidates),sorted(candidates,key=lambda x:-x[1])[:19])
print('courts',len(court),sorted(court,key=lambda a:a[3])[:12])
print('fitted',len(fitted),'native models missing',sum(not fp[k]['models'] for k in fitted),'hidden refs',sum(not fp[k]['refvisible'] for k in fitted))
print('pth',[(r[0],r[-1]) for r in placement if r[-2]])
wr('footprints','reference role face x_mm y_mm theta_deg value mpn catalog footprint native_model_count ref_visible closest_fitted_same_side courtyard_gap_mm pad_aperture_hits',rows)
wr('placements','reference CPL_side CPL_x_mm CPL_y_mm native_deg datum_pin datum_net contact_x_mm contact_y_mm anchor_to_pin_bounds_center_mm has_plated_hole aperture_hits',placement)
wr('tight-courtyards','reference nearest face courtyard_gap_mm overlap_mm2',sorted(court,key=lambda x:x[3]))
json.dump(diff,open('capture/diffs.json','w'))

