"""Check E5 design invariants and preserve negative data. Run with tools/verify.py."""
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
assert pins("start")==pins('prior')==pins('control')==pins('evidence')
assert sha("control/E3.kicad_pcb")=="a03900c3af98bb78c42d6b57965d536d482a74017d57b7961dcff08ccd96d640"
assert sha('start/E4.kicad_pcb')=="28236809c9f142e57b8b316b7847a39f8786b41cc0c3bbbdc78776a1b928a266"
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
assert Counter(i["Layer"] for i in rows("evidence/CPL"))=={"Top":129,"Bottom":191}
assert sha("cad/GR86_Rev1.kicad_pcb")=="7a09fb8577e33a5e738c0f17c799dac3977ceaf713abf6213174594795d0f76e"
assert sha("results/fullCorrected.csv")=="f9d29f65abdeb40c2537bdcabdfda2c78869da97eb7ba8718330ae7a8395d461"
assert sha("power/passives.cpp")=="5677d83b3a55276fff853d817dd7f7ce3620233f12372f63fc9fa8013ca26cd7"
assert sha("start/BOM.csv")==sha("evidence/BOM.csv")
assert json.load(open('review/rebuild.json'))==pinned()
moves=set('U1201 C1201 C1202 C1203 R1205 R1206 R1207'.split())
delta=rows("evidence/assembly-changes")
assert {i["ref"] for i in delta if i["old_XY_down_face_angle"]!=i["new_XY_down_face_angle"]}==moves
assert {i["ref"] for i in delta if i["old_value"]!=i["new_value"]}==set()
assert all(i["old_part"]==i["new_part"] for i in delta) and len(delta)==len(moves)
assert sum(i['review']=='inspect' for i in rows('prior/bends'))==81
assert len(r('bends'))==39 and all(i['review'] in ('short leg','overlap/tee') and not i['connector_near'] for i in r('bends'))
assert len(r('probes'))==55 and len(r('connector-pins'))==93
assert len(r('foil'))==933 and len(r('purchasing'))==137
assert len(r('mask-vias'))==0 and len(r('tight-courtyards'))==109
new={tuple(i.values()) for i in r("tight-courtyards")}-{tuple(i.values()) for i in rows("start/tight-courtyards")}
assert len(new)==5 and all(face=="F.Cu" and float(gap)>=.14 and float(overlap)==0 for a,b,face,gap,overlap in new)
assert {a+"-"+b for a,b,*rest in new}==set("C1201-D601 C1203-U1201 D601-C1201 R1206-C1201 U1201-C1201".split())
paths={(i["start"],i["end"]):i for i in r("paths")}
for a,b,mm,vias in [('J1201.A4','R1205.1',5.50,1),('C1409.1','U1401.8',11.85,1),('R1206.1','U1201.3',2.28,0),('R1207.2','U201.38',139.02,6),('U121.2','U123.5',37.19,4),('R125.1','U123.1',28.08,4),('C133.1','U123.5',5.57,0),('C905.1','U903.8',3.52,1),('C1406.1','U1401.8',6.12,1),('L121.1','U121.8',8.06,0),('D1001.1','J706.5',4.4,0),('D1001.2','J706.6',3.3,0),('C1006.1','U1002.5',8.28,2),('C1006.1','U1002.3',6.45,0)]:
 row=paths[a,b]
 assert float(row["graph_mm"])<=mm and int(row["via_changes"])<=vias,(a,b,row)
pair=[paths['J706.5','U1002.7'],paths['J706.6','U1002.6']]
assert all(i['via_changes']=='1' and float(i['In1_mm'])==float(i['In2_mm'])==0 and 0<float(i['graph_mm'])<11.86 for i in pair)
nets={i['net']:i for i in r('nets')}
assert float(nets['SD_CLK']['outer_no_adj_GND_mm'])<=1.352 and float(nets['5V_SW']['total_mm'])<=14
assert all(i['track_net']!='CAN1_STB' for i in r('regions') if i['area']=='U401 keepout')
assert min(float(i['gap_mm']) for i in r('coupling') if i['net1']=='+3V3' and i['net2']=='CORE_RAILS_GOOD')>=.406
assert len(r("cam-returns"))==594 and len(r("net-rules"))==278
assert all(i["track_net"]!="USB_VBUS_VALID" for i in r("regions") if i["area"]=="U401 keepout")
assert max(float(i['nearest_ground_barrel_mm'])for i in r('transitions') if i['net']=='USB_VBUS_VALID')<=2.374
assert float(nets["USB_HOST_VBUS"]["total_mm"])<=12.02
assert sum(i['graph_mm']=='unresolved' for i in r('paths'))==0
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
assert len(r('findings'))==len({i['id'] for i in r('findings')})==59
assert all((Path('review')/i['evidence']).is_file() for i in r('findings'))

assert Counter(i['status'] for i in r('findings'))=={'Fixed':5,'Partial':31,'Bench':14,'Supplier':8,'Failed':1}
assert {q['id'] for q in r('open-actions')}=={q['id']for q in r('findings') if q['status']!='Fixed'}
assert all(q['related_tests'] and set(q['related_tests'].split())<={a['test_id'] for a in rows('forms/article')}for q in r('open-actions'))
assert len(r('switch-clearance'))==58 and len(r('exceptions'))==33
assert {'3V3_SW','5V_SW','EXC_L1','EXC_L2','5V_BST'}=={i['net']for i in r('net-rules') if i['class']=='switch'}
assert any(i['source']=='5V_SW' and i['adjacent']=='5V_RIPPLE' and float(i['projected_gap_mm'])>=.29 for i in r('switch-clearance'))
assert len(r('distribution'))==28 and len(r('monitor'))==18 and len(r('bleed'))==36
assert len(r('frequency-edges'))==576 and Counter(a['R1213_ohm']for a in r('frequency-edges') if a['crosses']=='False')=={'27400':36}
assert len(r('paths'))==1691 and len(r('pair'))==32
assert len(r('budget'))==84 and len(r('process'))==35 and len(r('print'))==12
assert len(r('envelopes'))==784 and len(r('trial'))==13664
assert [q['misses']for q in r('solver-summary')[:2]]==['4734','2242']
assert sum(int(q['cases'])for q in r('solver-summary')if q['subset']=='238' and q['misses']=='0')==544
a,b,c=[float(i['ripple_mV'])for i in r('dem')]
assert a>13>b and abs(b-c)<1e-5
assert not any('BASE-3'in s or 'B3-E4'in s for s in Path('forms/article.csv').read_text().splitlines())
dense=rows("results/dense")
assert len(dense)==8 and all(q["trial"]=="E5" and (q["model"]=="pass")== (q["analyzer"]=="pass") for q in dense)
for name in ["witness-5","witness-0_625"]:
 assert json.load(open("power/"+name+".json"))["pcb_sha256"]==sha("cad/GR86_Rev1.kicad_pcb")
print('E5 review regression passed. All 59 findings accounted for. P02 failed. Corrected results retained. HOLD.')
