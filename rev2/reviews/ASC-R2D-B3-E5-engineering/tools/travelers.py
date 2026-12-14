"""Prepare empty forms in a NEW folder only. Existing returns must be retained."""
import csv,sys,hashlib,json
from pathlib import Path
out=Path(sys.argv[1]);out.mkdir(exist_ok=False)
def rows(path):
 with open(path+'.csv') as f:return list(csv.DictReader(f))
def write(name,data):
 with (out/(name+'.csv')).open('x') as f:
  w=csv.DictWriter(f,data[0].keys(),lineterminator='\n')
  w.writeheader();w.writerows(data)
def blank(names):return dict.fromkeys(names.split(),'')
pcb=hashlib.sha256(Path('cad/GR86_Rev1.kicad_pcb').read_bytes()).hexdigest()
parts={r:q for q in rows('evidence/BOM') for r in q['Designator'].split(',')}
places=rows('evidence/CPL')
method={q['reference']:q['process'] for q in rows('evidence/labels')}
contacts={q['reference']:q for q in rows('evidence/placement-datums')}
geom={q['reference']:q for q in rows('evidence/geometry')}
assert len(places)==len(parts)==len(contacts)==320
pick=[];hand=[];check=[]
for q in places:
 r=q['Designator'];h=contacts[r];m=method[r];g=geom[r]
 assert (g['has_plated_hole']=='True')==(m in ['MIXED','TH'])
 assert g['CPL_side']==q['Layer']==h['side'] and float(g['native_deg'])==float(q['Rotation'])==float(h['native_degrees'])
 assert g['datum_pin']==h['contact'] and g['datum_net']==h['contact_net']
 for a in 'xy':
  assert float(g['contact_'+a+'_mm'])==float(h['contact_'+a+'_mm'])
  assert float(g['CPL_'+a+'_mm'])==float(h['center_'+a+'_mm'])==float(q['Mid '+a.upper()][:-2])
 if m=='TH':hand.append(q)
 else:pick.append(q)
 focus={'U201':'Antenna overhang toward +X','Q101':'Gate 1 and tab','J1201':'A1, board edge, through shell tabs','C136':'Positive pad and can stripe','C131':'Positive pad and can stripe','U121':'Pin 1 and exposed pad','U101':'Pin 1 MS8 H grade'}.get(r,
  'Check polarity' if r[0]=='D' or 'POLYMER' in parts[r]['Comment'] else 'Key, insertion and retention' if r[0]=='J' or r=='F1' else 'Review origin and orientation')
 check.append(dict(pcb=pcb,method=m,MPN=parts[r]['MPN'],**h,pad_center_offset_mm=g['anchor_to_pin_bounds_center_mm'],focus=focus,**blank('cm_library cm_zero_deg pick_x_mm pick_y_mm rotation_deg returned_side returned_contact_x_mm returned_contact_y_mm preview_path preview_sha256 reviewer disposition')))
assert len(pick)==312 and len(hand)==8
write('SMT-with-J1201',pick);write('manual',hand);write('orientation',check)
dk='https://www.digikey.com/en/products/detail/'
links={'U101':'analog-devices-inc/LTC4367HMS8-TRPBF/5699886','R125':'yageo/RT1206BRD0710KL/1079472',
'C127 C128':'tdk-corporation/C3225X6S1A107M250AC/13979970','C124':'tdk/CGA3E2X7R1H222K080AA/2443138',
'R133':'yageo/RT0603BRD07180KL/1072293','R124':'yageo/RT0603BRD075K36L/5139145','R131':'vishay-dale/WSLP0603R0330FEA/13251769'}
leads={r:dk+v for r,v in links.items()}
leads.update(R1404='https://www.lcsc.com/product-detail/C860123.html',R122='https://www.seielect.com/catalog/sei-rncf.pdf',R123='https://www.seielect.com/catalog/sei-rncf.pdf')
leads.update({
 'C131 C136':'https://industrial.panasonic.com/ww/products/pt/OS-CON/models/16SVPC100M',
 'C102':'https://product.tdk.com/en/search/capacitor/ceramic/mlcc/info?part_no=CGA3E2X7R2A472K080AA',
 'R102':dk+'vishay/MCA1206MD3304BP500/12768326',
 'R115 R116':dk+'stackpole-electronics-inc/HVCB0603FDD20M0/2619792',
 'R121':'https://www.lcsc.com/product-detail/C705770.html',
 'R124':dk+'yageo/RT0603BRD075K49L/1072595',
 'C126':'https://www.lcsc.com/product-detail/C2181380.html',
 'R131 R136':leads['R131']})
old={r['mpn']:r for r in rows('reference/quote-material')}
by={}
for r,q in parts.items():
 v=by.setdefault(q['MPN'],[]);v.append(r)
seen=set();rfq=[]
for mpn,rr in sorted(by.items()):
 rr.sort();refs=' '.join(rr);q=parts[rr[0]];code=q['LCSC Part #']
 assert all((parts[r]['Manufacturer']==q['Manufacturer'] or mpn in {'PTFR0603Q1K00N9','CRCW060322K0FKEA'}) and parts[r]['LCSC Part #']==code for r in rr)
 seen.update(rr)
 prior=old.get(mpn,{})
 priority='exact exception' if refs in ['U101','R1404','R125','R122','R123'] else 'no code' if not code else 'new part' if not prior else 'verify allocation'
 url=leads.get(refs,prior.get('source') or ('https://www.lcsc.com/product-detail/'+code+'.html' if code else ''))
 rfq.append(dict(pcb=pcb,flag=priority,manufacturer=prior.get('manufacturer',q['Manufacturer']),mpn=mpn,refs=refs,code=code,net_1=len(rr),net_5=5*len(rr),net_25=25*len(rr),net_50=50*len(rr),lead_only=url,**blank('confirmed_mpn supplier feeder_loss allocated MOQ unit_USD lead_days expires lot_trace proof_path proof_sha256 reviewer disposition')))
assert seen==set(parts) and len(rfq)==137 and sum(x['net_1'] for x in rfq)==320
write('material',rfq);write('exceptions',[r for r in rfq if r['flag']!='verify allocation'])
fa=rows('reference/first-article')
assert len(fa)==35 and all(r['disposition']=='UNTESTED' for r in fa)
for row in fa:
 for k,v in row.items():
  row[k]=v.replace('GR86 R2D BASE-3','GR86 R2D B3-E5').replace('BASE-3','B3-E5').replace('control-factory.zip','../cam/factory/').replace('both C131 impedances (80/120 mΩ)','40/80/120 mΩ per C131 and C136 branch, including mismatch').replace('C131','C131 and C136').replace('C131 and C136 and C136','C131 and C136').replace('R131','R131 and R136').replace('both rear cans','all rear cans')
 for k,v in row.items():row[k]=v.replace('C131 and C136/R131 and R136 branch impedance','C131/R131 and C136/R136 branch impedances').replace('C131 and C136 and C507','C131, C136 and C507').replace('R131 and R136 land','R131 and R136 lands').replace('first-article.md','../First-article.md')
 if row['test_id']=='FA24':row['base3_check']+=' Check both sides of the 10.25 V descending case at 0.25 ohm loop, hot and cold. Log C102 slew, Q101 inrush and VGS. Use high-impedance, low-leakage probing on UV.'
 if row['test_id']=='FA26':row['base3_check']+=' Include main 3534 hot, both can currents separately, timing jitter, minimum and maximum ESR, wiring and copper imbalance.'
write('article' ,[dict(pcb=pcb,**r,**blank('raw_sha256 witness')) for r in fa])
write('approvals',[dict(pcb=pcb,item=k,**blank('reviewer evidence_path evidence_sha256 disposition')) for k in ['P01 crank and restart design','P02 FA26 and thermal design','A01 registration and joint inspection','A02 assembly print signoff','A04 pickup proof both sides and manual keys','D01 physical review and release authority']])

