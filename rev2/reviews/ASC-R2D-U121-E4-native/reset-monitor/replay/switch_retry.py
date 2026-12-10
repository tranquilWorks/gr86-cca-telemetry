"""Retry gate fixtures with explicit device capacitances, gate resistance and an intact controller subcircuit."""
import argparse
import csv
import gzip
import hashlib
import json
import re
import subprocess
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from edge import metric
from issued_switch import measure

def physical(s):
    # BUK9M60-100L datasheet, 25 V bias, Figure 15 and Table 6. Constant-C sensitivity.
    # Ciss=Cgs+Cgd, Coss=Cds+Cgd. Preserve the original row's on resistance.
    pattern=r'(?mi)^(?:Supper|Shi) vin sw ho sw (\w+)$'
    s,n=re.subn(pattern,r'Supper vin sw gh sw \1',s);assert n==1
    s,n=re.subn(r'(?mi)^(?:Slower|Slo) sw ls lo ls (\w+)$',r'Slower sw ls gl ls \1',s);assert n==1
    s,n=re.subn(r'(?mi)^C(?:gh|gatehigh) ho sw 1n$',"""Rgh ho gh 1.7
Cgh gh sw 707p
Cgdhi gh vin 24p
Cdshi vin sw 181p""",s);assert n==1
    s,n=re.subn(r'(?mi)^C(?:gl|gatelow) lo ls 1n$',"""Rgl lo gl 1.7
Cgl gl ls 707p
Cgdlo gl sw 24p
Cdslo sw ls 181p""",s);assert n==1
    return s

def stats(data, half_drive=False):
    rows=[r for r in data if 16e-6<=r[0]<=24.0001e-6]
    rises=[];falls=[]
    for a,b in zip(rows,rows[1:]):
        a_level=a[5]-(a[7]/2 if half_drive else 2.4)
        b_level=b[5]-(b[7]/2 if half_drive else 2.4)
        if (a_level<0)==(b_level<0):continue
        x=a[0]+(b[0]-a[0])*(-a_level)/(b_level-a_level)
        (rises if b_level>a_level else falls).append(x)
    period=[b-a for a,b in zip(rises,rises[1:])]
    def intervals(a,b):return [min(t-x for t in b if t>x)*1e9 for x in a if b and x<b[-1]]
    hi=intervals(rises,falls);lo=intervals(falls,rises)
    if not(period and hi and lo):return {'solve':'no_periodic_sequence','starts':len(rises)}
    return {'solve':'measured','starts':len(rises),'frequency_Hz':(len(rises)-1)/(rises[-1]-rises[0]),'shortest_period_ns':min(period)*1e9,'shortest_high_ns':min(hi),'longest_high_ns':max(hi),'shortest_low_ns':min(lo),'min_rail_V':min(r[2] for r in rows),'max_rail_V':max(r[2] for r in rows),'min_bootstrap_V':min(r[7] for r in rows)}

def run(job,a):
    name,src,kind,sag=job;d=a.out/name;d.mkdir(exist_ok=True,parents=True)
    s=src.read_text();inc=re.search(r'(?mi)^\.include (.+)$',s)
    lib=src.parent/inc[1].strip();raw=lib.read_bytes()
    (d/'controller.lib').write_bytes(raw);(d/'.spiceinit').write_bytes((src.parent/'.spiceinit').read_bytes())
    s=physical(s.replace(inc[0],'.include controller.lib'))
    s=re.sub(r'(?mi)^\.options .*',f'.options method={a.method} maxord=2 reltol=.002 abstol=1n gmin=1e-9 itl4=300',s)
    # Stream accepted solver points only. ngspice linearize can extend an aborted vector to its requested end.
    s=re.sub(r'(?mi)^linearize\s*$', '', s)
    s=re.sub(r'(?mi)^(wrdata) \S+',r'\1 measured.dat',s)
    deck=d/'retry.cir';deck.write_text(s)
    out=dict(case=name,fixture=kind,deck_sha256=hashlib.sha256(s.encode()).hexdigest(),library_sha256=hashlib.sha256(raw).hexdigest())
    with (d/'run.log').open('wb') as f:
        try:rc=subprocess.run([a.spice,'-b','retry.cir'],cwd=d,stdout=f,stderr=subprocess.STDOUT,timeout=a.timeout).returncode
        except subprocess.TimeoutExpired:rc=None
    log=(d/'run.log').read_bytes();trace=d/'measured.dat'
    out['solve']='timeout' if rc is None else 'incomplete'
    reported=re.findall(rb'Reference value\s*:\s*([\d.eE+\-]+)',log)
    if reported:out['last_progress_s']=float(reported[-1])
    if rc==0 and trace.is_file() and not re.search(rb'aborted|timestep too small|^Error:',log,re.M|re.I):
        if kind=='issued':
            try:out.update(measure(trace,d/'regulated.csv.gz'));out['solve']='measured'
            except ValueError:out['solve']='truncated'
        else:
            with trace.open() as h:
                header=next(h);rows=[list(map(float,line.split())) for line in h]
            stop=25e-6 if kind=='edge' else 24e-6
            if rows and rows[-1][0]>=stop-2e-9:
                if kind=='pulse':
                    out.update(stats(rows));out.update({'half_drive_'+k:v for k,v in stats(rows,True).items() if k not in ('min_rail_V','max_rail_V','min_bootstrap_V')})
                else:
                    try:
                        vals=metric(rows,sag)
                        out.update(zip('new_pulses overlapping last_fall_ns max_width_ns min_VCC min_bootstrap'.split(),vals));out['solve']='measured'
                    except ValueError:out['solve']='incomplete_pulse_history'
    (d/'metrics.json').write_text(json.dumps(out,indent=2)+'\n')
    return out
if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('kind',choices=['pulse','edge','issued']);p.add_argument('source',type=Path);p.add_argument('out',type=Path);p.add_argument('--rows',nargs='+',type=int);p.add_argument('--all',action='store_true');p.add_argument('--timeout',type=int,default=120);p.add_argument('--jobs',type=int,default=4);p.add_argument('--spice',default='ngspice');p.add_argument('--method',choices=['trap','gear'],default='trap');a=p.parse_args()
    if a.kind=='pulse':
        rr=list(csv.DictReader((a.source/'clock.csv').open()))
        cases=[(r['source_row'],a.source/r['source_row']/'pulse.cir','pulse',None) for r in rr if int(r['source_row']) in a.rows] if a.rows else [(r['source_row'],a.source/r['source_row']/'pulse.cir','pulse',None) for r in rr if a.all or r['result']!='measured']
    elif a.kind=='edge':
        cases=[(f.stem,f,'edge',(8+int(f.stem.split('-')[2])*1.17994/8)*1e-6) for f in sorted(a.source.glob('edge-*.cir' if a.all else 'edge-*-1-2.cir'))]
    else:cases=[(str(v),a.source.parent/(a.source.name+'-'+str(v))/'issued.cir','issued',None) for v in a.rows]
    with ThreadPoolExecutor(a.jobs) as pool:rs=list(pool.map(lambda c:run(c,a),cases))
    with (a.out/'summary.csv').open('w') as f:
        w=csv.DictWriter(f,fieldnames=list(dict.fromkeys(k for r in rs for k in r)),lineterminator='\n');w.writeheader();w.writerows(rs)
