"""Keep raw gate samples around the limiting edges and a decimated trace of the remaining window."""
import argparse,csv,gzip
from pathlib import Path


def store(source,dest,start,end):
    with source.open() as f,dest.open('wb') as out,gzip.GzipFile(fileobj=out,mode='wb',filename='',mtime=0) as compressed:
        compressed.write((','.join(next(f).split())+'\n').encode())
        for i,line in enumerate(f):
            fields=line.split();time=float(fields[0])
            if start<=time<=end or i%80==0:
                compressed.write((','.join(fields)+'\n').encode())


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('folder',type=Path);p.add_argument('out',type=Path);p.add_argument('--loss',action='store_true');a=p.parse_args()
    a.out.mkdir(exist_ok=True,parents=True)
    if a.loss:
        rows=[r for r in csv.DictReader((a.folder/'clock-loss.csv').open()) if r['solve']=='measured' and r['window']=='both_transitions']
        for num in sorted({r['issued_row'] for r in rows}):
            r=min((r for r in rows if r['issued_row']==num),key=lambda x:float(x['shortest_period_ns']))
            name='-'.join(r[f] for f in ('issued_row','held_logic','phase_index'))
            store(a.folder/name/'pulse.dat',a.out/(name+'.csv.gz'),10e-6,29e-6)
    else:
        rows=[r for r in csv.DictReader((a.folder/'clock.csv').open()) if r['result']=='measured']
        chosen=set()
        for field,stat in [('measured_Hz',max),('shortest_period_ns',min),('shortest_high_ns',min),('longest_high_ns',max),('shortest_low_ns',min),('rail_min_V',min),('rail_max_V',max),('min_bootstrap_V',min)]:
            if rows:chosen.add(stat(rows,key=lambda x:float(x[field]))['source_row'])
        for num in sorted(chosen,key=int):
            store(a.folder/num/'pulse.dat',a.out/('row-'+num+'.csv.gz'),16e-6,24e-6)
