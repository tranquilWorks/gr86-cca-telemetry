"""Candidate-only readback. Run from E921. Uses K10 or kicad-cli."""
import csv
import json
import os
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory
from decimal import Decimal as D
import xml.etree.ElementTree as ET

if not __debug__:
    raise SystemExit('Assertions required')
root=Path.cwd()
old=root.parent/'E920'
project,=list((root/'cad').glob('*.kicad_pro'))
pcb=project.with_suffix('.kicad_pcb')
sch=project.with_suffix('.kicad_sch')
settings=json.loads(project.read_bytes())
base=json.loads((old/'cad/GR86_Rev1.kicad_pro').read_bytes())
for section in ('board','erc'):
    cfg=settings[section] if section=='erc' else settings[section]['design_settings']
    ref=base[section] if section=='erc' else base[section]['design_settings']
    assert not cfg.get('erc_exclusions') and not cfg.get('drc_exclusions'), 'new exclusions'
    if section=='erc':
        assert cfg.get('rule_severities',{})==ref.get('rule_severities',{}),'ERC rules changed'
    rank={'ignore':0,'warning':1,'error':2}
    for k,prior in ref.get('rule_severities',{}).items():
        assert rank[cfg['rule_severities'][k]]>=rank[prior],k


def rows(p):
    with open(p,newline='') as f:
        return list(csv.DictReader(f))


def index(p,key):
    a=rows(p)
    data={r[key]:r for r in a}
    assert data and len(data)==len(a),'duplicate or absent records'
    return data


def pins(p):
    t=ET.parse(p)
    data=sorted((n.get('name'),pin.get('ref'),pin.get('pin'))
                for n in t.findall('nets/net') for pin in n.findall('node'))
    assert data
    return data


with TemporaryDirectory() as tmp:
    def run(*args):
        subprocess.run([os.environ.get('K10','kicad-cli'),*args],check=True,cwd=tmp)
    run('version')
    run('sch','erc','--severity-all','--format','json','-o','erc.json',sch)
    run('pcb','drc','--refill-zones','--all-track-errors','--schematic-parity',
        '--format','json','--severity-all','-o','drc.json',pcb)
    run('sch','export','netlist','--format','kicadxml','-o','net.xml',sch)
    run('pcb','export','pos','--exclude-dnp','--units','mm','--format','csv','-o','pos.csv',pcb)
    out=Path(tmp)
    erc=json.loads((out/'erc.json').read_bytes())
    drc=json.loads((out/'drc.json').read_bytes())
    assert erc['sheets']
    problems=[v for sheet in erc['sheets'] for v in sheet['violations']]
    for k in ('violations','unconnected_items','schematic_parity'):
        problems.extend(drc[k])
    assert not problems,(len(problems),problems[:3])
    assert pins(out/'net.xml')==pins('checks/native.xml'),'connectivity drift'
    positions=index(out/'pos.csv','Ref')

items=json.loads((root/'parts.json').read_bytes())
factory=index('factory/positions-HOLD.csv','ref')
assert {r for r,v in items.items() if v.get('Assembly')=='OWNER'}=={'U401'}
assert items['U401']['MPN'].startswith('PA1616D')
assert positions.keys()==factory.keys()=={r for r,v in items.items() if v.get('Assembly','').startswith('FACTORY_')}
for ref,p in positions.items():
    v=factory[ref]
    assert (v['role'],v['mpn'])==(items[ref]['Assembly'],items[ref]['MPN']),ref
    assert v['native_footprint']==items[ref]['Footprint'] and v['native_footprint'].split(':')[-1]==p['Package'],ref
    assert p['Side']==v['side'] and (D(v['native_rotation_deg'])-D(p['Rot']))%360==0,ref
    assert D(p['PosX'])==D(v['x_mm']) and D(p['PosY'])==D(v['y_mm']),ref
seen=set()
for mpn,r in index('factory/lots-HOLD.csv','mpn').items():
    refs=r['refs'].split()
    assert refs and len(set(refs))==len(refs) and seen.isdisjoint(refs),mpn
    assert all(factory[x]['mpn']==mpn and factory[x]['role']==r['assembly'] for x in refs),mpn
    assert int(r['A_net'])==int(r['B_net'])==25*len(refs) and int(r['pool_net'])==50*len(refs),mpn
    seen.update(refs)
assert seen==factory.keys()
print(len(erc['sheets']),'sheets,',len(positions),'factory placements. No reported ERC, DRC, parity or open errors.')
