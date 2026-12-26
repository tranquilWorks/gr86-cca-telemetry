"""Reproduce the native E9.21 issue from frozen 257, including library shapes.

Run under KiCad 9 Python into a new directory. Do not overwrite a live project.
"""
import copy
import json
from pathlib import Path
import re
import shutil
import sys

E=Path(__file__).resolve().parents[1]
B=E.parent/'E920'
SOURCE=B/'cad'
LIB=Path('libraries/RevB.pretty')
GENERIC='R_0603_1608Metric'
PATTERNS={
    # identity, centre, pad X, pad Y, courtyard half X/Y, silkscreen half X
    'R203':('E921_PTFR_0603',.925,1.,1.06,1.68,.79,.18),
    'R1407':('E921_CRCW_0603',.75,.75,1.,1.48,.75,.16),
}
PREVIOUS=json.loads((B/'parts.json').read_text())
PARTS=copy.deepcopy(PREVIOUS)
for x,donor,value in [('R203','R163','1k /0.02% 10ppm'),('R1407','R154','1k /1% 100ppm')]:
    assert PARTS[x]['MPN']=='RNCF0603TKW1K00'
    for key in ('MPN','Datasheet','SupplierMPN','Manufacturer','ProcurementURL','ProcurementRoute','LCSC'):
        PARTS[x][key]=PARTS[donor][key]
    PARTS[x].update(Value=value,Footprint='RevB:'+PATTERNS[x][0])
for ref,old,mpn,number in (
    ('D101','SDT15150VP5-13D','SDT15150VP5-7','C7357199'),
    ('C177','GCM1885C1H182FA16J','GCM1885C1H182FA16D','C17318160')):
    assert PARTS[ref]['MPN']==old
    PARTS[ref].update(MPN=mpn,SupplierMPN=mpn,LCSC=number,
                      ProcurementURL='https://jlcpcb.com/partdetail/'+number)
PARTS['C177']['Datasheet']='https://pim.murata.com/asset/pim4/ceramicCapacitorSMD/GCM1885C1H182FA16-01A-EN_PDF_CERAMICCAPACITORSMD'
assert PARTS['C1105']['MPN']=='GCM188R71H104KA57D' and PARTS['C1105']['LCSC']=='C85864'
PARTS['C1105'].update(Value='100n /50V X7R',Drawing='100n / 50V',
                      Description='Murata GCM188R71H104KA57D / 100n /50V X7R')
CHANGES={x:{key:v for key,v in p.items() if PREVIOUS[x][key]!=v}
         for x,p in PARTS.items() if p!=PREVIOUS[x]}
assert set(CHANGES)==set(PATTERNS)|{'C177','D101','C1105'}

def update(s):
    return (s.replace('B3-E9.20','B3-E9.21').replace('E9.20 engineering HOLD','E9.21 engineering HOLD')
            .replace('R2D E9.20','R2D E9.21').replace('2026-12-21','2026-12-26')
            .replace('E9.20 population','E9.21 population'))

def pads(s,x):
    name,centre,l,w,cyx,cyy,silk=PATTERNS[x]
    s=s.replace('"'+GENERIC+'"','"'+name+'"')
    for old,new in [('0.825 0)',f'{centre:g} 0)'),('(size 0.8 0.95)',f'(size {l:g} {w:g})'),
                    ('1.48 ',f'{cyx:g} '),('0.73)',f'{cyy:g})'),('0.237258 ',f'{silk:g} ')]:
        assert old in s,(old,x)
        s=s.replace(old,new)
    s,n=re.subn(r'\(descr "[^"]+"\)',f'(descr "{name}, E9.21, reflow. See sourcing/DECISIONS.md.")',s)
    assert n==1 and s.count(f'(size {l:g} {w:g})')==2
    return s

def props(s,x,board):
    for key,v in CHANGES[x].items():
        if key=='Drawing' and not board:
            assert x=='C1105' and '(property "Drawing"' not in s
            continue
        before=PREVIOUS[x][key]
        if key=='Footprint' and board:
            old=f'(footprint "{before}"'
            new=f'(footprint "{v}"'
        else:
            old=f'(property "{key}" "{before}"'
            new=f'(property "{key}" "{v}"'
        assert s.count(old)==1,(x,key)
        s=s.replace(old,new)
    return pads(s,x) if board and x in PATTERNS else s

def issue(dst):
    assert __debug__ and not dst.exists()
    cad=dst/'cad'
    shutil.copytree(SOURCE,cad,ignore=shutil.ignore_patterns('*.kicad_prl','*.lck'))
    (dst/'parts.json').write_text(update(json.dumps(PARTS,ensure_ascii=False,indent=1)+'\n'))
    placement=json.loads((B/'placement.json').read_text())
    placement['positions_mm_deg_side']['R203']=[72.625,9.3,0,'B']
    # Four fewer inherited ESP_EN segments match the E919 extraction.
    old=placement['withdrawn_copper_items']
    old['ESP_EN']=old.get('ESP_EN',0)+4
    (dst/'placement.json').write_text(json.dumps(placement,indent=1)+'\n')
    for x,(name,*_) in PATTERNS.items():
        original=(SOURCE/LIB/(GENERIC+'.kicad_mod')).read_text()
        (cad/LIB/(name+'.kicad_mod')).write_text(pads(original,x))
    changed=[]
    for f in sorted(cad.glob('*.kicad_sch')):
        lines=f.read_text().splitlines(keepends=True)
        for i,s in enumerate(lines):
            if not s.startswith('(symbol (lib_id '):continue
            for x in CHANGES:
                if f'(property "Reference" "{x}"' in s:
                    lines[i]=props(s,x,False)
                    changed.append(x)
        f.write_text(update(''.join(lines)))
    assert sorted(changed)==sorted(CHANGES)
    pcb=cad/'GR86_Rev1.kicad_pcb'
    src=pcb.read_text()
    for x in CHANGES:
        key=f'(property "Reference" "{x}"'
        assert src.count(key)==1
        start=src.rindex('(footprint "',0,src.index(key))
        end=src.index('\n\t)\n',src.index(key))
        src=src[:start]+props(src[start:end],x,True)+src[end:]
    # Merge the two almost coincident ESP_EN branches at the existing
    # via. One 45 degree exit to the pad, no stub or narrow etched slot.
    def drop(m):
        return '' if any(x in m[0] for x in ('(start 73.625 9.7)','(start 72.2 8.3)')) else m[0]
    count=src.count('\n\t(segment\n')
    src=re.sub(r'\n\t\(segment\n.*?\n\t\)',drop,src,flags=re.S)
    assert count-src.count('\n\t(segment\n')==3
    for old,new,count in [('72.8 9.7','72.625 9.3',1),
                          ('70.6 8.3','70.5 8.2',2),('72.2 8.3','72.45 8.2',1),
                          ('73.625 9.375','73.55 9.3',1),
                          ('72.6 10.325','72.6 10.2',2),
                          ('71.975 9.7','71.7 9.3',1)]:
        assert src.count(' '+old+')')==count,old
        src=src.replace(' '+old+')',' '+new+')')
    pcb.write_text(update(src))
    # Refill from the actual edited copper, then verify both tool versions.
    import pcbnew as k
    board=k.LoadBoard(str(pcb))
    assert k.GetBuildVersion().startswith('9.0.9')
    k.ZONE_FILLER(board).Fill(board.Zones())
    assert k.SaveBoard(str(pcb),board)

if __name__=='__main__':
    if not __debug__ or len(sys.argv)!=2:raise SystemExit("issue.py NEW_DIRECTORY")
    issue(Path(sys.argv[1]).resolve())
