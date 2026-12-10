"""Replay previously limiting issued operating points at fourfold resolution on the new native circuit."""
import argparse,csv,hashlib,json
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from types import SimpleNamespace
from issued import FIELDS,HASHES
from issued_refine import trial
from native import read,verify
from pair_issued import check,fit

def run(a):
    parts=read(a.xml);verify(parts,json.loads(a.contract.read_text()));check(parts)
    a.out.mkdir(exist_ok=True,parents=True)
    original=a.out/'decks';cases=[]
    for name in ('main','timing'):
        f=a.issued/(name+'.csv')
        if hashlib.sha256(f.read_bytes()).hexdigest()!=HASHES[name]:raise ValueError('unknown suite')
        with f.open() as h: rows=list(csv.DictReader(h))
        for i in getattr(a,name):
            r=rows[i-1];deck=fit(parts,r)[0];sha=hashlib.sha256(deck.encode()).hexdigest();d=original/sha;d.mkdir(parents=True,exist_ok=True);(d/'board.cir').write_text(deck)
            cases.append(dict(source=name,source_row=str(i),bank=r['bank_start'],deck_sha256=sha))
    with ThreadPoolExecutor(a.jobs) as pool:r=list(pool.map(lambda x:trial(x,SimpleNamespace(work=original,out=a.out,spice=a.spice)),cases))
    with (a.out/'previous-extremes.csv').open('w') as f:
        w=csv.writer(f,lineterminator='\n');w.writerow(['source','source_row','bank',*FIELDS]);w.writerows(r)
if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    for k in ('xml','contract','issued','out'):p.add_argument(k,type=Path)
    p.add_argument('--spice',default='ngspice');p.add_argument('--jobs',type=int,default=3)
    p.add_argument('--main',type=int,nargs='+',default=[1999,2367,2433,2494,2506,3711,3723]);p.add_argument('--timing',type=int,nargs='+',default=[14,71,130]);run(p.parse_args())
