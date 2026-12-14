"""Verify E6 against its E5 inputs, frozen geometry and raw results."""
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
assert pins("start")==pins("prior")
assert sha("start/E5.kicad_pcb")=="7a09fb8577e33a5e738c0f17c799dac3977ceaf713abf6213174594795d0f76e"


def inventory(folder):
 out={}
 for line in rows(folder+'/BOM'):
  for ref in line.pop("Designator").split(","):
   assert ref not in out
   out[ref]=dict(line)
 return out
old=inventory('start');new=inventory('evidence')
changed=set("C125 C126 C127 C128 C131 C136 R121 R122 R123 R124 R1214 U122".split())
assert set(new)==set(old)|{'R137'} and {k for k in old if old[k]!=new[k]}==changed
assert Counter(i["Layer"] for i in rows("evidence/CPL"))=={"Top":129,"Bottom":192}
assert sha("cad/GR86_Rev1.kicad_pcb")=="a5a07af8eed671a70717b2f4721c3a69691d8131fd1b8423bd3559b525651daf"
assert sha("results/fullE6.csv")=="e8241713cd5edbfd6b5116b0be9926eae21a4694850558f7cbfc9e341517ad4e"
assert sha("power/passives.cpp")=="0710ac942efb54cec6e02d78056279c73cf26ad23cc8dc5c9726f76797925506"
assert json.load(open('review/rebuild.json'))==pinned()
delta=rows("evidence/assembly-changes")
assert {i["ref"] for i in delta if i["old_XY_down_face_angle"]!=i["new_XY_down_face_angle"]}=={'R137'}
assert {i["ref"] for i in delta if i["old_part"]!=i["new_part"]}==changed|{'R137'}
assert all(i["old_value"]!=i["new_value"] for i in delta) and len(delta)==13
assert sum(i['review']=='inspect' for i in rows('prior/bends'))==81
assert len(r('bends'))==39 and all(i['review'] in ('short leg','overlap/tee') and not i['connector_near'] for i in r('bends'))
assert len(r('probes'))==58 and len(r('connector-pins'))==93
assert len(r('foil'))==935 and len(r('purchasing'))==138
assert len(r('mask-vias'))==0 and len(r('tight-courtyards'))==109
new={tuple(i.values()) for i in r("tight-courtyards")}-{tuple(i.values()) for i in rows("start/tight-courtyards")}
assert not new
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
assert len(r("cam-returns"))==597 and len(r("net-rules"))==278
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

assert Counter(i['status'] for i in r('findings'))=={'Fixed':8,'Partial':29,'Bench':14,'Supplier':8}
assert {q['id'] for q in r('open-actions')}=={q['id']for q in r('findings') if q['status']!='Fixed'}
assert all(q['related_tests'] and set(q['related_tests'].split())<={a['test_id'] for a in rows('forms/article')}for q in r('open-actions'))
assert len(r('switch-clearance'))==62 and len(r('exceptions'))==33
assert {'3V3_SW','5V_SW','EXC_L1','EXC_L2','5V_BST','3V3_BOOT'}=={i['net']for i in r('net-rules') if i['class']=='switch'}
assert any(i['source']=='5V_SW' and i['adjacent']=='5V_RIPPLE' and float(i['projected_gap_mm'])>=.29 for i in r('switch-clearance'))
assert len(r('distribution'))==28 and len(r('monitor'))==18 and len(r('bleed'))==36
assert len(r('frequency-edges'))==864 and Counter((a['R1214_ohm'],a['R1213_ohm'])for a in r('frequency-edges') if a['crosses']=='False')=={('100000','27400'):36}
assert len(r('paths'))==1706 and len(r('pair'))==32
assert len(r('budget'))==84 and len(r('process'))==35 and len(r('print'))==12
assert len(r("efuse-charge"))==144 and min(float(i["margin_to_85mA"])for i in r("efuse-charge"))>5.79
assert min(min(float(i["rising_headroom_mV"]),float(i["falling_headroom_mV"])) for i in r("flex-levels") if i["R1214"]=="169000")>23.68
assert len(rows('qualification/displayed-values'))==266 and len(rows('qualification/cross-check'))==369
assert sum(r['visible']=='False' and r['population']=='factory'for r in rows('qualification/cross-check'))==222
from rules6 import gen,verify,encode
for name,head,data in gen():verify(name,encode(head,data))
assert len(r('shift-low'))==944 and sum(q['suite']=='timing' and q['line']=='238' for q in r('shift-low'))==544
a,b,c=[float(i['ripple_mV'])for i in r('dem')]
assert min(b,c)>13 and abs(b-c)<1e-5
assert not any('BASE-3'in s or 'B3-E5'in s for s in Path('forms/article.csv').read_text().splitlines())
dense=rows("results/dense")
assert len(dense)==8 and all(q["trial"]=="E6" and q["model"]==q["analyzer"]=="pass" for q in dense)
sys.path.insert(0,"power")
from fa26 import analyze
for tag in ["5","0_625"]:
 name="power/qualified-E6-"+tag
 setup=json.load(open(name+'.json'))
 assert setup["pcb_sha256"]==sha("cad/GR86_Rev1.kicad_pcb")
 analyze([{k:float(v) for k,v in q.items()} for q in rows(name)],setup)
 assert json.load(open("power/witness-"+tag+".json"))["pcb_sha256"]==sha("start/E5.kicad_pcb")
from comparison import run
run(True)
assert len(r('thermal'))==432 and sum(float(i['reference_junction_C'])>150 for i in r('thermal'))==9
assert len(r('derating'))==40
print('E6 review checks passed. 59 findings accounted for. Release remains on hold.')
