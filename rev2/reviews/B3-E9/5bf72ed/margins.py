"""Check screening arithmetic for the two trials. Values are not measurements."""
from pathlib import Path
import csv, math, sys
e=Path(sys.argv[1]).resolve()/'rev2/qualification/E9'
def read(path):
    with (e/path).open() as f:
        return list(csv.DictReader(f))
rows=read('checks/46c/phases.csv')
base=max(float(row['U121_A'])*1000 for row in rows if row['within_conditional_limits']=='True')
assert abs(base-925.1677)<.0001
print('Settled U121 mA',round(base,4),'margin to 930 mA',round(930-base,4))
for cap in (544,680,816,1432.08):
    branch=1000*cap/((.35*64600+20)*.75)+3.46/.99+.5
    overlap=base+(branch-5)*3.46/(.8*4.55)
    print('uF',cap,'renewed charging branch mA',round(branch,3),'overlap U121 mA',round(overlap,3))
data=read('checks/882/recovery.csv')
for v in ('10','12','14'):
    group=[row for row in data if row['return_V']==v]
    fails=[r for r in group if r['main_on']!='True']
    print('return V',v,'main off',len(fails),'of',len(group),'diode values on failed cases',sorted(set(r['fixed_diode'] for r in fails)))
for desc,rad,register in [('fine',.04,.03),('standard',.10,.10)]:
    need=2*(rad+register+.70*math.tan(math.radians(2)))
    for ref,avail,delta in [('R1401',.20,.4),('R1403',.35,.3)]:
        print(desc,ref,'required mm',round(need,6),'current longitudinal margin mm',round((avail-need)/2,6),'outward trial margin mm',round((avail+delta-need)/2,6))
