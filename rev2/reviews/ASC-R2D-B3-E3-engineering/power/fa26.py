"""Check a calibrated FA26 switching capture over the declared regulated and settled windows."""
import argparse
import csv
import hashlib
import json
import math
from pathlib import Path
from limits import checks

def check(ok,msg):
    if not ok:raise ValueError(msg)

def analyze(r,s):
    t=[p['time_s'] for p in r]
    check(len(r)>=10 and all(math.isfinite(v) for p in r for v in p.values()),'Incomplete capture')
    deltas=[b-a for a,b in zip(t,t[1:])]
    check(0<min(deltas) and max(deltas)<=10e-9*(1+1e-7),'Supply uniform or timestamped samples with at most 10 ns gaps')
    for k in ('probe_ids','scope','serial','trigger','case','pcb_sha256'):check(s.get(k),'Missing '+k)
    a,b=s['regulated_s'];x,y=s['settled_ccm_s']
    check(t[0]<=a<=x<y<=b<=t[-1],'Window outside acquisition')
    rail_u,fb_u,amp_u,clock_u=[s[k] for k in ('rail_uncertainty_V','fb_uncertainty_V','current_uncertainty_A','edge_uncertainty_s')]
    check(all(math.isfinite(v) and v>0 for v in (rail_u,fb_u,amp_u,clock_u)),'Missing expanded uncertainty')
    low,high=s['sw_thresholds_V'];check(math.isfinite(low) and math.isfinite(high) and 0<low<high,'Invalid SW thresholds')
    rail=[p['tp122_V'] for p in r if a<=p['time_s']<=b]
    check(len(rail)>2,'Short TP122 window')
    win=[p for p in r if x<=p['time_s']<=y]
    check(len(win)>3 and min(p['inductor_A'] for p in win)>amp_u,'Specified settled window is outside measured CCM')
    rises=[];falls=[];state=None
    for i,p in enumerate(win):
        v=p['sw_V']
        if v>=high and state is not True:
            if state is False:rises.append(i)
            state=True
        elif v<=low and state is not False:
            if state is True:falls.append(i)
            state=False
    check(len(rises)>=4,'Fewer than three complete settled switching periods')
    ripple=[];period=[];ton=[]
    for i,j in zip(rises,rises[1:]):
        f=[k for k in falls if i<k<j]
        check(len(f)==1,'Ambiguous switch pulse')
        period.append(win[j]['time_s']-win[i]['time_s'])
        ton.append(win[f[0]]['time_s']-win[i]['time_s'])
        fb=[p['fb_V'] for p in win[i:j]];ripple.append(max(fb)-min(fb))
    interval_u=2*(clock_u+max(deltas))
    failed=checks(min(rail),max(rail),min(period)*1e9,min(ton)*1e9,max(ton)*1e9,
                  min(ripple)*1000,max(deltas)*1e9,clock_u*1e9,rail_u*1000,fb_u*1000,len(period))
    check(not failed,'FA26 guarded limits failed: '+', '.join('TP122 rail' if k=='rail' else k for k in failed))
    return dict(rail_min_V=min(rail),rail_max_V=max(rail),cycles=len(period),min_ripple_V=min(ripple),
                min_on_s=min(ton),max_on_s=max(ton),max_active_Hz=1/min(period),window_Hz=len(period)/sum(period),
                max_sample_gap_s=max(deltas),period_uncertainty_s=interval_u)
if __name__=='__main__':
    ap=argparse.ArgumentParser(description=__doc__)
    for k in ('settings','trace','output'):ap.add_argument(k,type=Path)
    v=ap.parse_args();s=json.loads(v.settings.read_text())
    with v.trace.open() as f:r=[{k:float(row[k]) for k in ('time_s','tp122_V','sw_V','fb_V','inductor_A')} for row in csv.DictReader(f)]
    v.output.write_text(json.dumps(dict(setup=s,trace_sha256=hashlib.sha256(v.trace.read_bytes()).hexdigest(),result=analyze(r,s)),indent=2)+'\n')

