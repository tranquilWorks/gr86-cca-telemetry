"""Run from E9. Cross-check model rows and the input protection divider."""
from pathlib import Path
import csv,json,math
def read(path):
    with Path(path).open() as f:
        return list(csv.DictReader(f))
pin=json.loads(Path('checks/pins.json').read_text())
assert pin['U153']['7'].startswith('unconnected-') and pin['U153']['11']=='GND'
assert pin['U152']['7']=='3V3_ENABLE'
print('PG',pin['U153']['7'],'PG other switch',pin['U152']['7'])
for path in ('checks/concurrent.csv','checks/routing/catalog-concurrent.csv'):
    print(path)
    for row in read(path):
        if tuple(float(row[k]) for k in ['local_V','ambient_C','theta','efficiency'])!=(8,60,43.4,.8):continue
        i=float(row['total_A'])
        other=i-float(row['buck_in_A'])
        eta=float(row['digital_A'])*3.4/(4.55*(.93-other))
        print(f"{row['case']:18s} {1000*i:7.2f} mA  Tj {float(row['junction_C']):6.2f} C  eta to fit 930 mA {100*eta:.2f}%")
        if row['case']=='settled':
            print('resistive reported feed only',row['required_feed_V'],'V')
print('Nominal post-D101 UVLO rising, discharged gate, V',.525*(1+3300/169+3300/40000))
print('3.4 V at R168 minus 1% resistance, remaining to 3440 uA',3440-3.4/990*1e6)
print('Voltage margin across R158, uV',(3440-3.4/990*1e6)*.30)
print('Effect of catalog leakage as a sensitivity only, mA',.4284*3.4/(.80*4.55))
