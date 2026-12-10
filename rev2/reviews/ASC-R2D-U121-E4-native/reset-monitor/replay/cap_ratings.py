"""Correct the printed voltage rating for the exact fitted Murata 100 nF capacitor."""
import argparse,json,re
from pathlib import Path
from sheet import children
MPN='GCM188R71H104KA57D'
OLD='100n /16V X7R'
NEW='100n /50V X7R'
URL='https://www.lcsc.com/product-detail/Multilayer-Ceramic-Capacitors-MLCC-SMD-SMT_muRata_GCM188R71H104KA57D_100nF-104-10-50V-Car-level_C85864.html'
def update(block,changed):
    if not re.search(r'\(property\s+"MPN"\s+"'+MPN+r'"',block):return block
    value=r'(\(property\s+"Value"\s+")'+OLD+'"'
    updated,n=re.subn(value,lambda m:m[1]+NEW+'"',block)
    if n:
        if n!=1:raise ValueError('ambiguous value')
        changed.append(re.search(r'\(property\s+"Reference"\s+"([^"]+)',block)[1])
    return updated
def run(a):
    byfile={}
    for path in sorted(a.cad.glob('*.kicad_sch')):
        src=path.read_text();changed=[]
        for block in children(src):
            if not block.startswith('(symbol') or '(lib_id' not in block:continue
            after=update(block,changed)
            if after!=block:src=src.replace(block,after,1)
        if changed:path.write_text(src);byfile[path.name]=changed
    contract=json.loads(a.contract.read_text())
    for ref in byfile.get('Power_5V.kicad_sch',[]):
        if (contract[ref]['mpn'],contract[ref]['value'])!=(MPN,OLD):raise ValueError(ref)
        contract[ref]['value']=NEW
    a.contract.write_text(json.dumps(contract,indent=2)+'\n')
    if a.board:
        changed=[];raw=a.board.read_text();raw=re.sub(r'^\t\(footprint\b.*?^\t\)\n',lambda m:update(m[0],changed),raw,flags=re.M|re.S)
        if sorted(changed)!=sorted(ref for refs in byfile.values() for ref in refs):raise ValueError('board and schematic corrections differ')
        a.board.write_text(raw)
    a.log.write_text(json.dumps({'MPN':MPN,'before':OLD,'after':NEW,'source':URL,'sheets':byfile},indent=2)+'\n')
if __name__=='__main__':
    ap=argparse.ArgumentParser(description=__doc__)
    for k in ('cad','contract','log'):ap.add_argument(k,type=Path)
    ap.add_argument('--board',type=Path);run(ap.parse_args())
