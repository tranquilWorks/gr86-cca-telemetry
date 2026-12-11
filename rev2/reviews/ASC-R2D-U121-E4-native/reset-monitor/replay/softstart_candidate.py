"""Build the E4.19 engineering candidate from E4.18 with the fitted internal soft start."""
import argparse
import json
import re
import shutil
from pathlib import Path
from sheet import children

CAP='C1210C473JAGACAUTO'
def make(source,out):
    dest=out/'cad';shutil.copytree(source/'cad',dest,dirs_exist_ok=True)
    expected=json.loads((source/'contract.json').read_text())
    assert expected['C137']['mpn']=='C1210X224J3GACAUTO' and expected['R137']['value']=='88.7k'
    for name in ('Power_5V.kicad_sch','GR86_Rev1.kicad_pcb'):
        path=dest/name;s=path.read_text()
        for ref in ('C137','R137'):
            block,=[b for b in children(s) if ('(lib_id' in b or b.startswith('(footprint ')) and f'(property "Reference" "{ref}"' in b]
            changed=block
            if ref=='C137':
                for key,val in [('Value','47n'),('MPN',CAP),('SupplierMPN',CAP),('LCSC','C2171829'),('Datasheet','https://www.lcsc.com/product-detail/C2171829.html')]:
                    changed,n=re.subn(r'(\(property "'+key+r'" ")[^"]*"',lambda m:m[1]+val+'"',changed);assert n==1
            elif name.endswith('sch'):
                assert changed.count('(dnp no)')==1;changed=changed.replace('(dnp no)','(dnp yes)')
            else:
                changed,n=re.subn(r'\(attr ([^)]*)\)',r'(attr \1 dnp)',changed);assert n==1
            s=s.replace(block,changed,1)
        path.write_text(s.replace('E4.18 trial','E4.19 trial').replace('E4.18 TRIAL','E4.19 TRIAL'))
    root=dest/'GR86_Rev1.kicad_sch';root.write_text(root.read_text().replace('E4.18 trial','E4.19 trial'))
    expected['C137'].update(mpn=CAP,value='47n');expected['R137']['dnp']=True
    (out/'contract.json').write_text(json.dumps(expected,indent=2)+'\n')

if __name__=='__main__':
    ap=argparse.ArgumentParser(description=__doc__);ap.add_argument('source',type=Path);ap.add_argument('out',type=Path)
    a=ap.parse_args();make(a.source,a.out)
