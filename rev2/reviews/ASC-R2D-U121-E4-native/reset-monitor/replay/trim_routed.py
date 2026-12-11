"""Fit the 69.8 kohm feedback trim to the connected E4.21 project and regenerate the issued circuit inputs."""
import argparse
import csv
import hashlib
import json
import shutil
from pathlib import Path
from native import read,verify
from sheet import children


def change(src,out):
    cad=out/'cad';shutil.copytree(src/'cad',cad,dirs_exist_ok=True)
    spec=json.loads((src/'contract.json').read_text());old='TNPW060366K5BEEA';new='TNPW060369K8BEEA'
    assert spec['R171']['mpn']==old and spec['R171']['value']=='66.5k'
    for name in ('GR86_Rev1.kicad_pcb','Power_5V.kicad_sch'):
        f=cad/name;s=f.read_text();block,=[item for item in children(s) if (item.startswith('(footprint ') or item.startswith('(symbol ')) and '(property "Reference" "R171"' in item]
        assert block.count(old)==2 and '(property "Value" "66.5k"' in block
        s=s.replace(block,block.replace(old,new).replace('(property "Value" "66.5k"','(property "Value" "69.8k"'))
        f.write_text(s.replace('E4.21 TRIAL','E4.22 TRIAL').replace('E4.21 trial','E4.22 trial'))
    f=cad/'GR86_Rev1.kicad_sch';f.write_text(f.read_text().replace('E4.21 trial','E4.22 trial'))
    spec['R171'].update(mpn=new,value='69.8k');(out/'contract.json').write_text(json.dumps(spec,indent=2)+'\n')


def generate(old,xml,spec,corpus,previous,out):
    from softstart_issued import fit_native
    from pair_issued import check
    from issued import HASHES
    original=read(old);parts=read(xml);verify(parts,json.loads(spec.read_text()));check(parts)
    assert {k for k in parts if original[k]!=parts[k]}=={'R171'} and original.unfitted==parts.unfitted
    out.mkdir(exist_ok=True,parents=True)
    with (previous/'issued.csv').open() as f:prior={(r['source'],int(r['source_row'])):r['deck_sha256'] for r in csv.DictReader(f)}
    with (out/'issued.csv').open('w') as f:
        w=csv.writer(f,lineterminator='\n');w.writerow(['source','source_row','bank','deck_sha256','previous_hash'])
        for group,sha in HASHES.items():
            raw=corpus/(group+'.csv')
            if hashlib.sha256(raw.read_bytes()).hexdigest()!=sha:raise ValueError('issued source mismatch')
            for i,row in enumerate(csv.DictReader(raw.open()),1):
                before=fit_native(original,row)[0];after=fit_native(parts,row)[0];original_hash=hashlib.sha256(before.encode()).hexdigest()
                assert original_hash==prior[group,i]
                before_lines=before.splitlines();after_lines=after.splitlines()
                assert len(before_lines)==len(after_lines) and [a.split()[0] for a,b in zip(before_lines,after_lines) if a!=b]==['Rauxupper']
                key=hashlib.sha256(after.encode()).hexdigest();d=out/key;d.mkdir(exist_ok=True);(d/'board.cir').write_text(after)
                w.writerow([group,i,row['bank_start'],key,original_hash])


if __name__=='__main__':
    cli=argparse.ArgumentParser(description=__doc__);s=cli.add_subparsers(dest='mode',required=True)
    for mode,params in [('change','src out'),('generate','old xml spec corpus previous out')]:
        p=s.add_parser(mode)
        for n in params.split():p.add_argument(n,type=Path)
    a=vars(cli.parse_args());mode=a.pop('mode');(change if mode=='change' else generate)(**a)
