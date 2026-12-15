"""Check E9 contract and report assumption sweeps separately from native checks."""
import csv,gzip,json,math,hashlib,zipfile,sys
from pathlib import Path
from xml.etree import ElementTree
from itertools import product

base=Path(__file__).resolve().parents[1]
out=base/'checks'
def table(name,cols,rows):
 with (out/name).open('w',newline='') as f:
  w=csv.writer(f);w.writerow(cols.split());w.writerows(rows)
def load(name):
 return json.loads((base/name).read_text())
def csvrows(name):
 return list(csv.DictReader((base/name).open()))
films=load('checks/ipc.json')
assert not any(films[k] for k in ['unmatched','opens','shorts','unprobed_conductive_groups'])
assert films['test_sha256']==hashlib.sha256((out/'test.d356').read_bytes()).hexdigest()
if len(sys.argv)>1:
 with zipfile.ZipFile(out/'plots-HOLD.zip','w',zipfile.ZIP_DEFLATED) as z:
  for p in sorted((Path(sys.argv[1])/'films').iterdir()):
   if p.suffix!='.gbrjob':z.write(p,'HOLD/'+p.name)
with zipfile.ZipFile(out/'plots-HOLD.zip') as z:
 for k,v in films['film_sha256'].items():
  assert hashlib.sha256(z.read('HOLD/'+Path(k).name)).hexdigest()==v,k
pins={(n.get('ref'),n.get('pin')):net.get('name') for net in ElementTree.parse(out/'native.xml').findall('.//nets/net') for n in net}
for spec in ['R301.1 CAN_TX_MCU','R301.2 CAN_TXD','TP303.1 CAN_TXD','U301.1 CAN_TXD',
 'R303.1 +3V3','R303.2 CAN_TXD','R307.1 +3V3','R307.2 CAN1_STB','U301.8 CAN1_STB',
 'F1.3 RAW_12V','U1101.15 DISPLAY_VIN_PROTECTED','R1104.1 DISPLAY_ILIM',
 'J705.1 DISPLAY_VIN_PROTECTED','J705.2 GND','J705.3 RS485_A','J705.4 RS485_B',
 'R1111.1 RS485_A','R1111.2 RS485_B','TP504.1 GND','TP505.1 OIL_5V',
 'R123.2 5V_SOURCE','R122.1 5V_SHUNT_ANODE','R122.2 5V_FB','R123.1 5V_FB',
 'R412.1 /GPS/GPS_STORE','R412.2 /GPS/VBACKUP','U401.4 /GPS/VBACKUP','C407.1 /GPS/GPS_STORE','C407.2 GND']:
 key,value=spec.split();assert pins[tuple(key.split('.'))]==value,spec
fitted={r for row in csvrows('assembly/BOM.csv') for r in row['Designator'].split(',')}
delta=load('delta.json')
assert len(fitted)==366 and set(delta['fitted']+delta['new']+['R1108','R1127','R1129','R301','R307','R303'])<=fitted
assert not fitted & {'R306','SJ301','U401'} and len(delta['centered'])==2
reg=list(csv.DictReader(gzip.open(out/'regulator.csv.gz','rt')))
assert all(r['pass']==r['expected'] for r in reg)
ok=[r for r in reg if r['pass']=='True']
assert (len(ok),len(reg)-len(ok))==(13632,32)
summary={k: [fn(float(r[k]) for r in ok) for fn in [min,max]] for k in ('lower_mV','upper_mV','regulated_off_slack_ns','ripple_mV','whole_peak_A','cold_peak_V')}
print(json.dumps(summary,indent=1))
def v(a,b):
 return 1.2+4.096*b/(a+b)
ref=v(1330,15800)
table('ratio.csv','r122 r123 total_fraction nominal_V min_shift_mV max_shift_mV',(
 [a,b,t,v(a,b),1000*(v(a*(1+t),b*(1-t))-ref),1000*(v(a*(1-t),b*(1+t))-ref)]
 for (a,b),t in product([(1330,15800),(1330,15790),(1340,15900)],[.0001,.000725,.001625,.003])))
def retention():
 for label,c,esr,rail,diode,drain in [
  ('room_scenario',.10,50,3.3,.30,28),('cold_stress',.08*.70,200,3.15,.50,45),
  ('aged_hot_stress',.08*.75,100,3.15,.35,75),('slow_charge',.18,100,3.15,.50,28),
  ('high_rail',.08,10,3.465,.15,18)]:
  i=drain*1e-6
  r=470+100+esr
  final=rail-diode-i*r
  charge=lambda t,start=0: final-(final-start)*math.exp(-t/(c*r))
  floor=2+i*(100+esr)
  need=floor+i*1800/c
  seconds=-c*r*math.log1p(-need/final) if need<final else 'unreachable'
  level=0
  for cycle in range(1,6):
   level=max(0,charge(2,level)-10*i/c)
   yield [label,c,esr,rail,diode,drain,cycle,2,10,level,max(0,level-i*(100+esr)),max(0,(level-floor)*c/i),seconds]
  for t in [2,10,30,60,120,180,300,600,1800]:
   for off in [0,10,300,900,1800]:
    level=max(0,charge(t)-off*i/c)
    yield [label,c,esr,rail,diode,drain,1,t,off,level,max(0,level-i*(100+esr)),max(0,(level-floor)*c/i),seconds]
table('backup.csv','scenario F ESR_ohm Vin diode_loss total_uA cycle charge_s off_s Vcap Vbackup_off remaining_s charge_for_30min_s',retention())
table('harness.csv','voltage current_A loop_ohm remote_V cable_W',(
 [v,i,r,v-i*r,i*i*r] for v,i,r in product([7,8,12,14.4],[.21,.45,1],[.132,.20])))
