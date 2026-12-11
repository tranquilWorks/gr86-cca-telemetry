"""Compare the native MOSFET-to-winding copper resistance before and after widening it."""
import argparse
import csv
import json
from pathlib import Path
from rail_transfer import solve

def report(geometry,metadata):
    out=[]
    for ref in ('Q121.1','Q121.2','Q121.3','Q122.5'):
        matrix,disconnected=solve(geometry,metadata,'5V_SW',ref)
        matches=[r for r in matrix if r['observation']==r['load']=='L121.1']
        if len(matches)!=1 or disconnected:raise ValueError((ref,disconnected))
        out.append(matches[0])
    return out

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    for name in ('old','new','metadata','out'):p.add_argument(name,type=Path)
    a=p.parse_args();m=json.loads(a.metadata.read_text());rows=[]
    for item in (a.old,a.new):
        rows.extend(dict(layout=item.parent.name,**r) for r in report(json.loads(item.read_text()),m))
    with a.out.open('w') as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0]),lineterminator='\n');w.writeheader();w.writerows(rows)
