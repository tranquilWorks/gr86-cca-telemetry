"""Run the issued corpus using the native unfitted R137 and the actual C137 value."""
import argparse
import json
from pathlib import Path
from xml.etree.ElementTree import parse
from native import value
from softstart_screen import trial
from pair_issued import run
from softstart_candidate import CAP

def fit_native(parts,row):
    if parts['C137'][1]!=CAP:raise ValueError('wrong startup capacitor')
    return trial(parts,row,1e9*value(parts,'C137'),value(parts,'R138')/1e3,False,True)

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    for k in ('xml','contract','issued','work'):p.add_argument(k,type=Path)
    p.add_argument('--spice',default='ngspice');p.add_argument('--jobs',type=int,default=8)
    a=p.parse_args();parts={c.get('ref'):c for c in parse(a.xml).findall('components/comp')}
    c=json.loads(a.contract.read_text())
    if not c['R137'].get('dnp') or parts['R137'].find("property[@name='dnp']") is None or parts['C137'].find("property[@name='dnp']") is not None:raise ValueError('R137/C137 population')
    run(a,fit_native)
