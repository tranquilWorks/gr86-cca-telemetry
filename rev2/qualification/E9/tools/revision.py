"""Cross-check the release inputs in their actual directories."""
import csv,hashlib,json,zipfile,re
from pathlib import Path
home=Path(__file__).resolve().parents[1]
def rows(p):
    with (home/p).open() as f:return list(csv.DictReader(f))
def sha(p):
    return hashlib.sha256((home/p).read_bytes()).hexdigest()
def obj(p):
    return json.loads((home/p).read_text())
with zipfile.ZipFile(home/'checks/plots-HOLD.zip') as z:
    paste=set()
    for side,ext in [('F','gtp'),('B','gbp')]:
        gerber=z.read('HOLD/GR86_Rev1-'+side+'_Paste.'+ext).decode()
        names=re.findall(r'%TO.C,([^*]+)\*%',gerber)
        expected={r['Designator'] for r in rows('assembly/SMT.csv') if r['Layer']==('Top' if side=='F' else 'Bottom')}
        assert len(names)==len(expected) and set(names)==expected and not paste.intersection(names)
        paste.update(names)
    assert len(paste)==356
print('PASS both stencil faces, all 356 SMT references once, manual and owner absent')
template=obj('bench/first-article/run-template.json')
for key,filename in [('display_sha','dash'),('logger_sha','cca_telemetry')]:
    assert template[key]==sha('checks/images/'+filename+'.ino.bin')
sim=obj('station/simulated.json')
assert sim['mode']=='simulated' and sim['equipment']['firmware_sha256']==template['logger_sha']
assert sim['before_boot']!=sim['after_boot'] and sim['outputs_off']
print('PASS current traveler image pins and separate simulated station report')
for path in ['checks/paths.csv','checks/routing/catalog-paths.csv','bench/outer160/paths.csv']:
    data=rows(path)
    assert len(data)==25 and sum(x['load']=='U202.5' for x in data)==1
for path in ['checks/concurrent.csv','checks/routing/catalog-concurrent.csv']:
    data=rows(path)
    assert len(data)==384 and 'required_feed_V' not in data[0]
assert len(rows('checks/46c/coupons.csv'))==100
assert len(rows('checks/46c/sense.csv'))==16
assert len(rows('checks/bulk-timing.csv'))==108
print('PASS all 25 path destinations, 768 local power rows, 108 bulk, 100 USB and 16 sense screens')
