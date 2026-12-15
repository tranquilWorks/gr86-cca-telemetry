"""Read the deposited engineering assumptions and reproduce the sensitivity calculations."""
import csv,json
from pathlib import Path
def read(f):
    with open('checks/46c/'+f+'.csv') as data:return list(csv.DictReader(data))
def select(ph):
    return next(r for r in read('phases') if r['phase']==ph and r['local_V']=='8' and r['eta']=='0.8' and r['theta']=='43.4')
rows=read('front')
for v in ('12','14'):
    cold=[r for r in rows if r['mode']=='cold' and r['F1_V']==v]
    print(v,'V static cold holds',sum(r['main_static']=='False' for r in cold),'of',len(cold),'max rising V',max(float(r['main_transition_F1_V']) for r in cold))
def values(m):return [{k:v for k,v in r.items() if k!='mode'} for r in rows if r['mode']==m]
assert values('cold')==values('recovery')
w=select('write and reconnect')
print('8 V write mA',float(w['U121_A'])*1000,'margin to test cap mA',round(930-float(w['U121_A'])*1000,4))
part=json.loads(Path('parts.json').read_text())['C206']
print('C206',part['Capacitance_Condition'])
assert '1432.08' in part['Capacitance_Condition']
ch=select('charging')
for cap in [816,1432.08]:
    peak=cap*1000/((.35*64600+20)*.75)+3.46/.99+.5
    u121=float(ch['U121_A'])*1000+(peak-float(ch['bulk_mA']))*3.46/(.8*4.55)
    print('C206 uF',cap,'peak branch mA',round(peak,3),'U121 charging mA',round(u121,3))
e=read('envelopes')
m=[r for r in csv.DictReader(open('checks/fit-review.csv')) if r['review']=='missing body']
names={r['ref'] for r in m}
print('Tolerance overlap screens among missing solids',sum(r['disposition']=='HOLD tolerance overlap' for r in e if r['ref'] in names),'of',len(names))
c=read('coupons')
print('USB stresses outside 81 to 99 ohms',sum(r['within_81_99']=='False' for r in c),'of',len(c))
