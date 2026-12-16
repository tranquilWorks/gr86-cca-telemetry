"""From E9 run PYTHONPATH=bench/first-article python3 /path/to/display.py."""
import loaded_test as demo
import json, hashlib
from rs485 import receiver_evidence
from inspect_run import display_acceptance
import inspect
def run(late):
    demo.PROGRAM=original.replace('late=300,service=80',f'late={late},service=80')
    case=demo.capture()
    for r in case['analyzer']:
        if r['direction']=='logger':r['late_us']=late
    bus=[{k:r[k] for k in ('t_us','start_us','direction','byte_count','frame_hex')} for r in case['analyzer']]
    visible=[bus,case['bus_turns'],case['presentation']]
    proof=hashlib.sha256(json.dumps(visible,sort_keys=True).encode()).hexdigest()
    case={k:[{key:str(v) for key,v in r.items()} for r in rows] for k,rows in case.items()}
    meta=dict(window_us=[1000000,61000000],time_error_us=4,bus_edge_error_us=4,display_epoch_us=0,concurrent_load=True)
    metrics=dict(rs485_min_guard_us=312)
    display_acceptance(case['display_wire'], case['presentation'],metrics,meta,derive=True)
    evidence=receiver_evidence(case['display_wire'],case['presentation'],case['receiver'],case['bus_turns'],case['analyzer'],meta,metrics)
    print('PASS',len(bus),'wire packets, same public trace SHA',proof,'first age_us',case['receiver'][0]['age_us'])
    return proof,case
original=demo.PROGRAM
a,x=run(300)
b,y=run(400)
assert a==b
assert all(int(l['age_us'])+100==int(r['age_us']) for l,r in zip(x['receiver'],y['receiver']))
print('Differing ages',len(x['receiver']))
