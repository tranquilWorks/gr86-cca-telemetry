"""Check E4 design invariants and preserve negative data. Run with tools/verify.py."""
from pathlib import Path
from collections import Counter
import csv,json,hashlib,sys,xml.etree.ElementTree as et
from recertify import pinned
from release_inputs import validate,load
validate(load())
if not __debug__:raise SystemExit("Requires assertions enabled")
def rows(n):return list(csv.DictReader(open(n+'.csv')))
def r(n):return rows('review/'+n)
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def pins(f):return Counter((k.get('name'),x.get('ref'),x.get('pin')) for k in et.parse(f+'/native.xml').findall('nets/net') for x in k.findall('node'))
assert pins('prior')==pins('control')==pins('evidence')
assert sha("control/E3.kicad_pcb")=="a03900c3af98bb78c42d6b57965d536d482a74017d57b7961dcff08ccd96d640"
assert sha("cad/GR86_Rev1.kicad_pcb")=="28236809c9f142e57b8b316b7847a39f8786b41cc0c3bbbdc78776a1b928a266"
def inventory(folder):
 out={}
 for line in rows(folder+'/BOM'):
  for ref in line.pop("Designator").split(","):
   assert ref not in out
   out[ref]=dict(line)
 return out
old=inventory("control")
assert old==inventory("prior")
rating={"GCM188R71H104KA57D":("/16V","/50V"),"GCM188R71H224KA64D":("/16V","/50V"),"MCAST32MSB7226KPNA01":("/10V","/25V")}
changed=set()
for ref,v in old.items():
 if v["MPN"] in rating:
  a,b=rating[v["MPN"]]
  if a in v["Comment"]:
   changed.add(ref)
   v["Comment"]=v["Comment"].replace(a,b)
assert len(changed)==18 and old==inventory("evidence")
assert Counter(i["Layer"] for i in rows("evidence/CPL"))=={"Top":122,"Bottom":198}
assert sha('results/fullFinal.csv')=='63cf7267944d6aeb3b13444aac237d18105ae160109c58762d3371b1b16365c4'
assert json.load(open('review/rebuild.json'))==pinned()
moves=set('U123 R132 R133 R134 R135 C133 C134 C135 C905 C1406 D1001 C1006'.split())
delta=rows("evidence/assembly-changes")
assert {i["ref"] for i in delta if i["old_XY_down_face_angle"]!=i["new_XY_down_face_angle"]}==moves
assert {i["ref"] for i in delta if i["old_value"]!=i["new_value"]}==changed
assert all(i["old_part"]==i["new_part"] for i in delta) and len(delta)==len(changed|moves)
assert sum(i['review']=='inspect' for i in rows('prior/bends'))==81
assert len(r('bends'))==41 and all(i['review'] in ('short leg','overlap/tee') and not i['connector_near'] for i in r('bends'))
assert len(r('probes'))==55 and len(r('connector-pins'))==93
assert len(r('foil'))==933 and len(r('purchasing'))==137
assert len(r('mask-vias'))==0 and len(r('tight-courtyards'))==104
new={tuple(i.values()) for i in r("tight-courtyards")}-{tuple(i.values()) for i in rows("control/tight-courtyards")}
assert len(new)==9 and all(face=="B.Cu" and float(gap)>=.11 and float(overlap)==0 for a,b,face,gap,overlap in new)
assert {a+"-"+b for a,b,*_ in new}==set("C1006-D1001 C134-R134 C135-R135 C1406-U601 D1001-C1006 R134-C134 R135-U123 U123-R135 U601-C1406".split())
paths={(i["start"],i["end"]):i for i in r("paths")}
for a,b,mm,vias in [('U121.2','U123.5',37.19,4),('R125.1','U123.1',28.08,4),('C133.1','U123.5',5.57,0),('C905.1','U903.8',3.52,1),('C1406.1','U1401.8',6.12,1),('L121.1','U121.8',8.06,0),('D1001.1','J706.5',4.4,0),('D1001.2','J706.6',3.3,0),('C1006.1','U1002.5',8.28,2),('C1006.1','U1002.3',6.45,0)]:
 row=paths[a,b]
 assert float(row["graph_mm"])<=mm and int(row["via_changes"])<=vias,(a,b,row)
pair=[paths['J706.5','U1002.7'],paths['J706.6','U1002.6']]
assert all(i['via_changes']=='1' and float(i['In1_mm'])==float(i['In2_mm'])==0 and 0<float(i['graph_mm'])<11.86 for i in pair)
nets={i['net']:i for i in r('nets')}
assert float(nets['SD_CLK']['outer_no_adj_GND_mm'])<=1.352 and float(nets['5V_SW']['total_mm'])<=14
assert all(i['track_net']!='CAN1_STB' for i in r('regions') if i['area']=='U401 keepout')
assert min(float(i['gap_mm']) for i in r('coupling') if i['net1']=='+3V3' and i['net2']=='CORE_RAILS_GOOD')>=.406
sweep=r('convergence')
miss=[i for i in sweep if i['pass']!='True']
assert len(sweep)==105 and len(miss)==7 and all(i['reason']=='ripple' and float(i['step_ns'])>=.45 for i in miss)
observed=r('cycle-minima')
assert len(observed)==16
cycles=r('cycles')
for row in observed:
 sample=[float(i['ripple_mV']) for i in cycles if i['dt_ns']==row['dt_ns']]
 assert len(sample)==int(row['solver_count'])==int(row['observed_count'])
 assert min(sample)==float(row['ripple_mV'])
 assert sum(v<13 for v in sample)==int(row['below_13mV'])==(22 if row['dt_ns'] in ('.8','0.8','0.625') else 0)
assert sum(i['graph_mm']=='unresolved' for i in r('paths'))<=55
assert any(i['start']=='C803.1' and i['end']=='J801.4' and float(i['graph_mm'])<=7.72 and int(i['via_changes'])<=2 for i in r('paths'))
for a,b in [("D501.1","J701.3"),("D501.2","J701.1")]:
 assert any(i["start"]==a and i["end"]==b and float(i["graph_mm"])<=3.22 and i["via_changes"]=="0" for i in r("paths"))
for n,m in [('CAN2_SCK',1.151),('CAN2_MISO',1.45),('SD_CLK',.84)]:
 assert max(float(i['nearest_ground_barrel_mm']) for i in r('transitions') if i['net']==n)<=m
for a,b,mm,g in [('CAN2_INT_MCU','CAN2_SCK',15,.26),('ADC_DRDY_N','SD_CLK',6.22,.43),('CAN2_INT_MCU','CAN2_MOSI',16.42,.28)]:
 t=[i for i in r('coupling') if i['net1']==a and i['net2']==b]
 assert t and max(float(i['overlap_mm']) for i in t)<=mm and min(float(i['gap_mm']) for i in t)>=g
assert len(r('input'))==120 and all(q['solved']==q['pass_case']=='True' for q in r('input'))
assert len(r('port'))==384 and all(4.9<=float(q['lo_V'])<=float(q['hi_V'])<=5.1 for q in r('port'))
for n,k,f in [('edge80',72,0),('edge120',288,1),('tight80',36,0),('tight120',144,0),('resolve',45,9)]:
 a=r(n);bad=[i for i in a if i['pass']!='True']
 assert len(a)==k and len(bad)==f
 assert all((i['suite'],i['line'],i['corner'],i['reason'])==('main','3534','hot','ripple') and float(i['step_ns'])==.625 for i in bad)
assert len(r("usb-layout"))==9138 and len(r("usb-copper"))==46 and min(int(i["conflicts"]) for i in r("usb-copper"))==3
assert len(r("usb-bypass"))==20 and len(r("usb-trial"))==9 and sum(bool(i["existing_obstacles_B"]) for i in r("usb-trial"))==8
assert len(r("usb-divider"))==36 and len(r("delta"))==18
assert Counter(i["status"] for i in r("findings"))==dict(Partial=32,Fixed=4,Bench=14,Supplier=8,Layout=1)
assert len(r('findings'))==len({i['id'] for i in r('findings')})==59
assert all((Path('review')/i['evidence']).is_file() for i in r('findings'))
print('E4 review regression passed. All 59 findings accounted for. Extended ripple misses retained. HOLD.')

