"""Bind an existing set of 30 powered switching fixtures to the native DNP and C137 population."""
import argparse,hashlib,json,re,shutil
from pathlib import Path
from xml.etree.ElementTree import parse
from native import read,verify,value
from softstart_candidate import CAP
from gate_network_windows import main

def rebind(a):
    parts=read(a.xml);verify(parts,json.loads(a.contract.read_text()))
    nodes=parse(a.xml)
    if nodes.find("components/comp[@ref='R137']/property[@name='dnp']") is None or parts['C137'][1]!=CAP:raise ValueError('unexpected soft start')
    record=[]
    for family in ('balanced-clock','balanced-powered'):
        for original in sorted((a.sources/family).glob('*/*/trial.cir')):
            if original.parent.parent.name.startswith('retry'):continue
            dest=a.work/original.parent.relative_to(a.sources);dest.mkdir(parents=True,exist_ok=True)
            deck=original.read_text();deck,n=re.subn(r'^Rassist clk ss 88700(?:\.0)?\n','',deck,flags=re.M);assert n==1
            def cap(m):return f'Css ss 0 {value(parts,"C137"):.10g} '+m[1]
            deck,n=re.subn(r'^Css ss 0 2\.2e-07 (IC=\S+)$',cap,deck,flags=re.M);assert n==1
            (dest/'trial.cir').write_text(deck)
            for n in ('.spiceinit','vendor.lib'):shutil.copyfile(original.parent/n,dest/n)
            record.append(dict(case=original.relative_to(a.sources).as_posix(),original_sha256=hashlib.sha256(original.read_bytes()).hexdigest(),deck_sha256=hashlib.sha256(deck.encode()).hexdigest()))
    if len(record)!=30:raise ValueError(len(record))
    (a.work/'fitted-fixtures.json').write_text(json.dumps(record,indent=2)+'\n')

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    for k in ('xml','contract','sources','work'):p.add_argument(k,type=Path)
    a=p.parse_args();rebind(a)
