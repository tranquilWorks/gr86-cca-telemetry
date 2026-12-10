"""Audit both directions of winding current from completed local-input transient files."""
from wave_header import header
import argparse
import csv
import gzip
import subprocess
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor

scan = """
NR>1 {
    if (NR==2 || $8<low) {low=$8; tl=$1}
    if (NR==2 || $8>high) {high=$8; th=$1}
    if (NR==2 || $2<vmin) {vmin=$2; tv=$1}
    last=$1
}
END {
    if (NR<3 || last<.041999) exit 2
    print low,tl,high,th,vmin,tv
}"""

def run(row, work):
    case = [row[key] for key in ('source_V','floor_V','initial_A','test_A','bank','profile')]
    path = work / '-'.join(case) / 'wave.dat'
    metrics = subprocess.check_output(['awk',scan,str(path)],text=True).split()
    low,_,high,*_ = map(float,metrics)
    return case + metrics + [max(abs(low),abs(high)),int(max(abs(low),abs(high))<3.7)]

def trace(src, dest, centers):
    with src.open() as raw, dest.open('wb') as output, gzip.GzipFile(fileobj=output,mode='wb',mtime=0,filename='') as compressed:
        compressed.write((header(next(raw))).encode())
        for i,line in enumerate(raw):
            t=float(line.split(None,1)[0])
            if i%400==0 or any(abs(t-center)<120e-6 for center in centers):
                compressed.write((','.join(line.split())+'\n').encode())

def main(work,out):
    out.mkdir(exist_ok=True,parents=True)
    with (work/'averaged.csv').open() as f:
        rows=list(csv.DictReader(f))
    with ThreadPoolExecutor(5) as pool:
        values=list(pool.map(lambda r:run(r,work),rows))
    header='source_V floor_V initial_A test_A bank profile winding_min_A min_current_at_s winding_max_A max_current_at_s rail_min_V min_rail_at_s absolute_average_peak_A below_3p7_A'.split()
    with (out/'polarity.csv').open('w') as f:
        w=csv.writer(f,lineterminator='\n');w.writerow(header);w.writerows(values)
    worst=max(values,key=lambda r:r[-2])
    trace(work/'-'.join(worst[:6])/'wave.dat',out/'worst-magnitude.csv.gz',[float(worst[7]),float(worst[9])])
    reverse=min(values,key=lambda r:float(r[6]))
    trace(work/'-'.join(reverse[:6])/'wave.dat',out/'worst-reverse.csv.gz',[float(reverse[7]),float(reverse[11])])

if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    for arg in ['work','out']:parser.add_argument(arg,type=Path)
    args=parser.parse_args();main(args.work,args.out)
