"""Replay all issued rows with the selected high- and low-side channel resistances weighted by actual duty."""
import argparse,csv,hashlib,json,re
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from issued import HASHES,FIELDS,fixture,simulate
from native import read,verify
from pair_candidate import PARTS
from channel_loss import resistance
def check(parts):
    for ref,mpn in PARTS.items():
        if parts[ref][1]!=mpn+'X':raise ValueError('wrong fitted MOSFET at '+ref)
    if parts['Q121'][2]['5']!='5V_VIN_BLOCKED' or parts['Q122'][2]['5']!='5V_SW':raise ValueError('power channel assignment')
def fit(parts,row):
    src,stop,hz,vz=fixture(parts,row)
    line='Rloss drive sw '+resistance(parts,float(row['switch_ohm']))
    if src.splitlines().count(line)!=1:raise ValueError('channel loss mismatch')
    return src,stop,hz,vz
def run(a,fit_case=fit):
    parts=read(a.xml);verify(parts,json.loads(a.contract.read_text()));check(parts);a.work.mkdir(parents=True,exist_ok=True);idx=[];cases={}
    for suite,sha in HASHES.items():
        p=a.issued/(suite+'.csv')
        if hashlib.sha256(p.read_bytes()).hexdigest()!=sha:raise ValueError(suite)
        with p.open() as f:
            for i,row in enumerate(csv.DictReader(f),1):
                data=fit_case(parts,row);key=hashlib.sha256(data[0].encode()).hexdigest()
                idx.append((suite,i,row['bank_start'],key));cases[key]=data
    with ThreadPoolExecutor(a.jobs) as pool:measured=dict(pool.map(lambda item:simulate(item,a),cases.items()))
    with (a.work/'issued.csv').open('w') as f:
        w=csv.writer(f,lineterminator='\n');w.writerow(['source','source_row','bank','deck_sha256','solve',*FIELDS,'averaged_screen'])
        for row in idx:w.writerow([*row,*measured[row[-1]]])
if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    for k in ('xml','contract','issued','work'):p.add_argument(k,type=Path)
    p.add_argument('--spice',default='ngspice');p.add_argument('--jobs',type=int,default=8);run(p.parse_args())
