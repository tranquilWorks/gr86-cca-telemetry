"""Repeat limiting issued voltage rows at an alternate FET pair's hot on-resistance."""
import argparse
import csv
import re
from pathlib import Path
from issued import FIELDS, simulate

def replay(args):
    rows=list(csv.DictReader((args.source/'issued.csv').open()))
    keys={('timing','14'),('main','3723'),('main','2494')}
    selected=[row for row in rows if (row['source'],row['source_row']) in keys]
    assert len(selected)==len(keys)
    results=[]
    for row in selected:
        name=row['source']+'-'+row['source_row']
        source=(args.source/row['deck_sha256']/'board.cir').read_text()
        orig=float(re.search(r'^Rloss drive sw (\S+)',source,re.M)[1])
        stop=float(re.search(r'^\.tran \S+ (\S+)',source,re.M)[1])
        clock=next(float(rate) for rate in ('847500','904000','830500') if rate in source)
        for resistance in sorted({orig,.340}):
            src=re.sub(r'^Rloss drive sw \S+','Rloss drive sw '+str(resistance),source,flags=re.M)
            _,metrics=simulate((name+'-'+str(resistance),(src,stop,clock,2.5)),args)
            results.append([name,resistance,*metrics])
    with (args.work/'comparison.csv').open('w') as handle:
        w=csv.writer(handle,lineterminator='\n');w.writerow(['case','aggregate_FET_R_ohm','solve',*FIELDS,'averaged_screen']);w.writerows(results)

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    for name in ('source','work'):p.add_argument(name,type=Path)
    p.add_argument('--spice',default='ngspice')
    replay(p.parse_args())
