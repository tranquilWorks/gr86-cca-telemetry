"""Independent E9.20 readback from the candidate directory. Requires KiCad CLI 10."""
import csv, json, hashlib, subprocess, tempfile
from decimal import Decimal as D
from pathlib import Path
from collections import Counter
import xml.etree.ElementTree as ET

if not __debug__:
    raise SystemExit("Enable assertions.")
root = Path.cwd()
pcb = root/'cad/GR86_Rev1.kicad_pcb'
sch = pcb.with_suffix('.kicad_sch')
assert hashlib.sha256(pcb.read_bytes()).hexdigest() == '6336da91507fb06dad61b83387dd0f436b414441b2adaa2e6e4bb6bb765d7328'
def rows(p):
    with open(p, newline='', encoding='utf-8') as f:
        return list(csv.DictReader(f))
def tab(p, k):
    a = rows(p)
    b = {r[k]: r for r in a}
    assert len(a)==len(b)
    return b
def net(p):
    x=ET.parse(p)
    pins = {(n.get('name'), p.get('ref'), p.get('pin')) for n in x.findall('nets/net') for p in n.findall('node')}
    assert len(pins)==1390 and len(x.findall('nets/net'))==324 and len(x.findall('components/comp'))==498
    return pins

with tempfile.TemporaryDirectory() as temp:
    def cli(*args):
        subprocess.run(['kicad-cli', *args], cwd=temp, check=True)
    cli('version')
    cli('sch','erc','--format','json','--severity-all','-o','erc.json',sch)
    cli('pcb','drc','--schematic-parity','--refill-zones','--all-track-errors','--severity-all','--format','json','-o','drc.json',pcb)
    cli('sch','export','netlist','--format','kicadxml','-o','net.xml',sch)
    cli('pcb','export','pos','--exclude-dnp','--units','mm','--format','csv','-o','pos.csv',pcb)
    out=Path(temp)
    erc=json.loads((out/'erc.json').read_bytes())
    drc=json.loads((out/'drc.json').read_bytes())
    assert len(erc['sheets'])==23 and all(not s['violations'] for s in erc['sheets'])
    assert all(not drc[k] for k in ('violations','unconnected_items','schematic_parity'))
    print('Project ignores', [r['key'] for r in drc['ignored_checks']])
    assert net(out/'net.xml')==net('checks/native.xml')
    print('23 sheets, 324 nets, 1390 net/ref/pin tuples match')
    native=tab(out/'pos.csv','Ref')

placed=tab('factory/positions-HOLD.csv','ref')
assert len(native)==450 and native.keys()==placed.keys()
parts=json.loads(Path('parts.json').read_bytes())
for ref,a in placed.items():
    b=native[ref]
    assert (a['native_footprint'].split(':')[-1],a['side'])==(b['Package'],b['Side']),ref
    assert (float(a['native_rotation_deg'])-float(b['Rot']))%360==0,ref
    assert (D(a['x_mm']),D(a['y_mm']))==(D(b['PosX']),D(b['PosY'])),ref
    assert a['mpn']==parts[ref]['MPN'] and a['role']==parts[ref]['Assembly'],ref
assert [r for r,item in parts.items() if item.get('Assembly')=='OWNER']==['U401']
print('Native positions match',dict(Counter(r['role'] for r in placed.values())), 'owner U401')
led=tab('factory/lots-HOLD.csv','mpn')
plan=tab('factory/intake-20261226-HOLD.csv','mpn')
cat=tab('factory/public-20261226-HOLD.csv','code')
cat.update(tab('experiments/cost/practical/public-HOLD.csv','code'))
assert len(led)==217 and led.keys()==plan.keys()
refs=[]
cash=Counter()
for part,item in plan.items():
    line=led[part]
    group=item['refs'].split()
    assert set(group)==set(line['refs'].split())
    assert all(placed[x]['mpn']==part for x in group)
    assert len(group)*50==int(item['net_annual'])==int(line['pool_net'])
    refs+=group
    p=cat[item['public_lookup']]
    n=int(item['pool_trial'])
    hint=int(p['canPresaleNumber'])
    cash['zero_hint']+=int(hint==0)
    cash['short_25']+=int(hint<int(item['per_setup_trial']))
    cash['short_50']+=int(hint<n)
    tiers=[(int(lo),int(hi),D(price)) for lo,hi,price in (s.split(':') for s in p['price_USD'].split('|'))]
    cost,=[n*rate for lo,hi,rate in tiers if lo<=n and (hi<0 or n<=hi)]
    assert cost==D(item['USD_at_pool'])
    cash['pooled_USD']+=cost
    cash['best_breaks_USD']+=min(max(n,lo)*rate for lo,hi,rate in tiers if hi<0 or n<=hi)
    if hint<n:cash['short_lines_USD']+=cost
    if part.startswith('RNCF'):cash['RNCF_USD']+=cost
    if all(x.startswith('R') and x[1:].isdigit() for x in group):cash['R_designators_USD']+=cost
assert len(refs)==len(set(refs))==len(native) and set(refs)==native.keys()
for k,v in cash.items(): print(k,v,('per board '+str(v/50)) if k.endswith('_USD') else '')
assert cash['short_50']==79 and cash['pooled_USD']==D('11039.4516')
assert len(rows('bench/first-article/record.csv'))==16 and all(r['result']=='BLOCKED' for r in rows('bench/first-article/record.csv'))
print('16 blocked records. Public counters and displayed tiers only.')
a=rows('checks/open-delta-HOLD.csv')
assert len(a)==34 and sum(int(x['E919']) for x in a)==87 and all(int(x['E920'])==0 for x in a)
data=[r for r in rows('experiments/ten-mesh/transfer-service8-HOLD.csv') if r['clears_cap_floors']=='True']
assert len(data)==24
print('U801 over limits',sum(D(r['peak_feed_mA'])>244 for r in data),'current and',sum(D(r['peak_drop_mV'])>50 for r in data),'drop, of',len(data))
feed=[r for r in rows('case/feed-HOLD.csv') if r['profile']=='full' and r['shape']=='step' and D(r['high_or_amp_V'])==D('12.2') and D(r['display_A'])==D('0.7') and D(r['box_uF'])==120]
for r in feed:
    print('12.6 to 12.2 and return, edge us',r['rise_or_half_us'],'main, display, sum margins mA',
          *[1000*(D(a)-D(r[k])) for k,a in zip(['peak_F101','F1101','peak_both'],['.790','.890','1.790'])])
s=tab('experiments/sensor/startup-HOLD.csv','trial')['nominal']
print('U1401 nominal, spare mA / nC', 480-D(s['max_cycle_mA']),480-D(s['max_1us_nC']))
z=rows('experiments/clock-trace-HOLD.csv')
cross=[D(b['relative_ns']) for a,b in zip(z,z[1:]) if D(a['socket_V'])<D('1.790')<=D(b['socket_V']) and D(b['relative_ns'])>=0]
print('Clock 1.790 V upward crossings in [0,30) ns',sum(t<30 for t in cross),'later ns',*[str(t) for t in cross if t>=30])
print('Readback complete. HOLD. Results include model failures.')
