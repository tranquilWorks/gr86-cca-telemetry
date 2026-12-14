"""Service references and process sensitivity from the native board. Coordinates in mm."""
import csv,math,json,itertools,collections
from pathlib import Path
from reportlab.pdfgen.canvas import Canvas
from reportlab.lib.colors import HexColor
def read(f):return list(csv.DictReader(open(f+'.csv')))
def save(name,cols,data):
 with open(name+'.csv','w') as out:
  w=csv.writer(out,lineterminator='\n')
  w.writerow(cols.split());w.writerows(data)
b=json.load(open('evidence/board.json'));p=b['p'];fp=b['fp']
f={r['reference']:r for r in read('review/footprints')}
old={r['reference']:r for r in read('start/footprints')}
def place(r):return ' '.join(r[k] for k in ('x_mm','y_mm','face','theta_deg'))
assert set(f)==set(old)|{'R137'}
old['R137']=dict.fromkeys(f['R137'],'')
save('evidence/assembly-changes','ref old_value old_part new_value new_part old_XY_down_face_angle new_XY_down_face_angle',
 [[k,old[k]['value'],old[k]['mpn'],r['value'],r['mpn'],place(old[k]),place(r)] for k,r in f.items() if place(old[k])!=place(r) or r['mpn']!=old[k]['mpn'] or r['value']!=old[k]['value']])
probes=[];pins=[];targets='R137.1 R123.2 U122.4 U121.2 U121.8 U121.5 J801.4 U202.1 U201.2 R203.1 U123.5 U123.1 U121.3 U151.8 U121.6 C803.1 C152.1 C206.1'.split()
def pad(v):return v['ref']+'.'+v['num']
for q in sorted(p,key=pad):
 r=q['ref'];l=fp[r]['l'];side=f[r]['face']
 if r.startswith(('J','F')) and q['num']:
  pins.append([r,q['num'],q['n'],side,*q['xy'],f[r]['role'],f[r]['value']])
 if not (r.startswith('TP') or pad(q) in targets):continue
 g=sorted((math.dist(q['xy'],v['xy']),pad(v),*v['xy']) for v in p if v['n']=='GND' and l in v['l'] and pad(v)!=pad(q) and not fp[v['ref']]['dnp'])
 t=next(v for v in g if v[1].startswith('TP'))
 d,a,x,y=min(g)
 probes.append([pad(q),q['n'],side,*q['xy'],*q['size'],a,x,y,round(d,3),t[1],round(t[0],3),'bare' if r.startswith('TP') else 'inspect access'])
save('review/probes','pin net face X Y local_width local_height nearby_GND GND_X GND_Y center_mm separate_GND_TP TP_center_mm access',probes)
save('review/connector-pins','ref pin net face X Y population function',pins)
outline=json.load(open('tools/outline.json'))
c=Canvas('review/Locator.pdf',pagesize=(842,595),invariant=1)
def txt(x,y,t,size=9,color='#163348'):
 c.setFont('Helvetica',size);c.setFillColor(HexColor(color));c.drawString(x,y,str(t))
for side in ('F.Cu','B.Cu'):
 txt(30,555,'GR86   /   B3-E6      •      '+('Top' if side=='F.Cu' else 'Bottom, mirrored')+'      /      Test access',17)
 txt(30,534,'Look directly at the indicated face. Positions in the index use top-view CAD X right and Y down, in mm. Do not scale.')
 def pos(x,y):return (110+3.42*(x if side=='F.Cu' else 75.2-x),445-3.42*y)
 c.setStrokeColor(HexColor('#17364C'))
 for a,z in zip(outline,outline[1:]+outline[:1]):c.line(*pos(*a),*pos(*z))
 for i in p:
  if i['ref'].startswith('TP') or (0 if side=='F.Cu' else 3) not in i['l']:continue
  x,y=pos(*i['xy']);c.setFillColor(HexColor('#B3C4CC'))
  c.circle(x,y,1.3,fill=1,stroke=0)
  if i['num']=='1' and i['ref'].startswith(('J','F')):
   txt(x-4,y+3,i['ref']+'.1',6,'#93340D')
 txt(463,502,'Pin                Net                                          X          Y         GND TP',9)
 j=0
 for a,n,s,x,y,_,_,g,_,_,d,t,dt,k in probes:
  if k!='bare' or s!=side:continue
  u,v=pos(x,y);color='#008475' if n=='GND' else '#17364C'
  c.setFillColor(HexColor(color));c.circle(u,v,3.1,stroke=0,fill=1)
  txt(u+3,v+2,a.split('.')[0][2:],6,color)
  for dx,label in zip([0,58,213,252,293],[a,n,round(x,2),round(y,2),t]):txt(463+dx,486-12*j,label,8,color)
  j+=1
 assert j<=35
 txt(30,35,'Teal marks GND. Rust marks connector or fuse pad 1. Confirm pin and key on the physical assembly. See probes.csv for component contacts.')
 c.showPage()
c.save()
save('review/foil','side X Y pads area_mm2 ratio_100um ratio_120um volume100_mm3 volume120_mm3',([r['side'],r['x_mm'],r['y_mm'],r['lands'],a,round(a/(d*.1),4),round(a/(d*.12),4),round(a*.1,6),round(a*.12,6)] for r in read('review/stencil') for a,d in [(float(r['aperture_mm2']),float(r['perimeter_mm']))]))
rings=collections.Counter()
for v in b['v']:rings['via',v['d'],v['d'],v['w'],v['w']]+=1
for v in p:
 if v['attr']==0 and min(v['drill'])>0:rings[v['ref'],*v['drill'],*v['size']]+=1
save('review/rings','family count drillX drillY landX landY nominal_min_axial_ring_mm thickness_over_minor_drill',([r,n,x,y,u,v,round(min(u-x,v-y)/2,4),round(1.67/min(x,y),2)] for (r,x,y,u,v),n in sorted(rings.items())))
spec={'GCM188R71H104KA57D':'100 nF 50 V','GCM188R71H224KA64D':'220 nF 50 V','MCAST32MSB7226KPNA01':'22 uF 25 V'}
buy=read('forms/material')
assert set(spec)<=set(r['mpn'] for r in buy)
save('review/purchasing','manufacturer mpn catalog refs quantity_25 design_labels exact_order_rating',([r['manufacturer'],r['mpn'],r['code'],r['refs'],r['net_25'],' / '.join(sorted(set(f[k]['value'] for k in r['refs'].split()))),spec.get(r['mpn'],'exact MPN')] for r in buy))
ss=collections.defaultdict(float)
for q in b['t']:
 ss[q['n'],q['l']]+=math.dist(q['a'],q['b'])/q['w']
save('review/copper','net layer track_squares series_sum_mohm_18um_100C series_sum_mohm_35um_100C',([net,['F','In1','In2','B'][i],round(n,3),*[round(1.724e-8*(1+.00393*80)*1e9*n/t,3) for t in (18,35)]] for (net,i),n in sorted(ss.items())))
save('review/coupling','net1 net2 layer gap_mm overlap_mm',([r[k] for k in ('net_1','net_2','layer','edge_gap_mm','overlap_mm')] for r in read('review/parallel') if float(r['edge_gap_mm'])<.61 and float(r['overlap_mm'])>=5))

