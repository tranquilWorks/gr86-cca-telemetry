"""Challenge linear tracking ahead of both charged input networks.

No proposed element is populated. Quick verification covers the complete
registry, actuator and routing identity, applicable signed gates and negative
controls. --simulate replays all ngspice inputs, including rejected controls.
"""
import argparse
import csv
import json
import math
from concurrent.futures import ProcessPoolExecutor
from itertools import product
from pathlib import Path
import tempfile

from prereg import E,read,save,digest

# Names and coordinates identify hypotheses rather than assembly options.
FETS={
    'mid':(1.,6.,1.6,.010),
    'fast':(.7,10.,1.,.005),
    'slow':(2.,3.5,2.5,.030),
}
STAGES={
    'native':{},
    'integrator':dict(fet_r=0.,reset='none',r=215,c=.22,k=.18,ci=3.3,dci=4.7),
    'reset':dict(fet_r=0.,reset='active',r=215,c=.22,k=.18,ci=3.3,dci=4.7),
    'diode':dict(fet_r=0.,reset='diode',r=316,c=.22,k=.33,ci=12.),
    'ideal':dict(fet_r=0.,reset='active',r=215,c=.22,k=.33,ci=12.),
    'boot':dict(reset='transistor',r=316,c=.22,k=.33,ci=12.),
    'divider':dict(reset='transistor',r=316,c=.22,k=.33,ci=12.,sense=.24),
    'shunt':dict(reset='transistor',r=316,c=.22,k=.33,ci=12.,sense=.24,zv=4.62),
    'trial':dict(reset='transistor',r=620,c=.10,k=15.8/33.,ci=12.,sense=.12,to_lo=.16,zv=4.62),
}
STAGES['damped']=dict(STAGES['trial'],c=.082,dc=3.3,rd=27.,cd=100.)
# Independent servo and stress controls. Errors are test points, not
# estimates of an installed population or guaranteed manufacturing yield.
CORNERS={
    'nominal':{},
    'slow amp':dict(speed=.5,iso=168),
    'fast amp':dict(speed=1.5,iso=47),
    'small hold':dict(c=.068,dc=1.),
    'large hold':dict(c=.15,dc=2.2),
    'offset a':dict(match=.005,offset=.002),
    'offset b':dict(match=-.005,offset=-.002),
    'reset low':dict(delta=.55,bf=60.),
    'reset high':dict(delta=.65,bf=200.),
    'rail low':dict(zv=4.2,zr=60.,bcap=.047),
    'rail high':dict(zv=5.,zr=160.,bcap=.22),
    'stray':dict(cmcap=2.),
    'drain':dict(fet_r=.03),
    'bias':dict(iq=1.,br=4750.),
    'input pole':dict(cd=68.,rd=12.),
}

def params(stage,fet,corner='nominal'):
    scale,kp,vt,z=FETS[fet]
    base=dict(kp=kp,vto=vt,fs=scale,z=z,rin=33.,dci=33.,dc=1.5,delta=.60)
    return {**base,**STAGES[stage],**CORNERS[corner]}

def pulses():
    def pulse(name,s='trial',f='mid',p='full',rise=20.,top=1500.,low=1500.,h=.05,
              c='nominal',load=.70,remote=120.,stack='hot'):
        return ('pulse',name,s,f,p,rise,top,low,h,c,load,remote,stack)
    for stage in ('native','integrator','reset','diode','ideal','boot','divider','shunt','trial'):
        yield pulse('single',stage,top=20.,low=None,h=.025)
        yield pulse('repeat',stage)
    for fet,profile in product(FETS,('short','full','loss','fast')):
        for rise,top,low in ((20.,20.,50.),(20.,1500.,300.),(20.,8000.,500.),
                             (20.,8000.,3000.),(200.,4000.,250.)):
            yield pulse('repetition',f=fet,p=profile,rise=rise,top=top,low=low,h=.05 if top<=1500 else .20)
    for f,p,c in product(('mid','slow'),('full','loss'),list(CORNERS)[1:]):
        yield pulse('spread',f=f,p=p,c=c)
    for f,p,rise in product(('mid','slow'),('full','loss'),(.1,2.,10.)):
        yield pulse('fast source',f=f,p=p,rise=rise,top=20.,low=50.,h=.005 if rise<1 else .02)
    for p,i,remote in product(('full','loss'),(.30,.70,.75),(47.,120.,470.,1000.)):
        yield pulse('remote',p=p,load=i,remote=remote)
    for stack in ('normal','light','delay'):
        yield pulse('lower drop',stack=stack)
    for p in ('full','loss'):
        for f in FETS:
            yield pulse('fine',f=f,p=p,top=20.,low=50.,h=.005)
            yield pulse('fine',f=f,p=p,top=1500.,low=300.,h=.0125)
    # Earlier working-point and compensation alternatives all use the
    # previous controller-independent thresholds. Report their misses.
    for s,p in product(('integrator','reset','ideal'),('full','loss','short','fast')):
        yield pulse('second edge',s,p=p,low=300.)

def discharge():
    for s,side,edge,late in product(('boot','divider','shunt','trial'),('main','display'),(20.,1000.),(0.,5.)):
        cap,load=(33.,.57) if side=='main' else (121.,.70)
        yield ('cold',side,s,'mid',edge,cap,load,late,.2)
    for side,fet in product(('main','display'),FETS):
        cap,load=(33.,.57) if side=='main' else (121.,.70)
        yield ('cold',side,'trial',fet,20.,cap,load,0.,.05)
    for supply,key in product(('cold','heavy','upper','high'),('ignition','BAT','fast BAT')):
        yield ('key',key,'trial','mid',supply,.50,False)
    for s in ('divider','shunt','trial'):
        yield ('key','ignition',s,'mid','heavy',1.,False)
    for supply in ('heavy','high'):
        yield ('key','fast BAT','trial','slow',supply,.50,True)

def fixed():
    for i,d in enumerate(read('additional-HOLD.csv')):
        if d['method']!='full burden' or float(d['F1_V'])!=12.:
            continue
        yield ('dc','center','trial','mid',i,27.,'nominal')
        hot=[float(d[k])for k in ('stress','eta','load_A')]
        if hot[:2]==[1.65,.8] and .87<hot[2]<.90:
            for c in ('nominal','offset a','offset b','bias','reset high','reset low'):
                for t in (-20.,105.):
                    yield ('dc','spread','trial','slow',i,t,c)

def registry():
    groups=[*pulses(),*discharge(),*fixed()]
    extension=[]
    for item in groups:
        # Same stressing edges, loads, instrument allowances and DC values.
        # Repeat DC only if the resistor network or bias changes.
        if item[2]!='trial' or item[0]=='dc':
            continue
        extension.append((item[0],item[1],'damped',*item[3:]))
    groups+=extension
    assert len(set(groups))==len(groups)
    return groups

def calculate(spec):
    import tracker_model as model
    q,name,stage,fet,*args=spec
    case=params(stage,fet)
    if q=='pulse':
        profile,rise,top,low,step,corner,load,box,stack=args
        sep=0. if low is None else low+2*rise+50.
        case=params(stage,fet,corner)
        with tempfile.TemporaryDirectory() as scratch:
            y=model.test(Path(scratch),case,stage!='native',profile,16.,rise,step,load,box,top,sep,stack)
        z=dict(high_us=top,recovery_us=low if low is not None else -1,corner=corner)
        for k in ('scenario profile rise_us step_us source_interval_us box_uF display_A '
                  'raw_min raw_max initial_V op_VIN_delta_V main_A initial_display_A '
                  'VIN5_min peak_U121 slew_up slew_down EN_ground_V EN_supply_V turned_off '
                  'low_box high_box peak_F101 F101_RMS F1101 rms_1101 peak_both rms_both '
                  'clipped_us FLT_typ_spare_us U1101_W U1101_mJ').split():
            z[k]=y[k]
        margin=min(.79-y['peak_F101'],.59-y['F101_RMS'],.89-y['F1101'],.74-y['rms_1101'],1.79-y['peak_both'])
        z.update(current_spare_A=margin,F1_V_spare=min(y['raw_min']-12.,16.-y['raw_max']),
                 rise_spare=.020-y['slew_up'],fall_spare=.250-y['slew_down'],decision='HOLD')
        if stage!='native':
            cm_rails=[]
            for prefix in ('main_','display_'):
                cm_rails.extend([y[prefix+'CM_hi_V'],y[prefix+'CM_lo_V']])
                for k in ('VCC_min VCC_max CM_hi_V CM_lo_V VGS_V reset_V pass_W pass_A reverse_A '
                          'pass_mJ high_stop_us low_stop_us diff reverse dc').split():
                    z[prefix+k]=y[prefix+k]
            z.update(cm_extra_to_100mV=min(cm_rails)+.1,nodeset_tries=y['nodeset_tries'])
        return [z]
    if q=='cold':
        edge,cap,load,late,micro=args
        return [model.cold(name,case,edge,cap,load,late,micro)]
    if q=='dc':
        i,t,c=args
        d=read('additional-HOLD.csv')[i]
        return [dict(index=i,corner=c,**model.dc_load(d,model.routes(),params(stage,fet,c),t))]
    supply,step,abuse=args
    assert q=='key'
    return model.keyed(supply,name,step,abuse,case)

def worker(pair):
    n,spec=pair
    try:
        rows=calculate(spec)
        common=dict(number=n,group=spec[1],stage=spec[2],fet=spec[3])
        rows=[dict(**common,**r) for r in rows]
        print(n,spec[0],spec[1],spec[2],len(rows),flush=True)
        return rows
    except Exception as exc:
        raise RuntimeError((n,spec)) from exc

def numerical(jobs):
    reg=registry()
    tables={q:[] for q in ('pulse','cold','dc','key')}
    with ProcessPoolExecutor(max_workers=jobs) as pool:
        for row,results in zip(reg,pool.map(worker,enumerate(reg)),strict=True):
            tables[row[0]].extend(results)
    return tables

TABLES={
    'pulse':'tracker-live-HOLD.csv','key':'tracker-key-HOLD.csv',
    'cold':'tracker-cold-HOLD.csv','dc':'tracker-DC-HOLD.csv',
}
# CSV rounding is handled by prereg.save. Verify the serialized rows,
# including the calibrated input-current budgets, a second way.
def formatted(tables,write):
    for q,name in TABLES.items():
        rows=tables[q]
        columns=dict.fromkeys(k for r in rows for k in r)
        data=[]
        for r in rows:
            z={}
            for col in columns:
                v=r.get(col,'')
                if not isinstance(v,(str,int,bool)):
                    v=float(v)
                    assert math.isfinite(v)
                z[col]=v
            data.append(z)
        save(name,data,write)

def stored():
    def entries(name):
        with (E/'checks'/name).open() as f:
            r=list(csv.DictReader(f))
            assert all(None not in x and None not in x.values()for x in r)
            return r
    return {q:entries(name) for q,name in TABLES.items()}

def matches(tables):
    reg=registry()
    assert len(reg)==738
    for q,n in [('pulse',366),('cold',52),('key',64),('dc',288)]:
        rows=tables[q]
        ids=[int(r['number'])for r in rows]
        assert len(rows)==n
        assert ids==[i for i,s in enumerate(reg)if s[0]==q for _ in range(2 if q=='key' else 1)]
        for r,i in zip(rows,ids,strict=True):
            tag,group,stage,fet,*args=reg[i]
            x=lambda k:float(r[k])
            assert tag==q and (r['group'],r['stage'],r['fet'])==(group,stage,fet)
            assert r['decision']=='HOLD'
            if q=='pulse':
                p,rise,top,low,step,c,amps,cap,stack=args
                assert (p,c,stack)==(r['profile'],r['corner'],r['scenario'])
                assert tuple(x(k)for k in ('rise_us','high_us','recovery_us','step_us','display_A','box_uF'))==(
                    rise,top,-1 if low is None else low,step,amps,cap)
                assert x('op_VIN_delta_V')<.001 and 10.<x('initial_V')<12.6
                actual=120.+2*rise+top+(0. if low is None else low+2*rise+50.)
                assert abs(x('source_interval_us')-actual)<1e-5
                margin=min(.80-x('peak_F101'),.60-x('F101_RMS'),.90-x('F1101'),
                           .75-x('rms_1101'),1.80-x('peak_both'))-.010
                assert abs(margin-x('current_spare_A'))<2e-9
                assert abs(min(x('raw_min')-12.,16.-x('raw_max'))-x('F1_V_spare'))<2e-9
                assert abs(x('rise_spare')+x('slew_up')-.020)<2e-9
                assert abs(x('fall_spare')+x('slew_down')-.250)<2e-9
                if stage!='native':
                    assert 1<=x('nodeset_tries')<=9
                    assert abs(x('cm_extra_to_100mV')-.1-min(x(k+'_CM_'+a+'_V')for k,a in product(
                        ('main','display'),('lo','hi'))))<2.e-9
            elif q=='dc':
                d=read('additional-HOLD.csv')[int(r['index'])]
                assert (int(r['index']),x('temp'),r['corner'])==tuple(args)
                assert d['method']=='full burden' and float(d['fixture_A'])==.010 and x('F1_V')==12.
                assert all(abs(x(k)-float(d[l]))<1.e-8 for k,l in [
                    ('eta','eta'),('load_A','load_A'),('duty','peak_duty'),('drop','drop_V'),
                    ('foil','stress'),('ripple','ripple_RMS_A')])
                rms=math.sqrt((1.-x('duty'))*(x('I_A')**2+x('ripple')**2)+.8**2*x('duty'))
                assert abs(rms-x('RMS'))<2.e-9 and abs((.60-rms)*1e3-x('rms_spare_mA'))<2.e-6
                assert abs(x('local_spare_V')-x('local_V')+10.)<2.e-9
            elif q=='key':
                assert (r['supply'],x('step_us'),r['persistent_load'])==(args[0],args[1],str(args[2]))
                assert abs(x('all_F101')+x('peak_spare')-.79)<2.e-9
                assert abs(x('loaded_RMS')+x('loaded_spare')-.59)<2.e-9
                assert x('samples')>64000.
            else:
                assert tuple(x(k)for k in ('rise_us','bank_uF','A','load_ms','step_us'))==tuple(args)
                peak=.79 if r['side']=='main'else .89
                assert abs((peak-x('peak_A'))*1.e3-x('source_spare_mA'))<2.e-6
    a=tables['pulse']
    assert float(a[0]['peak_F101'])>5 and float(a[0]['F1101'])>1.3
    assert float(a[2]['peak_F101'])<.79 and float(a[3]['peak_F101'])>4.8
    assert float(a[5]['peak_F101'])>.86 and float(a[7]['peak_F101'])>1.58
    assert all(float(a[i]['current_spare_A'])>0. for i in (8,9,16,17))
    b=tables['cold']
    assert min(float(r['common_mode_spare_V'])for r in b if r['stage']=='boot')<-5.
    assert min(float(r['common_mode_spare_V'])for r in b if r['stage']=='shunt')<-.2
    assert min(float(r['common_mode_spare_V'])for r in b if r['stage']=='trial')>-.1
    assert any(float(r['current_spare_A'])<0. for r in a if r['group']=='remote')
    assert any(float(r['rms_spare_mA'])<0. for r in tables['dc'] if float(r['load_A'])==.93)

def binding(tables):
    sources=['cad/GR86_Rev1.kicad_pcb','parts.json','checks/native.xml','thermal/additional-HOLD.csv',
             'thermal/loads.py','thermal/supply-HOLD.csv','buck/watch-tvslead-HOLD.csv',
             'design/prereg.py','design/tracker_model.py','design/tracker.py']
    sources.extend('buck/'+s+'.py'for s in (
        'inlet','protection','input_derate','input_display','input_surge','input_clamp',
        'input_check','input_slew','input_protected','input_keyed'))
    return dict(rows={k:len(r)for k,r in tables.items()},simulations=len(registry()),
                trials='input stages excluded from fitted design',
                sha256={n:digest(n)for n in sources+['checks/'+n for n in TABLES.values()]},
                decision='HOLD')

def controls(tables):
    # A positive margin cannot replace an actual refusal. Tolerances,
    # repeated events, startup and the duty debit must survive readback.
    for q,k,v in [('pulse','current_spare_A','1'),('cold','A','.27'),
                  ('key','step_us','0.0005'),('dc','rms_spare_mA','60')]:
        index=0
        edited=[dict(r)for r in tables[q]]
        edited[index][k]=v
        try:
            matches(dict(tables,**{q:edited}))
        except AssertionError:
            continue
        raise AssertionError(('mutation admitted',q,k))

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--simulate',action='store_true')
    parser.add_argument('--jobs',type=int,default=2)
    parser.add_argument('--write',action='store_true')
    args=parser.parse_args()
    if not __debug__ or args.jobs<1 or (args.write and not args.simulate):
        parser.error('require assertions and positive worker count, use --write with --simulate only')
    if args.simulate:
        formatted(numerical(args.jobs),args.write)
    tables=stored()
    matches(tables)
    controls(tables)
    result=binding(tables)
    save('tracker-HOLD.json',result,args.write)
    print('Compared',result['rows'],'signed controls and 4 mutations. Both lots HOLD.')

if __name__=='__main__':
    main()
