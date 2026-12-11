"""Compare the inherited averaged SS model with the vendor macro's SS-to-FB clamp path."""
import argparse
import csv
import hashlib
import json
import re
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from types import SimpleNamespace
from issued import FIELDS,HASHES,fixture,simulate
from native import read,verify,value

def trial(parts,row,cap,divider,assist,clamp):
    s,stop,clock,vz=fixture(parts,row)
    def replace(pattern,new):
        nonlocal s
        s,n=re.subn(pattern,new,s,flags=re.M)
        if n!=1:raise ValueError(pattern)
    if not assist:replace(r'^Rassist clock ss .*\n','')
    replace(r'^Css ss 0 (\S+)$',lambda m:'Css ss 0 '+str(float(m[1])*cap/(1e9*value(parts,'C137'))))
    replace(r'^Rtriphi clock level (\S+)$',lambda m:'Rtriphi clock level '+str(float(m[1])*divider/(value(parts,'R138')/1000)))
    if clamp:
        ref=.792 if float(row['reference_V'])<1.2 else .808
        # At the macro's tracking clamp current, its near-ideal D_D2 adds <1 mV.
        # Use the same 1 kΩ feedback input and 135 mV internal offset.
        # Preserve the external FB terminal current and the separate 10 kΩ SS-reference load.
        replace(r'^Bdis ss 0 .*$',f'''Bdis ss 0 I={{(1-v(enabled))*v(ss)/11+max(0,v(ss)-{ref})/10000}}
Btrack ss fbea I={{max(0,v(ss)-v(fbea)-.135)/2}}
Rinput fbea fb 1k''')
        replace(r'40840704\*\(v\(ref\)-v\(fb\)\)','40840704*(v(ref)-v(fbea))')
    return s,stop,clock,vz

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    for key in ('xml','contract','issued','out'):p.add_argument(key,type=Path)
    p.add_argument('--spice',required=True);p.add_argument('--jobs',type=int,default=5);a=p.parse_args()
    parts=read(a.xml);verify(parts,json.loads(a.contract.read_text()))
    rows={}
    for n,expected in HASHES.items():
        f=a.issued/(n+'.csv');assert hashlib.sha256(f.read_bytes()).hexdigest()==expected
        rows[n]=list(csv.DictReader(f.open()))
    fixtures=[('timing',14),('timing',130),('timing',3),('main',1654),('main',672),('main',2530)]
    options=[(220,30.1,True),(47,30.1,False),(39,24.9,False)]
    a.out.mkdir(exist_ok=True,parents=True)
    def run(args):
        (kind,idx),(cap,div,assist),clamp=args
        src=trial(parts,rows[kind][idx-1],cap,div,assist,clamp);key=hashlib.sha256(src[0].encode()).hexdigest()
        meta=dict(source=kind,row=idx,R137_fitted=assist,C137_nF=cap,R138_kohm=div,macro_clamp=clamp,deck_sha256=key)
        key,result=simulate((key,src),SimpleNamespace(work=a.out,spice=a.spice))
        return {**meta,**dict(zip(['solve',*FIELDS,'passed'],result))}
    with ThreadPoolExecutor(a.jobs) as pool:
        results=list(pool.map(run,[(r,opt,c) for r in fixtures for opt in options for c in (False,True)]))
    with (a.out/'diagnostics.csv').open('w') as h:
        writer=csv.DictWriter(h,fieldnames=list(results[0]),lineterminator='\n');writer.writeheader();writer.writerows(results)
