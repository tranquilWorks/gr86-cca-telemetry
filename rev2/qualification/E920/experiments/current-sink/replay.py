"""Issue 256 U801 pre-cut study. No hardware access, purchasing or station changes."""
import argparse
import csv
from hashlib import sha256
import io
import math
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
sys.dont_write_bytecode=True
import law

HERE=Path(__file__).resolve().parent
# SI times in us, R in ohms. Gain includes offset injection from +5 V.
NF=1+18+18/1580
TH=5*(18/1580)/NF
BASE=(50.,25.,.025,4.40,.08,120.,NF,.20,8.06,300.,.72,.030,.026,.001225,.025,.440,0.)
SETTINGS={
    'off':(0.,(0.,)*len(BASE)),
    'ideal':(.002,(0.,)*len(BASE)),
    'aligned':(TH,(0.,)*len(BASE)),
    '365':(TH,BASE),
    'lead':(TH,BASE[:-1]+(4.70,)),
    '320':(TH,(20.,10.,.025,4.40,.032,180.,*BASE[6:])),
    'early':(.002,(50.,25.,.025,4.40,0.,56.,NF,.20,8.06,480.,.60,.03,.026,.0008,.020,.305,0.)),
    'late':(.004,(40.,18.,.020,4.40,.080,150.,NF,.20,8.06,120.,.86,.05,.03,.0018,.035,.70,0.))}
assert all(len(row)==len(law.IN) for _,row in SETTINGS.values())

def styles(study,k):
    off,p=SETTINGS[k]
    if k in ('off','ideal'):
        original='near' if k=='ideal' else 'off'
        return study.BANK[original]
    return (2,3,NF/.20,off,10.34,.120,.060,.430)

def inputs(study,n):
    data,units=study.groups()
    models={}
    # Preserve the exact signed command including its original ID for the
    # three existing ballast controls. Do not spend a replay on every prior row.
    keys={f's{n}x071':'s510',f'c{n}x003':'lowR',f'c{n}x005':'highR'}
    for tag,kw,item,p,settings,token in study.survey(n,units):
        key,trial=token.split('-')
        if key in keys and trial=='near':
            models[keys[key]]=(tag,kw,item,p,key)
    assert len(models)==3
    # Same high-side controller, overdriven host relief and prescribed
    # expanded local capacitance. Keep the installed C/history independently.
    for tag,kw,item,p in study.t.scenarios(n,units):
        if tag!='V11960' or p['case']!='paired' or p['name'] not in ('loss','near'):continue
        common=p|dict(amp=1.01,ohm=.2065 if n==8 else .20)
        if p['name']=='loss':
            models['installed']=(tag,kw,item,common|dict(rise=.10,current=.18367),f'ad{n}')
        else:
            for rate in (.09,.11):
                name=f'fixture{int(rate*1000)}'
                models[name]=(tag,kw,item,common|dict(rise=rate,switch=8.16,current=.1855067),name+str(n))
    assert len(models)==6
    for scenario,(tag,kw,item,params,key) in models.items():
        for variant in SETTINGS:
            if variant in ('early','late','320') and scenario not in ('lowR','highR'):continue
            token=key+'-'+('near' if variant=='ideal' else variant)
            orig,meta=study.t.command(n,data,tag,kw,item,params,token)
            assert meta['sequence']=='host only' and abs(meta['setpoint_mA']-183.67)<2.
            assert meta['controller'] in ('s510','V11960')
            assert abs(meta['local_uF']+meta['remote_uF'])>50
            for div in ((1,2) if scenario in ('lowR','highR') and variant in ('365','lead') else (1,)):
                d=orig.split(' ')
                dt=float(d[17])
                assert dt==.01
                if div==2:d[17]=str(dt/div)
                tail=' '.join(d[1:])
                header=' '.join(map(str,styles(study,variant)))
                original=d[0]+' '+header+' '+tail
                base=sha256(original.encode()).hexdigest()
                cmd=d[0]+' '+' '.join(map(str,SETTINGS[variant][1]))+' '+header+' '+tail
                row=dict(series=scenario,variant=variant,dt_ns=1000*dt/div,
                        original_cmd=base,driver_cmd=sha256(cmd.encode()).hexdigest(),
                        **meta)
                yield row,cmd

def run(study,n):
    with TemporaryDirectory(prefix='host-sink-') as wd:
        root=Path(wd)
        src=law.code(study,n)
        receipt=sha256(src.encode()).hexdigest()
        (root/'candidate.cpp').write_text(src)
        subprocess.run([os.environ.get('CXX','c++'),'-std=c++17','-O3','-ffp-contract=off',
           '-Wall','-Wextra','-Werror','candidate.cpp','-o','calc'],
           cwd=wd,check=True,timeout=300)
        items=list(inputs(study,n))
        assert len(items)==40
        (root/'in').write_text(''.join(cmd+'\n' for _,cmd in items))
        subprocess.run([root/'calc','in','out'],cwd=wd,check=True,timeout=900)
        with (root/'out').open(newline='') as f:
            rows=list(csv.DictReader(f,fieldnames=study.t.FIELDS+study.MORE+law.OUT))
        assert len(rows)==len(items)
        for (meta,cmd),r in zip(items,rows):
            assert None not in r and r['id']==cmd.split()[0] and r['samples']=='27'
            q={k:float(v) for k,v in r.items() if k!='id'}
            assert all(math.isfinite(x) for x in q.values())
            v=meta['variant']
            extra=1000*max(0.,q['load_peak_A']-.45793*meta['step_fraction'])
            near=1000*min(q['host_min_V']-3.005,3.455-q['host_max_V'],
                         q['card_min_V']-3.005,3.455-q['card_max_V'])
            current=244.-max(q['peak_feed_mA'],-q['trough_mA'])
            gap=50.-q['max_abs_mV']
            assert q['max_abs_mV']>=q['peak_drop_mV']-.00001
            pulse=(q['through_uC']-q['after25_uC']-q['active_uC']-q['early_uC'])
            # Permit startup before the original observer's -25 us bound.
            assert abs(pulse)<.01, pulse
            iq=0 if v in ('off','ideal','aligned') else 1.7 if v=='320' else 5.30
            g=iq+q['drive_peak_mA']+(.0035 if iq else 0.)
            yield dict(id=r['id'],**meta,engine=receipt,**q,
             spare_mA=current,spare_mV=gap,port_mV=near,
             earliest_rail_mV=1e3*(q['host_min_V']-3.11605),extra_load_mA=extra,
             bias_B_peak_mA=g,plus5V_spare_at871181_mA=930.-871.181-g,
             missed_feed=current<0,missed_gap=gap<0,pre10_bad=q['pre10_max_mA']>244 or q['pre10_max_mV']>50,
             socket25_bad=q['feed25_mA']>244 or q['diff25_mV']>50,
             sink430_spare_mA=430.-1.e3*q['sink_A'],status='HOLD')

def encode(rows):
    data=io.StringIO()
    wr=csv.DictWriter(data,list(rows[0]),lineterminator='\n')
    wr.writeheader()
    for r in rows:
        wr.writerow({k:format(x,'.10g') if isinstance(x,float) and abs(x)>1.e-10
                     else ('0' if isinstance(x,float) else x) for k,x in r.items()})
    return data.getvalue().encode()

def load(root):
    sys.path.insert(0,str(root/'experiments/ballast'))
    import study
    assert Path(study.__file__).resolve()==(root/'experiments/ballast/study.py').resolve()
    return study

def main():
    if not __debug__:raise SystemExit('assertions required')
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--root',type=Path,default=HERE.parents[1])
    p.add_argument('--write',action='store_true')
    args=p.parse_args()
    study=load(args.root)
    rows=[]
    for n in (8,17):
        rows.extend(run(study,n))
        print(f'{n} branches done, {len(rows)} total')
    data=encode(rows)
    q=HERE/'pulse-HOLD.csv'
    if args.write:q.write_bytes(data)
    if q.read_bytes()!=data:raise ValueError('changed pulse replay')
if __name__=='__main__':main()
