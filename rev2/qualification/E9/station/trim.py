"""Steady-state fixture resistor planning only. No instrument access."""
from itertools import product
from pathlib import Path
import csv

def predict(base,fb,top,bottom,branch,shunt):
    upper=top+360
    lower=bottom+14.3
    if branch=='top':
        return base-fb*(top-top*shunt/(top+shunt))/lower
    if branch=='bottom':
        return base+fb*upper*(1/(bottom*shunt/(bottom+shunt)+14.3)-1/lower)
    return base

OPEN=('open',0) # physically open both channels, independent of midpoint trim
def choose(base,target):
    # Passive switched resistor decade. No live switching outside the independent limits.
    return min(((abs(predict(base,.8,4990,1000,k,r)-target),k,r)
               for k,minimum in [('top',120000),('bottom',22000)]
               for r in range(minimum,3000001,1000)),key=lambda x:x[0])[1:]

def evaluate():
    for mv in range(4920,5090):
        base=mv/1000
        lo,hi=[choose(base,target) for target in (4.956,5.088)]
        results=[]
        for fb,u,l,err in product([.792,.808],[4987,4993],[998,1002],[.999,1.001]):
            a,b=[predict(base,fb,u,l,k,r*err) for k,r in (lo,hi)]
            results.append([a,b,(b-a)*.800])
        yield [base,*lo,*hi,min(v[0] for v in results),max(v[1] for v in results),min(v[2] for v in results)]
if __name__=='__main__':
    rows=list(evaluate())
    assert all(lo>=4.945 and hi<=5.10 and span>=.100 for *_,lo,hi,span in rows)
    with (Path(__file__).parent/'trim.csv').open('w',newline='') as f:
        w=csv.writer(f)
        w.writerow('start_V low_branch low_ohm high_branch high_ohm min_V max_V min_raw_span_V'.split())
        w.writerows(rows)
    print('DC planning sweep',len(rows),'baselines, lowest/highest and min raw span',
          min(r[-3] for r in rows),max(r[-2] for r in rows),min(r[-1] for r in rows))
