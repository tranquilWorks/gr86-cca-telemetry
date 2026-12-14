"""Derive fixture and supplier data entry sheets. Never overwrite signed returns."""
import csv,json,sys,math
from pathlib import Path
from xml.etree import ElementTree as et
base=Path(sys.argv[1])
def read(p):
 with (base/p).open()as f:return list(csv.DictReader(f))
def write(name,fields,rows):
 with Path('returns/'+name+'.csv').open('x')as f:
  w=csv.writer(f,lineterminator='\n');w.writerow(fields)
  for q in rows:w.writerow(q+['']*(len(fields)-len(q)))
b=json.load(open(base/'evidence/board.json'))
fp=b['fp']
pins={p['ref']+'.'+p['num']:p for p in b['p']if p['num']}
native={p.get('ref')+'.'+p.get('pin'):n.get('name') for n in et.parse(base/'evidence/native.xml').findall('nets/net')for p in n.findall('node')}
pairs=[]
for q in read('review/probes.csv'):
 pairs.append((q['pin'],q['nearby_GND'],'site survey'))
for tag,s in [
 ('input','F1.3/F1.1 F101.2/F1.1 U101.8/U101.4 U123.3/U123.2 U123.1/U123.2 U123.5/U123.2 U121.2/U121.1 U121.3/U121.1 U121.6/U121.1'),
 ('buck','U121.5/U121.1 U121.8/U121.1 TP122.1/C127.2 TP121.1/TP123.1 U122.4/U122.5 R137.1/R137.2 R131.1/R131.2 R136.1/R136.2'),
 ('supervisor','U202.1/U202.2 U202.5/U202.2 U201.2/U201.1 U201.3/U201.1 J801.4/J801.6 J801.5/J801.6'),
 ('ports','U501.1/U501.6 U501.12/U501.6 U501.15/U501.6 U501.6/U501.9 TP505.1/TP504.1 J701.1/J701.2 J702.1/J702.2 J703.1/J703.2 J704.1/J704.2'),
 ('raw pulse','J706.3/J706.2 U1202.3/U1202.2 U1202.4/U1202.2 U1202.1/U1202.2')]:
 for item in s.split():
  a,z=item.split('/');pairs.append((a,z,tag))
out=[]
for a,z,g in pairs:
 row=[g]
 for p in (a,z):
  q=pins[p];assert native[p]==q['n']
  row.extend([p,q['n'],'F' if fp[q['ref']]['l']==0 else 'B',*q['xy'],*q['size']])
 row.append(round(math.dist(pins[a]['xy'],pins[z]['xy']),5))
 out.append(row)
write('probe-plan',['group']+[side+'_'+k for side in ('positive','negative') for k in 'pin net face x_mm y_down_mm local_w_mm local_h_mm'.split()]+['projected_span_mm']+'fixture channel tip capacitance_pF bandwidth_MHz deskew_ns expanded_U_mV expanded_U_ns return_isolation simultaneous_photo lead_A_capture lead_B_capture variation_mV reviewer'.split(),out)
for name,src,extra in [('transfers','review/stencil.csv','lot panel_site part_code stencil_um printed_mm3 transfer_pct xray_void_pct fillet bridge recipe photo reviewer'),
 ('registration','evidence/webs.csv','lot face_mask_shift_x_um face_mask_shift_y_um finished_bore_mm drill_shift_um residual_mask_um residual_paste_um coupon reviewer'),
 ('sections','review/rings.csv','lot finished_diameter_mm radial_loss_um residual_ring_um wall_um insertion_N retention_N section_image reviewer'),
 ('tooling','review/tight-courtyards.csv','machine library nozzle body_max_a_mm body_max_b_mm placement_error_mm min_gap_mm pallet rework_plan proof reviewer')]:
 x=read(src);write(name,list(x[0])+extra.split(),[list(r.values())for r in x])
print('Probe pairs',len(pairs))

