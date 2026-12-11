"""Test local bootstrap damping or a shorter main loop in the complete cold feedback model."""
import argparse,hashlib,json,re,shutil
from pathlib import Path
from native import read,value

def build(source,xml,out,case):
    baseline=(source/'cold.cir').read_text();parts=read(xml)
    assert 'Cbst_package bst sw 10p' in baseline and 'Cshunt rail za 1.02e-08' in baseline
    deck=baseline.replace('Cshunt rail za 1.02e-08',f'Cshunt rail za {1.02*value(parts,"C130"):.12g}')
    if case=='short':
        deck,count=re.subn(r'(?m)^Lbst_loop bst_trace bst_pad \S+n$', 'Lbst_loop bst_trace bst_pad .6n',deck);assert count==1
    elif case=='rc22n':
        deck=deck.replace('Cbst_package bst sw 10p','Cbst_package bst sw 10p\nRboot_damp bst damp_land 1\nLboot_damp damp_land damp_cap .6n\nCboot_damp damp_cap sw 22n')
    else:raise ValueError(case)
    out.mkdir(exist_ok=True,parents=True);(out/'cold.cir').write_text(deck);shutil.copyfile(source/'controller.lib',out/'controller.lib')
    (out/'binding.json').write_text(json.dumps(dict(source_sha256=hashlib.sha256(baseline.encode()).hexdigest(),candidate_xml_sha256=hashlib.sha256(xml.read_bytes()).hexdigest(),case=case,main_loop_nH=float(re.search(r'(?m)^Lbst_loop bst_trace bst_pad (\S+)n$',deck)[1]),candidate_sha256=hashlib.sha256(deck.encode()).hexdigest()),indent=2)+'\n')
if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    for k in ('source','xml','out'):p.add_argument(k,type=Path)
    p.add_argument('case',choices=['short','rc22n']);build(**vars(p.parse_args()))
