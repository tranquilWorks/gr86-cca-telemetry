"""Combine the 100 pF reference correction with the 47 ohm gate network, a compact resistor and shifted power switches."""
import argparse,json,re,shutil
from pathlib import Path
from sheet import children
from title_revision import update

def prepare(src,reference,gate_contract,partlib,out):
    cad=out/'cad';shutil.copytree(src,cad,dirs_exist_ok=True)
    spec=json.loads(gate_contract.read_text());root=reference/'GR86_Rev1.kicad_pcb'
    for filename in ('Power_5V.kicad_sch','GR86_Rev1.kicad_pcb'):
        path=cad/filename;source=path.read_text()
        def block(s,ref):
            return next(v for v in children(s) if v.startswith(('(footprint ','(symbol ')) and '(property "Reference" "'+ref+'"' in v)
        sh=block(source,'C130');replacement=block((reference/filename).read_text(),'C130');source=source.replace(sh,replacement)
        if filename.endswith('kicad_sch'):
            old=block(source,'R186');source=source.replace(old,old.replace('RevB:R_0805_2012Metric','E4:R_0402_1005Metric').replace('CRCW080547R0FKEAHP','CRCW040247R0FKEDHP'))
        else:
            assert source.count('GR86 R2D E4.23 TRIAL')==1
            source=source.replace('GR86 R2D E4.23 TRIAL','GR86 R2D E4.25 TRIAL')
        path.write_text(source)
    update(cad,'E4.25')
    shutil.copyfile(partlib,cad/'libraries/E4.pretty'/partlib.name)
    spec['C130'].update(value='100p /50V C0G 1%',mpn='C0603C101F5GACAUTO');spec['R186'].update(footprint='E4:R_0402_1005Metric',mpn='CRCW040247R0FKEDHP')
    (out/'contract.json').write_text(json.dumps(spec,indent=2)+'\n')
if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    for n in ('src','reference','gate_contract','partlib','out'):p.add_argument(n,type=Path)
    prepare(**vars(p.parse_args()))
