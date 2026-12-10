"""Measure gates and FB ripple after releasing the precharged vendor fixture into closed loop."""
import argparse
import csv
import gzip
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import re
import shutil
import subprocess


def closed_circuit(warm,sample_ns,duration,max_ns):
    circuit = warm.split('.save')[0]
    circuit = circuit.replace('2n 100u 0 4n', f'{sample_ns:g}n {duration}u 0 {max_ns:g}n')
    circuit += """.save v(vin) v(rail) v(ho) v(sw) v(lo) v(ls) v(fb) v(comp) v(ss) v(pg) v(bst) i(Lcoil)
.control
set wr_singlescale
set wr_vecnames
run
linearize
wrdata closed.dat v(vin) v(rail) v(ho,sw) v(lo,ls) v(fb) v(comp) v(ss) v(pg) v(bst,sw) i(Lcoil)
quit
.endc
.end
"""
    return circuit

def trial(line, args):
    src = args.warm / str(line)
    dest = args.out / str(line)
    dest.mkdir(parents=True, exist_ok=True)
    for name in ('.spiceinit', 'vendor.lib'):
        shutil.copyfile(src / name, dest / name)
    circuit=closed_circuit((src/'warm.cir').read_text(),args.sample_ns,args.duration,args.max_ns)
    (dest/'closed.cir').write_text(circuit)
    try:
        r=subprocess.run([args.spice, '-b', 'closed.cir'], cwd=dest, capture_output=True, timeout=args.timeout)
    except subprocess.TimeoutExpired:
        return [line,'timeout']
    log=r.stdout+r.stderr
    (dest/'run.log').write_bytes(log)
    if r.returncode or re.search(rb'aborted|^Error:|timestep too small',log,re.I|re.M):
        return [line,'incomplete']
    with (dest/'closed.dat').open() as f:
        next(f)
        data=[list(map(float,row.split())) for row in f if float(row.split(None,1)[0])>=(args.duration-args.window)*1e-6]
    if not data or data[-1][0]<(args.duration-.01)*1e-6:
        return [line,'truncated']
    up=[];down=[]
    for a,b in zip(data,data[1:]):
        if (a[3]>=2.4)!=(b[3]>=2.4):
            t=a[0]+(b[0]-a[0])*(2.4-a[3])/(b[3]-a[3])
            (up if b[3]>=2.4 else down).append(t)
    high=[next((f-r for f in down if f>r),None) for r in up]
    low=[next((r-f for r in up if r>f),None) for f in down]
    periods=[b-a for a,b in zip(up,up[1:])]
    window=data[-int(8000/args.sample_ns)-1:]
    header='time_s local_V rail_V HO_minus_SW_V LO_minus_LS_V FB_V COMP_V SS_V PG_V BST_minus_SW_V winding_A'
    raw=(header.replace(' ',',')+'\n'+''.join(','.join(f'{v:.9g}' for v in row)+'\n' for row in window)).encode()
    (args.out/f'closed-{line}V.csv.gz').write_bytes(gzip.compress(raw,mtime=0))
    if not periods:return [line,'no_periodic_sequence',len(up)]
    return [line,'measured',len(up),(len(up)-1)/(up[-1]-up[0]),min(periods)*1e9,min(x for x in high if x)*1e9,max(x for x in high if x)*1e9,min(x for x in low if x)*1e9,min(x[2] for x in data),max(x[2] for x in data),1000*(max(x[5] for x in data)-min(x[5] for x in data)),min(x[9] for x in data),min(x[10] for x in data),max(x[10] for x in data)]


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('warm',type=Path);p.add_argument('out',type=Path)
    p.add_argument('--spice',default='ngspice');p.add_argument('--sample-ns',type=float,default=2);p.add_argument('--max-ns',type=float,default=4);p.add_argument('--duration',type=int,default=200)
    p.add_argument('--timeout',type=int,default=600);p.add_argument('--window',type=int,default=24)
    args=p.parse_args()
    with ThreadPoolExecutor(2) as pool:
        rows=list(pool.map(lambda line:trial(line,args),[8,16]))
    fields='source_V solve rising_edges measured_Hz shortest_period_ns shortest_high_ns longest_high_ns shortest_low_ns rail_min_V rail_max_V FB_window_mVpp min_bootstrap_V winding_min_A winding_max_A'.split()
    with (args.out/'closed-clock.csv').open('w') as f:
        writer=csv.writer(f,lineterminator='\n');writer.writerow(fields)
        writer.writerows(row+['']*(len(fields)-len(row)) for row in rows)
