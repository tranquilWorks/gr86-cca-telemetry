"""E6 geometry gate. Compare against frozen copper budgets, never update them in place."""
from pathlib import Path
import csv,collections,json,hashlib,math,sys,io
from itertools import groupby
Q=Path('qualification')
def read(f):
 with open(f+'.csv') as h:return list(csv.DictReader(h))
def need(ok,reason):
 if not ok:raise ValueError(reason)
def cls(n,c):
 if n.startswith('unconnected-'):return 'NC'
 if n=='3V3_BOOT':return 'switch'
 if 'FB' in n or n in ['3V3_VSEL_ADJ','5V_RIPPLE']:return 'feedback'
 if n in ['3V3_ISO_SNS','3V3_ISO_CT','SENSOR_REG','EXC_VAUX','5V_ANALOG','GPS_3V3','GPS_5V_IN','SD_3V3','C131_RETURN','C136_RETURN']:return 'supply'
 if n.startswith(('AUX','ETH_','RAW_ETHANOL','SPARE_FOLLOWER','USB_CC','Net-(R115','DISPLAY_CTRL_OV','DISPLAY_CTRL_UV','DISPLAY_DIV','DISPLAY_OV','DISPLAY_UV','DISPLAY_ILIM')):return 'sense'
 if c!='other':return c
 for p,k in [('CAN','CAN logic'),('RS485','RS485'),('IMU','interrupt'),('CORE','supervision'),('ESP','supervision'),('PORT','supervision'),('SUP','supervision'),('GPS','GNSS logic'),('UART','serial'),('LED','indicator'),('STATUS','indicator'),('DISPLAY','display control'),('SD','card control')]:
  if n.startswith(p):return k
 raise ValueError('missing class '+n)
pairs=[('USB_DM','USB_DP'),('USB_DM_MCU','USB_DP_MCU'),('CANH','CANL'),('CAN2_H','CAN2_L'),('RS485_A','RS485_B')]
def response(a,b,C):
 c={C[a],C[b]}
 if tuple(sorted((a,b)))in pairs:return 'PAIR','Preserve pair spacing and matched transitions. Validate impedance and skew independently.'
 if 'ground'in c:return 'RETURN','Inspect continuity and common impedance at each transition.'
 if 'NC'in c:return 'NC','Retain pad isolation. Inspect solder and fringe coupling.'
 if 'switch'in c:
  if 'feedback'in c:return 'INJECTION','R124 connects SW to ripple. Inspect parasitic feed around R124 and capture FB at load corners.'
  if c=={'switch'}:return 'BOOT','Keep bootstrap loop compact. Measure undershoot and peak bootstrap voltage.'
  if 'supervision'in c or 'sense'in c:return 'CONTROL','Prefer separation or grounded shielding. Check reset and input thresholds during switching.'
  if c & {'clock','SPI','SD','USB','GNSS logic','CAN logic'}:return 'EDGE','Move signal out of switch corridor if possible. Check timing, retries and noise at the receiver.'
  return 'SW','Verify the bypass loop and coupled ripple at the adjacent node during release and full load.'
 if c & {'feedback','sense'}:return 'ANALOG','Separate analog nodes first. Compare quiet and active conversion or threshold noise.'
 if c & {'supervision','protected','raw'}:return 'CONTROL','Verify PG, strap, reset and shutdown margins with the adjacent line active.'
 if c & {'clock','SPI','SD','USB','GNSS logic','CAN logic'}:return 'EDGE','Check simultaneous edges, readback and false interrupts at the receiver.'
 return 'OTHER','Review shared impedance and receiver noise during simultaneous operation.'
def classify(b,raw):
 names={p['n']for k in ('t','p','v')for p in b[k]if p['n']}
 need(len(raw)==len(names)==278 and {r['net']for r in raw}==names,'class inventory')
 counts=collections.Counter(t['n']for t in b['t'])
 C={r['net']:cls(r['net'],r['class']) for r in raw}
 for n,m in pairs:need(C[n]==C[m]and C[n]in {'USB','RS485','CAN'},'pair definition')
 need(all(int(q['trace_count'])==counts[q['net']]for q in raw),'trace inventory')
 return C
def gen():
 b=json.load(open('evidence/board.json'));raw=read('review/net-rules')
 C=classify(b,raw)
 drc=json.load(open('evidence/drc.json'))
 need(not any(drc[k] for k in ('violations','unconnected_items','schematic_parity')),'DRC')
 rules={q['net']:float(q['min_DRC_mm'])for q in raw}
 yield 'classes','net function clearance_mm segments',[[q['net'],C[q['net']],q['min_DRC_mm'],q['trace_count']]for q in raw]
 out=[];groups=collections.defaultdict(list)
 for r in read('review/parallel'):
  a,b,l=r['net_1'],r['net_2'],r['layer']
  gap,L=float(r['edge_gap_mm']),float(r['overlap_mm'])
  need(gap+.00051>=max(rules[a],rules[b]),'clearance')
  if gap>.61:continue
  groups[a,b,l].append(r)
 for (a,b,l),rows in sorted(groups.items()):
  # Summed segments are a conservative flag, including possible double counting.
  total=round(sum(float(q['overlap_mm']) for q in rows),4)
  if total<5:continue
  code,why=response(a,b,C)
  for q in rows:
   out.append([a,b,l,q['edge_gap_mm'],q['overlap_mm'],total,q['x1'],q['y1'],q['x2'],q['y2'],q['position_on_net'],code,why])
 yield 'parallel-review','a b layer gap_mm segment_mm summed_mm x1 y1 x2 y2 measured_on category action',out
 out=[]
 for r in read('qualification/switch-geometry'):
  a,b=r['source'],r['adjacent']
  need(C[a]=='switch','switch class')
  if r['layer']==r['adjacent_layer']:need(float(r['projected_gap_mm'])+.00001>=max(rules[a],rules[b]),'switch clearance')
  out.append([*r.values(),*response(a,b,C)])
 need({q[0]for q in out}=={n for n in C if C[n]=='switch'},'switch coverage')
 yield 'switch-review','a layer b nearby_layer gap_mm x y x2 y2 category action',out
 out=[]
 for r in read('qualification/nominal-corners'):
  n,m=r['net'],r['closest_foreign']
  need(float(r['gap_capped_mm'])>=max(rules[n],rules.get(m,.15))-.00001,'corner gap')
  out.append(list(r.values()))
 yield 'corner-baseline','plot_index net layer x y_down arms classification short_leg_mm closest_foreign gap_capped_mm nominal_mm2 grid_1um_mm2 opening_loss_um2',out
def encode(head,data):
 f=io.StringIO();w=csv.writer(f,lineterminator='\n');w.writerow(head.split());w.writerows(data)
 return f.getvalue()
def verify(name,text):
 need(text==(Q/(name+'.csv')).read_text(),'unreviewed geometry '+name)
if __name__=='__main__':
 for name,head,rows in gen():
  verify(name,encode(head,rows));print(name,len(rows),'match')

