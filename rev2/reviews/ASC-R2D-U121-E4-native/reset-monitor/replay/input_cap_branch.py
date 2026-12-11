"""Identify the private controller-to-C129 branch without removing the rest of the input rail."""
import argparse,json
from pathlib import Path
if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('geometry',type=Path);p.add_argument('output',type=Path);a=p.parse_args()
    d=json.load(a.geometry.open());n='5V_VIN_BLOCKED';remaining=[m for m in d['metal'] if m[0]==n and m[2]=='line' and 3 in m[1]]
    start=[54.44,27.03];curr=[55.1,26.3];end=[60.7,39.675];branch=[]
    eligible=lambda m:abs(m[3]-.15)<1e-6
    first,=[m for m in remaining if start in m[4] and curr in m[4] and eligible(m)]
    branch.append(first);remaining.remove(first)
    while curr!=end:
        segment,=[m for m in remaining if curr in m[4]]
        if not eligible(segment):raise ValueError('width changes before capacitor')
        if any(m[0]==n and m[2]=='via' and curr in m[4] for m in d['metal']):raise ValueError('intermediate via')
        branch.append(segment);remaining.remove(segment);curr=next(q for q in segment[4] if q!=curr)
    a.output.write_text(json.dumps(dict(cuts=[[n,'line',m[-1]] for m in branch],routed=[]),indent=2)+'\n')
