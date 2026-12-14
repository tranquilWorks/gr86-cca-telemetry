"""Reduce a synchronized FA24 scope CSV and check the closed pre-test SD family and recovered recording."""
from card_manifest import inventory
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

CHANNELS='time_s battery_plus_V battery_return_V fuse_in_V fuse_out_V diode_out_V q101_out_V u101_uv_V u101_gate_V u123_sense_V u123_out_V u121_vin_V u121_en_V input_A tp122_V pg_V esp_en_V rail3v3_V load_A'.split()

def require(ok,msg):
    if not ok:raise ValueError(msg)

def check_stimulus(group, spec, expected_battery, check_load):
    # Battery posts are measured relative to board return. load_A is at the 5 V output.
    for key in ('battery','load'):
        tolerance=float(spec[key+'_tolerance'])
        uncertainty=float(spec[key+'_uncertainty'])
        require(math.isfinite(tolerance) and 0 < uncertainty < tolerance, 'Invalid '+key+' measurement budget')
    for r in group:
        battery=r['battery_plus_V']-r['battery_return_V']
        require(abs(battery-expected_battery)+spec['battery_uncertainty'] <= spec['battery_tolerance'],
                'Measured battery outside commanded plateau')
        if check_load and spec['fixture_load_A'] != 'logger' and r['tp122_V'] >= 4.90:
            target=spec['fixture_load_A']
            require(math.isfinite(target) and target>0 and abs(r['load_A']-target)+spec['load_uncertainty'] <=spec['load_tolerance'],
                    'Measured output load outside commanded plateau')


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
    unc3=float(s.get('rail3v3_uncertainty_V',0))
    require(math.isfinite(unc3) and 0<unc3<.3,'Missing or invalid 3V3 expanded uncertainty')
    threshold=float(s['en_decision_V']);require(1.2<=threshold<=1.6,'Invalid EN decision level')
    groups={key:[r for r in rows if a<=r['time_s']<b] for key,a,b in
            (('approach',start,end),('hold',hold,end),('recovery',end-float(s['max_gap_s']),t[-1]+dt),('ready',ready,t[-1]+dt))}
    require(all(len(g)>2 for g in groups.values()),'Missing required window')
    for name, group in [('pre',[r for r in rows if r['time_s']<start]),('hold',groups['hold']),('ready',groups['ready'])]:
        require(len(group)>2,'Missing stimulus plateau')
        check_stimulus(group,s,s[name+'_battery_V'],True)
    def logic(group,key,v):
        x=[r[key]>v for r in group];return x[-1],sum(a!=b for a,b in zip(x,x[1:]))
    on=logic(groups['hold'],'u121_en_V',threshold)[0]
    require(s['hold_state'] in ('on','off','either') and (s['hold_state']=='either' or on==(s['hold_state']=='on')),'Unexpected hold state')
    metrics={}
    for key,v in [('u121_en_V',threshold),('pg_V',1.5),('esp_en_V',1.5)]:
        e={n:logic(g,key,v) for n,g in groups.items()}
        require(e['approach'][1]<=1 and e['hold'][1]==0 and e['hold'][0]==on and e['ready']==(True,0) and e['recovery'][1]==int(not on),'Repeated, missing or unstable transition on '+key)
        metrics[key]=e
    def rail(group,channel='tp122_V'):
        return min(r[channel] for r in group),max(r[channel] for r in group)
    for group in ['ready']+(['hold'] if on else []):
        a,b=rail(groups[group]);require(a-unc>=4.90 and b+unc<=5.10,'Measured rail including uncertainty outside limits')
        # Use the project's downstream operating limits only where the supply is required on.
        a,b=rail(groups[group],'rail3v3_V')
        require(a-unc3>=3.0 and b+unc3<=3.6,'Measured 3V3 outside limits including uncertainty')
    g=groups['hold']
    def med(fn):return statistics.median(fn(r) for r in g)
    volts={name:med(lambda r:r[a]-r[b]) for name,a,b in
           [('positive_harness','battery_plus_V','fuse_in_V'),('F101','fuse_in_V','fuse_out_V'),('D101','fuse_out_V','diode_out_V'),('Q101','diode_out_V','q101_out_V'),('post_Q101','q101_out_V','u121_vin_V')]}
    volts['return']=med(lambda r:-r['battery_return_V'])
    return dict(hold_on=on,edges=metrics,hold_tp122_V=rail(g),ready_tp122_V=rail(groups['ready']),hold_input_A=med(lambda r:r['input_A']),hold_drop_V=volts,
                hold_3v3_V=rail(g,'rail3v3_V'),ready_3v3_V=rail(groups['ready'],'rail3v3_V'),
                hold_battery_V=med(lambda r:r['battery_plus_V']-r['battery_return_V']),max_gap_s=dt)

def file_digest(path):
    with path.open("rb") as data:
        digest = hashlib.sha256()
        for chunk in iter(lambda: data.read(1024 * 1024), b""):
            digest.update(chunk)
        return digest.hexdigest()


def family(path):
    require(re.fullmatch(r"[0-9a-f]{8}\.gr1", path.name, re.I), "Select an eight-hex-digit GR1 family")
    result = {}
    for item in path.parent.iterdir():
        extension = item.suffix.upper()
        if item.stem.upper() == path.stem.upper() and (extension == ".GR1" or re.fullmatch(r"\.[A-F0-9]{3}", extension)):
            require(extension not in result, "Duplicate SD segment")
            result[extension] = file_digest(item)
    return result


def scan(path, expected_source, token):
    # A complete session may span several large segments. Keep only receipt data in memory.
    from tempfile import TemporaryFile
    decoder = [sys.executable, str(Path(__file__).with_name("read_session.py")), "--family", str(path)]
    count = 0
    headers = 0
    marker_count = 0
    marker_stamp = None
    with TemporaryFile(mode="w+") as errors:
        with subprocess.Popen(decoder, stdout=subprocess.PIPE, stderr=errors, text=True) as child:
            try:
                for line in child.stdout:
                    row = json.loads(line)
                    if row["kind"] == "header":
                        headers += 1
                        require((row.get("board_profile"), row.get("harness_contract"), row.get("source_id"))
                                == (6, 2, expected_source[:16]), "Recording build or harness mismatch")
                    else:
                        count += 1
                    if row["kind"] == "can1" and int(str(row["can_id"]), 0) == 0x5a5 and row["data_hex"].lower() == token:
                        marker_count += 1
                        marker_stamp = row["mono_us"]
            finally:
                child.stdout.close()
            result = child.wait()
        if result:
            errors.seek(0)
            raise ValueError(f"Invalid GR1 family {path.name}: {errors.read(2048).strip()}")
    require(headers == 1 and count > 0, "Recording has no prior data samples or header")
    return count, marker_count, marker_stamp


def records(before, after, recovered, settings):
    require(before.parent.resolve() != after.parent.resolve(), "Use a saved pre-test copy and an independent card readback")
    saved = family(before)
    require(before.name.upper() == after.name.upper() and saved == family(after), "Pre-existing SD family changed")
    require(after.resolve() != recovered.resolve(), "Select a different recovered recording")
    token = settings["can_sync_payload"].lower()
    require(re.fullmatch(r"[0-9a-f]{16}", token), "Invalid recovery marker")
    receipt=inventory(before.parent,after.parent,[recovered])
    for path in after.parent.iterdir():
        if path.suffix.upper()=='.GR1' and path not in (after,recovered):
            require(scan(path,settings['source_id'],token)[1]==0,'Recovery marker in other history')
    count, prior_matches, _ = scan(after, settings["source_id"], token)
    require(prior_matches == 0, "Recovery marker already appears in the prior family")
    _, hits, stamp = scan(recovered, settings["source_id"], token)
    require(hits == 1, "Recovery CAN synchronization marker missing or ambiguous")
    scope_stamp = settings["scope_marker_s"]
    require(settings["ready_s"] <= scope_stamp <= settings["capture_end_s"], "Scope marker outside recovered state")
    require(receipt==inventory(before.parent,after.parent,[recovered]),"Changed media during analysis")
    return dict(card_manifest=receipt,prior_verified_data_records=count, prior_family=saved, recovered_family=family(recovered),
                marker_log_us=stamp, marker_scope_s=scope_stamp)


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

