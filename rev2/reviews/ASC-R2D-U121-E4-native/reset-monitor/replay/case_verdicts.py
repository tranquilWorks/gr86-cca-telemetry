"""Independently check every issued result and distinguish numerical failures from rejected controls."""
import argparse,csv,json
from collections import defaultdict
from pathlib import Path
from issued import FIELDS

def verdict(r):
    m={k:float(r[k]) for k in FIELDS}
    return (m['startup_peak_V']<=5.1 and m['reg_min_V']>=4.9 and m['reg_max_V']<=5.1 and m['whole_peak_V']<=5.1
        and max(abs(m['winding_min_A']),abs(m['winding_max_A']))<3.7 and m['min_shunt_mA']>=.120 and
        m['starts']==1 and m['stops']==0 and m['limited_clock_equivalents']<128)

def run(a):
    with a.issued.open() as f:rows=list(csv.DictReader(f))
    retry=defaultdict(list)
    if a.retries:
        with a.retries.open() as f:
            for r in csv.DictReader(f):retry[(r['source'],r['source_row'],r['bank'])].append(r)
    a.out.mkdir(exist_ok=True,parents=True);summary=defaultdict(int);output=[];positives=[]
    seen=set()
    for r in rows:
        k=(r['source'],r['source_row'],r['bank'])
        if k[:2] in seen:raise ValueError('duplicate suite row')
        seen.add(k[:2]);control=k[2]=='hard_connected';label='control' if control else 'positive'
        if r['solve']=='complete':
            measurements=[r];method='issued'
            if int(verdict(r))!=int(r['averaged_screen']):raise ValueError(k)
        else:
            measurements=[x for x in retry[k] if x['solve']=='complete']
            method=' + '.join(sorted({x['variant'] for x in measurements}))
            if len({x['variant'] for x in measurements})<2:measurements=[]
        state=('unresolved' if not measurements else 'as_expected' if all(verdict(x)!=control for x in measurements) else 'failed')
        summary[label+'_'+state]+=1
        if not control and state=='as_expected':positives.extend(measurements)
        output.append([*k,r['deck_sha256'],r['solve'],method,state])
    if {k[0] for k in seen}!={'main','timing'} or len(rows)!=4784:raise ValueError('wrong matrix size')
    if sum(x[2]=='hard_connected' for x in output)!=16:raise ValueError('wrong control count')
    with (a.out/'verdicts.csv').open('w') as f:
        w=csv.writer(f,lineterminator='\n');w.writerow(['suite','row','bank','deck_sha256','original_solve','accepted_integrator','expected_outcome_check']);w.writerows(output)
    if positives:
        for field,fn in [('reg_min_V',min),('whole_peak_V',max),('winding_min_A',min),('winding_max_A',max),('min_shunt_mA',min),('limited_clock_equivalents',max)]:
            r=fn(positives,key=lambda x:float(x[field]));summary[field]=[float(r[field]),r['source'],int(r['source_row'])]
    (a.out/'summary.json').write_text(json.dumps(summary,indent=2)+'\n');print(dict(summary))
if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('issued',type=Path);p.add_argument('out',type=Path);p.add_argument('--retries',type=Path);run(p.parse_args())
