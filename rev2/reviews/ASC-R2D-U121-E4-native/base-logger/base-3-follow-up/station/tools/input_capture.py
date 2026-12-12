"""Reduce a synchronized FA24 scope CSV and check the closed pre-test SD family and recovered recording."""
import argparse
import csv
import hashlib
import json
import math
from pathlib import Path
import re
import statistics
import subprocess
import sys

CHANNELS='time_s battery_plus_V battery_return_V fuse_in_V fuse_out_V diode_out_V q101_out_V u101_uv_V u101_gate_V u123_sense_V u123_out_V u121_vin_V u121_en_V input_A tp122_V pg_V esp_en_V rail3v3_V'.split()

def require(ok,msg):
    if not ok:raise ValueError(msg)

def reduce_trace(rows,s):
    for key in ('serial','scope','probes','temperature_C','load','approach','capture_id','pcb_sha256'):
        require(str(s.get(key,'' )).strip(),f'Missing capture metadata {key}')
    require(re.fullmatch(r'[a-f0-9]{64}',s['pcb_sha256']),'Invalid PCB digest')
    require(s['approach'] in ('falling','rising'),'Invalid approach')
    require(len(rows)>2 and all(all(math.isfinite(r[k]) for k in CHANNELS) for r in rows),'Missing or nonfinite synchronized channel')
    start,hold,end,ready=[float(s[k]) for k in ('approach_s','hold_s','restore_s','ready_s')]
    t=[r['time_s'] for r in rows]; dt=max(b-a for a,b in zip(t,t[1:]))
    require(t[0]<start<=hold<end<ready<t[-1] and all(b>a for a,b in zip(t,t[1:])),'Incomplete capture or time ordering')
    require(0<dt<=float(s['max_gap_s'])*(1+1e-8) and end-hold>=.030 and t[-1]-ready>=.010,'Sample gap or dwell outside capture plan')
    unc=float(s['rail_uncertainty_V']);require(0<unc<.1,'Invalid 5 V expanded uncertainty')
    threshold=float(s['en_decision_V']);require(1.2<=threshold<=1.6,'Invalid EN decision level')
    groups={key:[r for r in rows if a<=r['time_s']<b] for key,a,b in
            (('approach',start,end),('hold',hold,end),('recovery',end-float(s['max_gap_s']),t[-1]+dt),('ready',ready,t[-1]+dt))}
    require(all(len(g)>2 for g in groups.values()),'Missing required window')
    def logic(group,key,v):
        x=[r[key]>v for r in group];return x[-1],sum(a!=b for a,b in zip(x,x[1:]))
    on=logic(groups['hold'],'u121_en_V',threshold)[0]
    require(s['hold_state'] in ('on','off','either') and (s['hold_state']=='either' or on==(s['hold_state']=='on')),'Unexpected hold state')
    metrics={}
    for key,v in [('u121_en_V',threshold),('pg_V',1.5),('esp_en_V',1.5)]:
        e={n:logic(g,key,v) for n,g in groups.items()}
        require(e['approach'][1]<=1 and e['hold'][1]==0 and e['hold'][0]==on and e['ready']==(True,0) and e['recovery'][1]==int(not on),'Repeated, missing or unstable transition on '+key)
        metrics[key]=e
    def rail(group):
        return min(r['tp122_V'] for r in group),max(r['tp122_V'] for r in group)
    for group in ['ready']+(['hold'] if on else []):
        a,b=rail(groups[group]);require(a-unc>=4.90 and b+unc<=5.10,'Measured rail including uncertainty outside limits')
    g=groups['hold']
    def med(fn):return statistics.median(fn(r) for r in g)
    volts={name:med(lambda r:r[a]-r[b]) for name,a,b in
           [('positive_harness','battery_plus_V','fuse_in_V'),('F101','fuse_in_V','fuse_out_V'),('D101','fuse_out_V','diode_out_V'),('Q101','diode_out_V','q101_out_V'),('post_Q101','q101_out_V','u121_vin_V')]}
    volts['return']=med(lambda r:-r['battery_return_V'])
    return dict(hold_on=on,edges=metrics,hold_tp122_V=rail(g),ready_tp122_V=rail(groups['ready']),hold_input_A=med(lambda r:r['input_A']),hold_drop_V=volts,
                hold_battery_V=med(lambda r:r['battery_plus_V']-r['battery_return_V']),max_gap_s=dt)

def family(path):
    require(path.suffix.upper()=='.GR1','Select first GR1 segment')
    return {x.suffix.upper():hashlib.sha256(x.read_bytes()).hexdigest() for x in path.parent.iterdir() if x.stem.upper()==path.stem.upper() and (x.suffix.upper()=='.GR1' or re.fullmatch(r'\.[a-fA-F0-9]{3}',x.suffix))}

def decode(path):
    p=subprocess.run([sys.executable,str(Path(__file__).with_name('read_session.py')),'--family',str(path)],capture_output=True,text=True,check=True)
    return [json.loads(line) for line in p.stdout.splitlines()]

def records(before,after,recovered,s):
    require(before.resolve()!=after.resolve() and before.parent.resolve()!=after.parent.resolve(),'Use a retained pre-test copy and an independent card readback')
    require(before.name.upper()==after.name.upper() and family(before)==family(after),'Pre-existing SD family changed')
    prior=decode(after);current=decode(recovered)
    require(prior and current and after.resolve()!=recovered.resolve(),'Select a different recovered recording')
    header=next((r for r in current if r['kind']=='header'),{})
    require((header.get('board_profile'),header.get('harness_contract'),header.get('source_id'))==(6,2,s['source_id'][:16]),'Recovery build or harness mismatch')
    token=s['can_sync_payload'].lower()
    require(re.fullmatch(r'[0-9a-f]{16}',token),'Invalid recovery marker')
    match=[r for r in current if r['kind']=='can1' and int(str(r['can_id']),0)==0x5a5 and r['data_hex'].lower()==token]
    require(len(match)==1,'Recovery CAN synchronization marker missing or ambiguous')
    require(s['ready_s']<=s['scope_marker_s']<=s['capture_end_s'],'Scope marker outside recovered state')
    return dict(prior_verified_records=len(prior),prior_family=family(after),recovered_family=family(recovered),marker_log_us=match[0]['mono_us'],marker_scope_s=s['scope_marker_s'])

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    for k in ('spec','trace','prior_saved','prior_on_card','recovered','output'):p.add_argument(k,type=Path)
    a=p.parse_args()
    spec=json.loads(a.spec.read_text())
    with a.trace.open() as f:rows=[{k:float(r[k]) for k in CHANNELS} for r in csv.DictReader(f)]
    spec['capture_end_s']=rows[-1]['time_s'];out=reduce_trace(rows,spec)
    out['sd']=records(a.prior_saved,a.prior_on_card,a.recovered,spec)
    out['inputs_sha256']={k:hashlib.sha256(getattr(a,k).read_bytes()).hexdigest() for k in ('trace','spec')}
    a.output.write_text(json.dumps(dict(spec=spec,measurements=out),indent=2)+'\n')

