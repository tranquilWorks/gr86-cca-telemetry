"""Reopen the staged board with native KiCad and check every field and net.
Run on an isolated copy only. Also make a K9 zone refill for CAM analysis.
"""
from pathlib import Path
from collections import Counter
import json,re,sys
from xml.etree import ElementTree as et
import pcbnew as k

e=Path(__file__).resolve().parents[1]
work=Path.cwd()
assert (work/'cad').resolve()!=(e/'cad').resolve() and __debug__
board=work/'cad/GR86_Rev1.kicad_pcb'
assert board.read_bytes()==(e/'cad'/board.name).read_bytes()
b=k.LoadBoard(str(board))
src=et.parse(work/'native.xml')
components={f.get('ref'):f for f in src.findall('components/comp')}
parts=json.loads((e/'parts.json').read_text())
assert set(parts)==set(components)
pins={(p.get('ref'),p.get('pin')):net.get('name') for net in src.findall('nets/net') for p in net}
seen=Counter()
missing=Counter()
for r,f in components.items():
    part=parts[r]
    fp=b.FindFootprintByReference(r)
    assert fp.GetValue()==f.findtext('value')==part['Value'],r
    assert fp.GetFPIDAsString()==f.findtext('footprint')==part['Footprint'],r
    assert fp.GetPath().AsString().endswith(f.find('sheetpath').get('tstamps')+part['id']),r
    fields={a.get('name'):a.text or '' for a in f.findall('fields/field')}
    for key in ['MPN','SupplierMPN','LCSC','Assembly','Manufacturer','Description']:
        assert part.get(key,'')==fields.get(key,''),(r,key)
        prop=fp.GetFieldByName(key)
        value=prop.GetText() if prop else ''
        if value!=part.get(key,''):
            missing[key]+=1
            if missing[key]<4:print('field',r,key,value[:45],part.get(key,'')[:45])
    for pad in fp.Pads():
        n=pad.GetNumber()
        if not n:continue
        assert pins.get((r,n),'')==pad.GetNetname(),(r,n,pad.GetNetname())
        if (r,n) in pins:seen[r,n]+=1
assert set(seen)==set(pins),set(pins)-set(seen)
print('pins',len(seen),'landings',sum(seen.values()),'field mismatches',missing)
assert not missing,missing
assert b.GetCopperLayerCount()==6
assert set(x.GetReference() for x in b.GetFootprints())-parts.keys()==set('MH901 MH902 MH903 MH904 MH1401 MH1402'.split())
k.ZONE_FILLER(b).Fill(b.Zones())
k.SaveBoard(str(board),b)
