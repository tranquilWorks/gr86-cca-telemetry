"""Build a separately identified native evaluation for two active same-land MOSFETs."""
import argparse,json,re,shutil
from pathlib import Path
from sheet import children
PARTS={'Q121':'BUK9M43-100E','Q122':'BUK9M120-100E'}
OLD='BUK9M60-100L'
def run(a):
    dest=a.out/'cad';shutil.copytree(a.cad,dest,dirs_exist_ok=True)
    p=dest/'Power_5V.kicad_sch';s=p.read_text()
    lib=next(b for b in children(s) if b.startswith('(lib_symbols'))
    block=next(b for b in children(lib) if b.startswith('(symbol "E4:'+OLD+'"'))
    s=s.replace(block,'\n'.join(block.replace(OLD,v) for v in PARTS.values()),1)
    for ref,new in PARTS.items():
        block=next(b for b in children(s) if '(lib_id' in b and f'(property "Reference" "{ref}"' in b)
        if block.count(OLD)<5:raise ValueError(ref)
        s=s.replace(block,block.replace(OLD,new),1)
    p.write_text(s.replace('R2D PWR-E4.13 ENG','R2D PWR-E4.14 trial').replace('(date "2026-12-09")','(date "2026-12-10")'))
    root=dest/'GR86_Rev1.kicad_sch';root.write_text(root.read_text().replace('R2D PWR-E4.13 engineering schematic','R2D PWR-E4.14 trial schematic'))
    lib=dest/'libraries/E4.kicad_sym';s=lib.read_text();block=next(b for b in children(s) if b.startswith('(symbol "'+OLD+'"'))
    lib.write_text(s.replace(block,'\n'.join(block.replace(OLD,v) for v in PARTS.values()),1))
    p=dest/'GR86_Rev1.kicad_pcb';s=p.read_text()
    def update(m):
        for ref,new in PARTS.items():
            if f'(property "Reference" "{ref}"' in m[0]:return m[0].replace(OLD,new)
        return m[0]
    s=re.sub(r'^\t\(footprint\b.*?^\t\)\n',update,s,flags=re.M|re.S)
    s=s.replace('GR86 R2D E4.13 ENG','GR86 R2D E4.14 TRIAL');p.write_text(s)
    ct=json.loads(a.contract.read_text())
    for ref,new in PARTS.items():
        if ct[ref]['mpn']!=OLD+'X':raise ValueError(ref)
        ct[ref].update(mpn=new+'X',value=new,symbol='E4:'+new)
    (a.out/'contract.json').write_text(json.dumps(ct,indent=2)+'\n')
if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    for k in ('cad','contract','out'):p.add_argument(k,type=Path)
    run(p.parse_args())
