"""Read-only verification of the early sensor pulse experiment."""
import argparse
from collections import Counter
import csv
from hashlib import sha256
import math
import os
from pathlib import Path
from tempfile import TemporaryDirectory

HERE = Path(__file__).resolve().parent
TAGS = dict(nominal=1,refined=2,lower=2,high=2,upper=9,trap=8)
OUTPUTS = ['profile-HOLD.csv','coupled-HOLD.csv','substep-HOLD.csv']
BUCK = ('collapse comparison extracted inlet input_board input_check input_coupled input_edges '
        'input_ft input_gpsrc input_iso input_launch input_lineage input_network input_oil '
        'input_pair input_samples input_socket input_stroke input_sync input_tps input_watch '
        'installed loop physical probe protection rebuild recorder run_filter sensor_line '
        'terminal_ac vin_route y_route').split()
ISSUED = ('cad/GR86_Rev1.kicad_pcb checks/native.xml parts.json thermal/geometry-HOLD.csv '
          'thermal/artwork.py thermal/common.py design/foil.py buck/input_response.hpp '
          'buck/switched.cpp buck/stimuli.csv buck/sensor-line-matrix-HOLD.csv').split()
ISSUED += ['firmware-source/firmware/rev1/cca_telemetry/src/recording/'+name
           for name in ['recorder.cpp','media_gate.h']]
ISSUED += ['buck/pwm'+width+'-'+key+'-HOLD.csv' for width in ('','80')
           for key in ('native','returns','terminals')]
ISSUED += ['buck/'+name+'.py'for name in BUCK]
SEGMENTS = {f'../sensor/{name}-{i+1:03d}.csv.xz'for name,n in TAGS.items()for i in range(n)}
LOCAL = {'verify.py','simulate.py','profiles.py','traces.py','pulse.hpp'}
FILES = LOCAL|set(OUTPUTS)|SEGMENTS|{'../../'+name for name in ISSUED}
LABELS={'panel','source','mode'}


def require(test,msg):
    if not test:
        raise ValueError(msg)


def digest(path):
    with path.open('rb')as f:
        return sha256(f.read()).hexdigest()


def check_pins():
    table={}
    for row in (HERE/'inputs-outputs.sha256').read_text().splitlines():
        h,key=row.split('  ')
        require(key in FILES and key not in table and digest(HERE/key)==h,key)
        table[key]=h
    require(set(table)==FILES,'missing input')
    actual={'../sensor/'+p.name for name in TAGS
            for p in (HERE.parent/'sensor').glob(name+'-*.csv.xz')}
    require(actual==SEGMENTS,'profile coverage')


def fmt(x):
    if isinstance(x,str):
        return x
    require(math.isfinite(float(x)),'nonfinite output')
    return format(float(x),'.13g')


def emit(path,rows):
    with path.open('w',newline='')as f:
        fields=list(rows[0])
        out=csv.DictWriter(f,fieldnames=fields,lineterminator='\n')
        out.writeheader()
        for r in rows:
            require(list(r)==fields,'columns')
            out.writerow({k:fmt(v)for k,v in r.items()})


def read(path):
    out=[]
    with path.open(newline='')as f:
        for r in csv.DictReader(f):
            require(None not in r and all(r.values()),'record format')
            row={k:(v if k in LABELS else float(v))for k,v in r.items()}
            require(all(math.isfinite(v) for k,v in row.items() if k not in LABELS),'finite')
            out.append(row)
    return out


def source_rows(rows):
    require(len(rows)==6 and [r['source']for r in rows]==list(TAGS),'profile order')
    for r in rows:
        tag=r['source']
        require(r['stop_us']==(580 if tag=='trap'else 110),'profile interval')
        require(r['exported']>r['used']>70000 if tag=='upper' else r['used']==r['exported'],
                'source truncation')
        require((r['exported_min_A']<-1000 and r['exported_L1_max']>200) if tag=='upper'
                else r['exported_min_A']>-.01,'anomalous upper tail')
        require(r['minimum_A']>=-.001 and r['peak_A']<3. and r['clock_hits']==1 and
                r['periods']>30 and .63<r['first_A']<.84 and
                abs(r['first_A']-r['clock_max_A'])<1.e-9,'clock control')
        require((r['sliding_A']>.480)==(tag!='lower') and
                abs(r['sliding_spare_mA']-480+1000*r['sliding_A'])<1e-7 and
                r['first1_A']<=r['sliding_A']+1e-9 and r['charge_uC']>6.,'moving control')
        require((r['L1_hits']==1 if tag in ('nominal','refined','trap')else r['L1_hits']==0)
                and r['L1_ns']>1.8*r['first_ns'],'terminal control')


def equivalent(row,reference):
    return all(row[k]==v for k,v in reference.items() if k!='panel')


def route(rows,profiles):
    require(len(rows)==355,'coupled count')
    count=Counter(r['panel']for r in rows)
    require(count==Counter(route=264,isolated=1,**dict.fromkeys((
        'small','scalar','near','remote','cold_parts','high_loss','return','low_supply',
        'slow_phase','fast_phase'),9)),'panel counts')
    keyset=set()
    for r in rows:
        tag=r['source']
        key=tuple(r[k]for k in ('panel','source','width','MHz','phase','offset',
                                'step_ns','window_ns','factor'))
        require(key not in keyset,'duplicate exposure')
        keyset.add(key)
        if tag in profiles:
            a=profiles[tag]
            q=a['charge_uC']
            duration=a['stop_us']-a['clock_us']
        else:
            require(tag in ('held480','held600'),'unknown pressure control')
            q=100.005*(.48 if tag=='held480'else .60)
            duration=100.010
        require(abs(r['imposed_uC']-q*r['factor'])<1.e-7,'charge')
        span=r['exposure_us']-duration-r['window_ns']*.001
        require(-1.e-7<=span<=.002001*r['step_ns'] and 0<=r['peak_after_clock_us']<=r['exposure_us']+1.e-8,
                'aperture')
        require(0<=r['kcl_A']<1.e-8 and 0<=r['line_kcl_A']<1.e-8 and
                0<=r['debit_error_uC']<1.e-7 and abs(r['feed_uC']-r['load_uC']-r['stored_uC'])<1.e-7,
                'line balance')
        require(0<=r['first1_A']<=r['first10_A']<=r['peak128_A'] and r['raw128_A']<=r['peak128_A']
                and abs(930-1000*r['peak128_A']-r['r128_spare_mA'])<1.e-7
                and abs(1000*r['X_min_V']-4870-r['X_spare_mV'])<1.e-7
                and abs(1000*r['Y_min_V']-4700-r['Y_spare_mV'])<1.e-7,'nested extrema')
        require(r['steps']>1000 and r['oil_us']>12000 and r['before_A']<.93,'powered prelude')
        if tag in profiles:
            require(r['r128_spare_mA']>0 and r['X_spare_mV']>0 and r['Y_spare_mV']>0,
                    'coupled baselines')
        else:
            require((r['r128_spare_mA']<0)==(tag=='held600') and r['X_spare_mV']<0,
                    'sustained controls')
    require(sum(r['source']=='held480'for r in rows)==4 and
            sum(r['source']=='held600'for r in rows)==4,'sustained witnesses')
    base=[r for r in rows if r['panel']=='route' and r['factor']==1. and r['source']in profiles]
    for window in (0,10,25):
        group=[r for r in base if r['window_ns']==window and r['step_ns']==1.]
        require(len(group)==(24 if window==25 else 84),'phase set')
        for r in group:
            require((r['vin_min_V']<4.68)==(window<25)and
                    (r['vin_max_V']>5.10)==(window<25),'pin diagnostic')
    independent,=[r for r in rows if r['panel']=='isolated']
    require(sum(equivalent(r,independent)for r in base)==1,'batched fork parity')
    for tag in ('nominal','high'):
        for win in (0.,10.,25.):
            q=sorted((r for r in base if r['source']==tag and r['width']==80 and
                      r['window_ns']==win and r['offset']==r['phase']==0.),
                     key=lambda r:-r['step_ns'])
            require([r['step_ns']for r in q]==[1.,.5,.25,.125],'resolution controls')
            require(abs(q[0]['peak128_A']-q[-1]['peak128_A'])<.003 and
                    (q[-1]['vin_min_V']<0 if win==0 else q[-1]['vin_min_V']>4.5),
                    'edge sensitivity')


def waveform(rows,profiles,cases):
    groups={}
    for r in rows:
        groups.setdefault((r['source'],r['window_ns']),[]).append(r)
    require(set(groups)=={('nominal',0),('nominal',10),('nominal',25),('high',0),('high',25)},
            'wave groups')
    for (src,win),points in groups.items():
        require(1500<=len(points)<1520,'trace length')
        current=None
        one=0.
        for r in points:
            end,dt=r['end_us'],r['dt_us']
            begin=end-dt
            require(0<dt<=.001000001 and (begin<=0<end if current is None else abs(begin-current)<1.e-10),
                    'wave sequence')
            require(abs(r['sensor_A']-r['imposed_A']-.00016)<1.e-9 and
                    abs(r['branch_A']-r['sensor_A']-r['C1408_A']-r['C1402_A'])<1.e-9 and
                    .00035<r['guarded_A']-abs(r['shunt_A'])<.00045,'current partition')
            if begin<1.:one=max(one,r['guarded_A'])
            current=end
        require(1.5<=current<1.502,'trace aperture')
        row,=[q for q in cases if q['source']==src and q['panel']=='route' and q['width']==80 and
              q['phase']==0 and q['offset']==0 and q['step_ns']==1 and q['window_ns']==win and q['factor']==1]
        require(row['first1_A']==one and profiles[src]['clock_us']>0,'trace parity')


def validate(folder):
    source,cases,sub=[read(folder/name)for name in OUTPUTS]
    profiles={r['source']:r for r in source}
    source_rows(source)
    route(cases,profiles)
    waveform(sub,profiles,cases)
    mutations=((source,0,'clock_hits',0),(source,4,'exported_min_A',0),(source,4,'stop_us',580),
               (cases,0,'imposed_uC',0),(cases,0,'r128_spare_mA',0),(cases,0,'load_uC',0),
               (cases,0,'vin_min_V',5.),(cases,-1,'oil_us',1e6),(cases,0,'exposure_us',0.),
               (sub,0,'sensor_A',1.),(sub,1,'dt_us',0.),(sub,0,'guarded_A',0.))
    for group,index,k,bad in mutations:
        val=group[index][k]
        group[index][k]=bad
        try:
            if group is source:source_rows(group)
            elif group is cases:route(group,profiles)
            else:waveform(group,profiles,cases)
        except ValueError:pass
        else:raise ValueError('mutation not detected '+k)
        finally:group[index][k]=val
    print('Pulse HOLD:',len(source),'sources,',len(cases),'coupled,',len(sub),
          'substeps,',len(mutations),'rejected controls.')


def generate(folder):
    import simulate,traces
    profiles,cases=simulate.generate(folder)
    # The five traces use a second build with substep logging enabled.
    inputs,_=simulate.prepare(folder,('nominal','high'))
    repeats,sub=traces.sample(folder,inputs)
    require(all(sum(equivalent(c,r)for c in cases if c['panel']=='route')==1 for r in repeats),
            'instrumentation parity')
    for name,rows in zip(OUTPUTS,(profiles,cases,sub)):
        emit(folder/name,rows)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--deep',action='store_true',help='compile and replay into fresh scratch')
    args=parser.parse_args()
    check_pins()
    validate(HERE)
    if args.deep:
        os.environ['OPENBLAS_NUM_THREADS']=os.environ['OMP_NUM_THREADS']='1'
        with TemporaryDirectory()as tmp:
            scratch=Path(tmp)
            generate(scratch)
            for name in OUTPUTS:
                require((scratch/name).read_bytes()==(HERE/name).read_bytes(),name)
        check_pins()
        print('Independent pulse replay matched. HOLD.')
