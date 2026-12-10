"""Apply the three compensation and trim changes to the active-MOSFET trial."""
import argparse
import json
import re
import shutil
from pathlib import Path
from sheet import children

FITS = {
    'R124': ('2.49k', 'CRCW06032K49FKEA', '', 'https://www.vishay.com/docs/20035/dcrcwe3.pdf'),
    'C125': ('150n /50V X7R 10%', 'GCM188R71H154KA64D', 'C161224', 'https://www.lcsc.com/product-detail/C161224.html'),
    'R171': ('69.8k', 'TNPW060369K8BEEA', '', 'https://www.vishay.com/docs/28758/tnpwe3.pdf'),
}

def run(source, contract, out, compensated=False, feedforward=False, balanced=False):
    fits = dict(FITS)
    revision = "E4.16" if compensated else "E4.15"
    if compensated:
        fits["R124"] = ("1.5k", "CRCW06031K50FKEA", "", FITS["R124"][3])
    if feedforward or balanced:
        revision="E4.17"
        fits["R124"]=("1.69k","CRCW06031K69FKEA","",FITS["R124"][3])
        fits["R133"]=("330R","CRCW0603330RFKEA","C844926",FITS["R124"][3])
    if balanced:
        revision="E4.18"
        fits["R171"]=("66.5k","TNPW060366K5BEEA","",FITS["R171"][3])
    cad = out/'cad'
    shutil.copytree(source, cad, dirs_exist_ok=True)
    expected = json.loads(contract.read_text())
    for name in ('Power_5V.kicad_sch', 'GR86_Rev1.kicad_pcb'):
        path = cad/name
        s = path.read_text()
        blocks = list(children(s))
        for ref, (value, mpn, lcsc, url) in fits.items():
            block, = [b for b in blocks if ('(lib_id' in b or b.startswith('(footprint ')) and f'(property "Reference" "{ref}"' in b]
            fields = dict(re.findall(r'\(property "([^"]+)" "([^"]*)"', block))
            if (fields['Value'], fields['MPN']) != (expected[ref]['value'], expected[ref]['mpn']):
                raise ValueError('unexpected previous fit at '+ref)
            updated = block
            for field, val in [('Value',value),('MPN',mpn),('SupplierMPN',mpn),('LCSC',lcsc),('Datasheet',url)]:
                old = f'(property "{field}" "{fields[field]}"'
                if updated.count(old) != 1: raise ValueError((ref,field))
                updated = updated.replace(old, f'(property "{field}" "{val}"')
            s = s.replace(block, updated, 1)
        path.write_text(s.replace('E4.14 trial',revision+' trial').replace('E4.14 TRIAL',revision+' TRIAL'))
    root = cad/'GR86_Rev1.kicad_sch'
    root.write_text(root.read_text().replace('E4.14 trial',revision+' trial'))
    for ref,(value,mpn,_,_) in fits.items(): expected[ref].update(value=value,mpn=mpn)
    (out/'contract.json').write_text(json.dumps(expected,indent=2)+'\n')

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    for arg in ('source','contract','out'): p.add_argument(arg,type=Path)
    p.add_argument("--compensated",action="store_true");p.add_argument("--feedforward",action="store_true");p.add_argument("--balanced",action="store_true")
    a=p.parse_args()
    run(a.source,a.contract,a.out,a.compensated,a.feedforward,a.balanced)
