"""Compare controller shutdown at eight alignments of a 16 V to 6 V step."""
from supervisor import elements
from native import read, value, verify
import json
import argparse
import csv
import gzip
import hashlib
import itertools
import os
from pathlib import Path
import re
import subprocess
from concurrent.futures import ThreadPoolExecutor

SHA='45a489679bc53513f5b6066ca6ea99a08bcaa2127892e5fee68e5cbd478d0287'

def metric(rows,t0):
    # Interpolate threshold crossings. Pair each rising edge with its falling edge.
    pulses=[]
    start=None
    for a,b in zip(rows,rows[1:]):
        x,y=a[5],b[5]
        if (x>=2.4)==(y>=2.4):
            continue
        t=a[0]+(b[0]-a[0])*(2.4-x)/(y-x)
        if y>=2.4:
            start=t
        elif start is not None:
            pulses.append((start,t))
            start=None
    if start is not None or not any(b<t0 for a,b in pulses):
        raise ValueError('incomplete pulse history')
    tail=[(a,b) for a,b in pulses if b>t0]
    return [sum(a>=t0 for a,b in tail),sum(a<t0 for a,b in tail),
            round(max([0.]+[(end-t0)*1e9 for _,end in tail]),2),
            round(max([0.]+[(end-start)*1e9 for start,end in tail]),2),
            round(min(r[11] for r in rows if r[0]>t0+2e-6),4),
            round(min(r[7] for r in rows if r[0]>t0+2e-6),4)]

def run(args):
    raw=args.model.read_bytes()
    if hashlib.sha256(raw).hexdigest()!=SHA:raise ValueError('unexpected TI model')
    src=raw.decode('cp1252')
    old='IF(V(U3_N16802890)>0.5, 7.5,0)'
    new='IF(V(U3_N16802890)>0.5, MAX(0,MIN(7.5,V(VIN_INT)-0.72)),0)'
    if src.count(old)!=1:raise ValueError('VCC source mismatch')
    args.out.mkdir(parents=True,exist_ok=True)
    (args.out/'original.lib').write_bytes(raw)
    (args.out/'bias.lib').write_bytes(src.replace(old,new).encode('cp1252'))
    commands=['set ngbehavior=ps']
    if args.modules:
        for name in ('analog','spice2poly','digital','xtradev','xtraevt','table'):
            module=(args.modules/(name+'.cm')).resolve()
            if not module.is_file():raise ValueError(module)
            commands.append('codemodel '+str(module))
    (args.out/'.spiceinit').write_text('\n'.join(commands)+'\n')
    parts=read(args.xml);verify(parts,json.loads(args.contract.read_text()))
    template=(Path(__file__).parent/'edge-template.cir').read_text()
    template=template.replace('@CER@',str(sum(value(parts,k) for k in ('C127','C128','C149','C150'))))
    for ref in ('R174','R175','C148','R171','R172','R173','R110','R125','R126','R121','R130','L121','R124','C125','C126','C138','R133','R135','R136','R150','C131','R142','C137'):
        template=template.replace('@'+ref+'@',f'{value(parts,ref):.12g}')
    def one(job):
        cap,phase,bias,step=job
        name=f'edge-{cap}-{phase}-{bias}-{step}'
        t0=8+phase*1.17994/8
        network=elements(parts,cap,sense='sense',supply='pull',running=True,line=16)
        deck=template.replace('@SUPERVISOR@',network).replace('12u 6)','25u 6)').replace('n 12u 0','n 25u 0').replace('@SAG@',f'{t0:.8f}').replace('@END@',f'{t0+.01:.8f}')
        deck=deck.replace('@CAP@',str(cap)).replace('@MODEL@','bias.lib' if bias else 'original.lib')
        deck=deck.replace('@OUT@',name+'.txt').replace('@STEP@',str(step)).replace('@TMAX@',str(2.5*step))
        (args.out/(name+'.cir')).write_text(deck)
        try:
            result=subprocess.run([args.spice,'-b',name+'.cir'],cwd=args.out,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,timeout=180)
        except subprocess.TimeoutExpired:
            return [cap,phase,bias,step,t0,'timeout',*['']*6]
        log=result.stdout.decode(errors='replace')
        (args.out/(name+'.log')).write_text(log)
        if result.returncode or 'Data Rows' not in log or re.search(r'aborted|timestep too small|^Error:',log,re.I|re.M):return [cap,phase,bias,step,t0,'incomplete',*['']*6]
        data=(args.out/(name+'.txt')).read_text().splitlines()
        rows=[list(map(float,line.split())) for line in data[1:]]
        if abs(rows[-1][0]-25e-6)>1.01*step*1e-9:return [cap,phase,bias,step,t0,'truncated',*['']*6]
        try:measured=metric(rows,t0*1e-6)
        except ValueError:return [cap,phase,bias,step,t0,'incomplete_pulse_history',*['']*6]
        return [cap,phase,bias,step,t0,'measured',*measured]
    jobs=list(itertools.product(['cold','hot'],range(8),[0,1],[2]))
    jobs+=list(itertools.product(['cold','hot'],range(8),[1],[.5]))
    with ThreadPoolExecutor(args.jobs) as pool:
        records=list(pool.map(one,jobs))
    with (args.out/'edges.csv').open('w') as f:
        w=csv.writer(f,lineterminator='\n');w.writerow('supervisor_profile phase_index dropout_variant sample_ns sag_us solve new_pulses_at_or_after_sag existing_pulse_at_sag last_fall_after_sag_ns longest_intersecting_pulse_ns min_post_VCC_V min_post_BST_minus_SW_V'.split());w.writerows(records)

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('xml',type=Path);p.add_argument('contract',type=Path);p.add_argument('model',type=Path);p.add_argument('out',type=Path)
    p.add_argument('--modules',type=Path);p.add_argument('--spice',default='ngspice');p.add_argument('--jobs',type=int,default=4);run(p.parse_args())
