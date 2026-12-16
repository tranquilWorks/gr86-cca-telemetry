import copy,datetime,sys,tempfile
from pathlib import Path
from inspect_run import *
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'procurement'))
import quote

def reject(call):
    try:call()
    except (ValueError,KeyError):return
    raise AssertionError('accepted bad input')
def artificial(mode):
    charge,off=(2,10) if mode=='first' else (300,1800)
    n=-charge*100
    yield dict(start_s=-charge-.01,end_s=-charge,vin_min_V=0,vin_max_V=.01,backup_min_V=0,backup_max_V=.01)
    while n<off*100:
        step=1 if mode=='first' or -100<=n<=100 or n==-charge*100 else min(100,(-100-n if n<-100 else off*100-n))
        power=3.3 if n<0 else 0
        volts=.01 if n==-charge*100 else 2.15
        yield dict(start_s=n/100,end_s=(n+step)/100,vin_min_V=power,vin_max_V=power,backup_min_V=volts,backup_max_V=volts+.01)
        n+=step
for mode in ('first','retained'):
    rows=list(artificial(mode))
    assert retention(rows,mode,.01)==2.14
    for change in [dict(backup_min_V=-.3),dict(backup_min_V=float('nan')),dict(vin_max_V=3.3),dict(end_s=0)]:
        fail=rows.copy()
        fail[-1]=dict(fail[-1],**change)
        reject(lambda:retention(fail,mode,.01))
    reject(lambda:retention(rows[1:],mode,.01))
    reject(lambda:retention(rows[:-1],mode,.01))
    rows[-1].update(backup_min_V=.088,backup_max_V=.09)
    if mode=='first':assert retention(rows,mode,.01)==.078
    else:reject(lambda:retention(rows,mode,.01))
print('PASS first crank characterized, 30-minute floor enforced, 13 rejected faults')
with tempfile.TemporaryDirectory() as d:
    assert inspect(Path(d))['status']=='BLOCKED'
    (Path(d)/'run.json').write_text('{"kind":"synthetic"}')
    reject(lambda:inspect(Path(d)))
m=dict(c206_case_upper_C=75,installed_error_psi=.4,installed_limit_psi=1,max_visible_gap_ms=50.008,manual_restarts=0,unmarked_reboots=0,loaded_j401=0,sd_during_bulk_ramp=0,
       reset_delay_min_ms=190,reset_delay_max_ms=395,c206_settle_ms=110.02,bulk_at_write_mA=3.75,
       bleed_upper_mA=3.3,leak_upper_mA=.15,charge_upper_mA=.2,branch_error_mA=.1,
       dwell_ms=20,time_uncertainty_ms=.01,sense_release_margin_mV=8,sense_run_margin_mV=13,
       sd_peak_mA=175,esp_ble_peak_mA=230,
       F1_combined_peak_A=1.62,display_recovery_s=3,can_s=1,oil_s=2,sd_s=2.03602,ble_s=4,cold_fix_s=50,hot_fix_s=4,can1_tx=0,can1_ack=0,can1_active_errors=0,
       steady_resets=0,crank_resets=1,hidden_loss=0,stale_healthy=0,junction_upper_C=119,oil_board_min_V=4.999,
       oil_board_max_V=5.001,remote_min_V=4.979,remote_max_V=4.981,harness_drop_mV=22,sensor_load_mA=74,
       combined_drain_upper_uA=75,rs485_min_guard_us=220,rs485_wire_Hz=20,visible_Hz=20,presentation_latency_ms=30.008,
       u121_total_peak_A=.92,main_fuse_A=.75,screen_peak_A=.90,u151_efficiency=.83,u1401_efficiency=.81,
       enclosure_ambient_C=59,thermal_resistance_C_per_W=43,usb_min_ohm=84,usb_max_ohm=98,ratio_error=.00038)
limits(m)
for key in m:reject(lambda:limits(dict(m,**{key:0 if key in ('combined_drain_upper_uA','presentation_latency_ms','display_recovery_s') else 99999})))
for key in ('logger_sha','display_sha'):assert key not in m
print('PASS empty and synthetic evidence blocked and all',len(m),'limit breaches rejected')
limits(dict(m,main_fuse_A=.71,screen_peak_A=.9,F1_combined_peak_A=1.61))
for change in [dict(c206_settle_ms=195,reset_delay_min_ms=300),dict(c206_settle_ms=180),dict(c206_settle_ms=179.99),
               dict(visible_Hz=30),dict(bulk_at_write_mA=3.44),dict(charge_upper_mA=.501)]:
    reject(lambda:limits(dict(m,**change)))
a=list(artificial('retained'))
i=next(i for i,r in enumerate(a) if r['start_s']==0)
for tick in (-.0000001,.0000001):
    reject(lambda:retention(a[:i]+[dict(a[i],start_s=tick)]+a[i+1:],'retained',.01))
reject(lambda:retention(a[:i]+a[i-1:],'retained',.01))
reject(lambda:retention(a[:i-100]+[dict(a[i-100],end_s=-.1)]+a[i-10:],'retained',.01))
cross=a[:i-100]+a[i-10:]
cross[-len(a[i-10:])-1]=dict(a[i-101],end_s=-1.1)
cross.insert(i-100,dict(a[i-100],start_s=-1.1,end_s=-.1))
reject(lambda:retention(cross,'retained',.01))
assert retention(a[:-1]+[dict(a[-1],backup_min_V=2.01)],'retained',.01)==2
reject(lambda:retention(a[:-1]+[dict(a[-1],backup_min_V=2.0099999)],'retained',.01))
print('PASS exact limits, 100 ns gaps, coarse crossing, retention boundary, design versus unit guard')
template=dict(calibration_sha256='',parent_run=None,parent_sha256=None,owner_refs='U401',cycle_ids=[],concurrent_load=False,serial='',board_sha=digest(root/'cad/GR86_Rev1.kicad_pcb'),lot='',run_id='',reviewer_id='',time_error_us=None,window_us=[None,None],
              channels=dict.fromkeys('power_peaks branch_currents loom display_wire presentation first retained reset_and_bulk'.split(),''),
              kind='physical',display_sku='28141',logger_board='B3-E9',backup_part='FMR0H104ZF',unit='',harness='',operator='',calibration_crc='',
              media='',environment='',decoder='',utc_date='',instrument_record='',uncertainty_V=None,
              logger_sha=digest(root/'checks/images/cca_telemetry.ino.bin'),display_sha=digest(root/'checks/images/dash.ino.bin'),
              measured_bounds=dict.fromkeys(m),artifacts={k:dict(file='',sha256='') for k in required})
template['artifacts']['record.csv']['file']='record.csv'
if '--template' in sys.argv:Path(__file__).with_name('run-template.json').write_text(json.dumps(template,indent=2)+'\n')
for n in (25,50):
    r=quote.requests(n)
    t=datetime.date(2026,12,14)
    reject(lambda:quote.audit(r,n,t))
    for a in r:
        a.update(issuer='SIM',quote_id='S',quote_date=t.isoformat(),valid_through=t.isoformat(),lifecycle='active',
                 allocated=a['required'],moq=1,loss=0,buy=a['required'],unit_usd='1',lead_days=14,approved_route='SIM')
    for change in [dict(mpn='wrong'),dict(allocated=0),dict(valid_through='2025-01-01'),dict(loss=1),dict(unit_usd='NaN')]:
        reject(lambda:quote.audit([dict(r[0],**change)]+r[1:],n,t))
    import io,contextlib
    with contextlib.redirect_stdout(io.StringIO()):assert quote.audit(r,n,t)==367*n+len(quote.services)
print('PASS synthetic 25 and 50 quote checks and 12 rejected incomplete or invalid returns')

for bad in [['U401'],['U152'],['C407','C407'],['C407','R122','R123']]:
    reject(lambda:quote.selection(bad))
reject(lambda:quote.audit(r,n,t,quote.selection(['R122'])))
print('PASS owner cap, restricted exceptions, duplicate and wrong quote rejected')

# Exercise the actual manifest path in scratch space. Never persist mock measurements.
with tempfile.TemporaryDirectory() as d:
    folder=Path(d)/'TEST'
    folder.mkdir()
    run=copy.deepcopy(template)
    for key,v in run.items():
        if v=='':run[key]='TEST'
    run.update(cycle_ids=['A','B'],concurrent_load=True,unit='02:00:00:00:00:09',calibration_crc='ABCDEF12',instrument_record='instruments',reviewer_id='independent',time_error_us=4,window_us=[0,60000000],
               channels={k:'test_'+k for k in template['channels']},utc_date='2026-01-01',uncertainty_V=.01,measured_bounds=m)
    readback='Device base MAC: '+run['unit']+'\nOil calibration device binding: matches\nRev1 oil model v5: ready=yes r0=0.1000000 r150=0.9000000 sensor_points=0 revision=6 crc=ABCDEF12\n'
    sim=json.loads((root/'station/simulated.json').read_text())
    readback+=sim['pre_cycle'].split('crc=00000006\n')[1]
    run['calibration_sha256']=hashlib.sha256(readback.encode()).hexdigest()
    for key,meta in run['artifacts'].items():
        path=folder/key
        if key in ('first','retained'):
            rows=list(artificial(key))
            if key=='first':rows[-1].update(backup_min_V=.088,backup_max_V=.09)
            with path.open('w',newline='') as f:
                w=csv.DictWriter(f,fieldnames=list(rows[0]))
                w.writeheader()
                w.writerows(rows)
        elif key=='record.csv':
            with Path(__file__).with_name('record.csv').open() as f:records=list(csv.DictReader(f))
            for r in records:
                r.update({k:run[k] for k in ('lot','unit','serial','run_id','operator','board_sha','logger_sha','display_sha','instrument_record','utc_date')})
                r.update(population(run),boot_before='A'*16,boot_after='B'*16)
                if r['test_id']=='A09':r['result']='PENDING'
                else:r.update(result='PASS',measured='test',uncertainty='test',scope='test',evidence='assembly')
                if r['test_id']=='I07':r.update(reviewer=run['reviewer_id'],sign_date=run['utc_date'],owner_minutes=10,rework_cause='none')
            def write_record(target,items):
                with target.open('w',newline='') as f:
                    writer=csv.DictWriter(f,list(items[0]))
                    writer.writeheader()
                    writer.writerows(items)
            write_record(path,records)
        elif key=='calibration_readback':path.write_bytes(readback.encode())
        elif key=='power_peaks':
            path.write_text('t_us,phase,load,media,rf_dBm,esp_mA,esp_u,sd_mA,sd_u,u121_mA,u121_u,c206_C,c206_u,tj_C,tj_u,bulk_upper_mA,v3_floor_V,v3_peak_V,v3_ripple_mV\n'+
                ''.join(f'{j*10000},{phase},CAN+BLE+SD+display,TEST,0,225,5,{170 if j else 0},5,910,10,73,2,116,3,{4 if j else 80},3.29,3.43,25\n' for j,phase in enumerate(
                ('boot','mount','write','sync','retry','reconnect','droop','steady'))))
        elif key=='reset_and_bulk':
            def trace(sd=840,wr=880,detect=100,bs=1045,bw=1085,lag=950):
                yield 't_us,cycle,sense,reset_n,worker,detect,sd,write,bleed_mA,leak_mA,residual_mA,error_mA,total_mA,kind,input_good,F1_lower_V,card_ready,recording_ready,D101_upper_V,U121_lower_V'
                for cycle,base,reset,start,end in [('A',0,190,sd,wr),('B',2000,395,bs,bw)]:
                    for i in range(-2,end+(lag if cycle=='B' else 950)+1):
                        levels=','.join(str(int(i>=x)) for x in (0,reset,reset+10,detect,start,end))
                        currents='3.3,.15,.2,.1,3.65' if i>=90 else '3.3,.15,10,.1,13.45'
                        kind='cold' if cycle=='A' else 'restored'
                        yield f'{(base+i)*1000},{cycle},{levels},{currents},{kind},{int(i>=-1)},{12 if i>=-1 else 0},{int(i>=start+21)},{int(i>=end+(lag if cycle=="B" else 950))},.70,{10 if i>=0 else 0}'
            path.write_text('\n'.join(trace())+'\n')
        elif key=='branch_currents':
            path.write_text('t_us,main_A,screen_A,main_error_A,screen_error_A\n0,.74,.86,.01,.01\n10,.71,.89,.01,.01\n')
        elif key=='pressure_plan':
            path.write_text(json.dumps(dict(serial=run['serial'],harness=run['harness'],approved_by=run['reviewer_id'],
                approved_on=run['utc_date'],limit_psi=1,bands=[2,2,2],calibration_sha256=run['calibration_sha256'],loads_mA=[15,73],temperatures_C=[0,60],pressures_psi=[0,150])))
        elif key=='loom':
            import itertools
            path.write_text('t_us,board_V,remote_V,supply_mV,return_mV,error_mV,load_mA,load_error_mA,board_sig_V,remote_sig_V,logger_ratio,reference_psi,reference_error_psi,temp_C,temp_error_C,step_id,calibration_sha256\n'+
                ''.join(f'{j*10},5,4.98,10,10,1,{load},1,{v},.1,{temp},.5,L{j//2%2}T{j//4}P{j%2},{run["calibration_sha256"]}\n' for j,(temp,load,v) in enumerate(
                itertools.product([0,60],[15,73],['.508,.498,.1016,0','4.492,4.482,.8984,150']))))
        elif key=='display_wire':
            def stimulus(i):return round((30+i%100/10)*6894.757)
            path.write_text('t_us,id,pressure_Pa,source_us\n'+''.join(f'{i*50000+10000},{i},{stimulus(i)},{i*50000}\n' for i in range(-1,1200)))
        elif key=='presentation':
            path.write_text('t_us,frame,id,glyph_psi\n'+''.join(f'{i*50000+30000+j*10000},{5*(i+1)+j},{i},{stimulus(i)/6894.757:.1f}\n'
                for i in range(-1,1200) for j in range(5)))
        elif key=='station':
            path.write_text(json.dumps(dict(version=3,pre_cycle=readback,fits=sim['fits'],bounds=sim['bounds'],readback_sha256=run['calibration_sha256'],open_before_enable=True,open_after_shutdown=True,mode='fixture',verdict='electrical sweep only',outputs_off=True,unit=run['unit'],crc=run['calibration_crc'],
                equipment=dict(profile=7,firmware_sha256=run['logger_sha']),power_trace='power_cycle',before_boot='A'*16,after_boot='B'*16)))
        else:path.write_text('synthetic test '+key)
        meta.update(file=key,sha256=digest(path))
    def review():
        (folder/'run.json').write_text(json.dumps(run))
        return inspect(folder)
    result=review()
    assert result['status']=='MANUAL REVIEW REQUIRED' and not result['automatic_release']
    assert result['results']['first_lower_V']==.078
    import subprocess
    def cli(accepted,why=''):
        (folder/'run.json').write_text(json.dumps(run))
        p=subprocess.run([sys.executable,str(Path(__file__).with_name('inspect_run.py')),str(folder)],capture_output=True,text=True)
        assert p.returncode==int(not accepted) and why in p.stdout,(p.stdout,p.stderr)
    cli(True,'MANUAL REVIEW REQUIRED')
    def bad_file(k,transform,why):
        path=folder/k
        raw=path.read_text()
        changed=transform(raw)
        assert raw!=changed
        path.write_text(changed)
        run['artifacts'][k]['sha256']=digest(path)
        cli(False,why)
        path.write_text(raw)
        run['artifacts'][k]['sha256']=digest(path)
    bad_file('reset_and_bulk',lambda _: '\n'.join(trace(bs=7045,bw=7085))+'\n','late recording')
    bad_file('reset_and_bulk',lambda _: '\n'.join(trace(lag=3914))+'\n','late recording')
    bad_file('reset_and_bulk',lambda _: '\n'.join(trace(lag=3913))+'\n','unreconciled sd_s')
    profile=(folder/'reset_and_bulk')
    before=profile.read_bytes()
    profile.write_text('\n'.join(trace(lag=3913))+'\n')
    run['artifacts']['reset_and_bulk']['sha256']=digest(profile)
    run['measured_bounds']['sd_s']=4.99902
    cli(True,'MANUAL REVIEW REQUIRED')
    profile.write_bytes(before)
    run['artifacts']['reset_and_bulk']['sha256']=digest(profile)
    run['measured_bounds']['sd_s']=2.03602
    bad_file('display_wire',lambda x:x.replace('2010000,40,'+str(stimulus(40))+',2000000','1999000,40,'+str(stimulus(40))+',1989000'),'sustained wire rate')
    bad_file('loom',lambda x:x.replace('L1T1P1','L0T0P0'),'duplicate')
    bad_file('loom',lambda x:x.replace(',73,1,4.492',',71.99,1,4.492'),'step outside')
    bad_file('pressure_plan',lambda x:x.replace('[15, 73]','[15, 17]'),'ambiguous steps')
    bad_file('calibration_readback',lambda x:x.replace('0.1000000','0.1100000'),'calibration digest')
    bad_file('reset_and_bulk',lambda x:x.replace('restored,1,12,0,0,.70,0','restored,1,12,0,0,1.15,0'),'unsupported cold path drop')
    for old,new,why in [('3.29,3.43','3.20,3.43','3V3 envelope'),('TEST,0,225','TEST,3,225','power profile'),('225,5','238,5','esp_ble_peak'),
                        ('910,10','925,10','u121_total_peak'),('116,3,4','116,3,6','write overlap')]:
        bad_file('power_peaks',lambda x:x.replace(old,new),why)
    # Even a self-consistently rehashed non-nominal configuration must fail.
    saved=copy.deepcopy(run)
    artifacts={k:(folder/k).read_bytes() for k in ('station','calibration_readback','pressure_plan','loom')}
    altered=readback.replace('0.1000000','0.1100000').replace('0.9000000','0.9100000')
    new_hash=hashlib.sha256(altered.encode()).hexdigest()
    for k,raw in artifacts.items():
        (folder/k).write_bytes(raw.replace(run['calibration_sha256'].encode(),new_hash.encode()).replace(
            b'0.1000000',b'0.1100000').replace(b'0.9000000',b'0.9100000'))
        run['artifacts'][k]['sha256']=digest(folder/k)
    run['calibration_sha256']=new_hash
    cli(False,'nominal calibration only')
    for k,raw in artifacts.items():(folder/k).write_bytes(raw)
    run=saved
    p=folder/'loom'
    raw=p.read_text()
    p.write_text(raw.replace(',73,1,4.492',',72.99,1,4.492'))
    run['artifacts']['loom']['sha256']=digest(p)
    cli(True,'MANUAL REVIEW REQUIRED')
    p.write_text(raw)
    run['artifacts']['loom']['sha256']=digest(p)
    print('PASS cold and restored startup including 7085 ms rejection, 21/19 wire rejection, power margins, nominal calibration and 72.99 mA measured step')
    for args,why in [((115,191),'early SD'),((200,230),'early SD'),((830,880),'early SD'),
                     ((840,859),'early first write'),((840,880,810),'early SD')]:
        bad_file('reset_and_bulk',lambda _: '\n'.join(trace(*args))+'\n',why)
    for k,old,new,why in [('loom',',5,4.98,',',5.10,4.75,','loom readings'),
                          ('branch_currents','.74,.86','.74,.89','combined_peak'),
                          ('presentation','80000,10,1,30.1','80000,10,1,30.0','camera'),
                          ('reset_and_bulk','200000,A,1,1,1,1,0,0,3.3,.15,.2,.1,3.65','200000,A,1,1,1,1,0,0,3.3,.15,8,.1,11.45','renewed charging'),
                          ('reset_and_bulk','160000,A,1,0,0,1,0','160000,A,1,0,0,1,1','early SD'),
                          ('reset_and_bulk','190000,A,1,1','190000,A,1,0','unreconciled reset'),
                          ('record.csv',',PASS,',',FAIL,','failed or incomplete'),
                          ('record.csv',',U401,366,',',C407 U401,365,','traveler identity'),
                          ('record.csv','A'*16,'C'*16,'traveler identity'),
                          ('station','B'*16,'A'*16,'retention')]:
        bad_file(k,lambda text:text.replace(old,new,1),why)
    bad_file('presentation',lambda text:'\n'.join([text.splitlines()[0]]+text.splitlines()[3:]),'pre-roll')
    bad_file('display_wire',lambda x:x.splitlines()[0]+'\n'+''.join(
        f'{i*50000+10000},{i},{275790+i%2},{i*50000}\n' for i in range(-1,1200)),'ambiguous rendered')
    bad_file('display_wire',lambda x:x.splitlines()[0]+'\n'+''.join(
        f'{i*50000+10000},{i},{stimulus(i)},{i//2*100000}\n' for i in range(-1,1200)),'source time')
    print('PASS reset edges, worker, detect, settling, write, pre-roll, duplicate source, same glyph, 1200 real changes in synthetic frames')
    bias=((.90*4.822+.030)/4.911-.9)*187.5
    assert -1.92<bias<-1.91
    bad_file('loom',lambda x:x.replace('5,4.98,10,10,1,73,1,4.492,4.482,.8984','4.911,4.822,59,30,1,73,1,4.3698,4.3398,.8898'),'unreconciled')
    # Keep drop, current and all electrical summaries consistent. Isolate the
    # installed pressure decision by changing only the reference measurement.
    bad_file('loom',lambda x:x.replace(',.8984,150,.1,60',',.8984,150,1.1,60'),'installed_error_psi')
    bad_file('pressure_plan',lambda x:x.replace('"limit_psi": 1','"limit_psi": 3'),'installed target')
    print('PASS installed vs board error, adverse harness example psi',bias)
    for k in ('lot','serial','owner_refs','run_id','parent_run'):
        before=run[k]
        run[k]='C407 U401' if k=='owner_refs' else run['run_id'] if k=='parent_run' else 'changed'
        reject(review)
        run[k]=before
    (folder/'record.csv').rename(folder/'saved')
    cli(False)
    (folder/'saved').rename(folder/'record.csv')
    # A prior failure can be superseded, never silently replaced.
    prior=folder.parent/'old'
    prior.mkdir()
    parent=copy.deepcopy(run)
    parent.update(run_id='old')
    write_record(prior/'record.csv',[dict(r,run_id='old',result='FAIL') for r in records])
    parent['artifacts']['record.csv']['sha256']=digest(prior/'record.csv')
    (prior/'run.json').write_text(json.dumps(parent))
    here=folder
    def bind(name,sha):
        run.update(parent_run=name,parent_sha256=sha)
        write_record(folder/'record.csv',[dict(r,parent_run=name or '',parent_sha256=sha or '') for r in records])
        run['artifacts']['record.csv']['sha256']=digest(folder/'record.csv')
    bind('old',digest(prior/'run.json'))
    station=json.loads((folder/'station').read_text())
    cli(True,'MANUAL REVIEW REQUIRED')
    traveler(here,run,station)
    # Populate a real retest draft through the operator CLI, including the split.
    child=folder.parent/'new'
    subprocess.run([sys.executable,str(Path(__file__).with_name('traveler.py')),str(child),
        '--start',run['lot'],run['serial'],'new','--retest-of','old','--owner','R122','U401'],
        check=True,capture_output=True)
    draft=json.loads((child/'draft.json').read_text())
    assert draft['parent_sha256']==run['parent_sha256'] and draft['owner_refs']=='R122 U401'
    with (child/'record.csv').open() as f:
        assert all(r['factory_qty']=='365' and 'PROHIBITED' in r['factory_power'] for r in csv.DictReader(f))
    for result in ('FAIL','BLOCKED'):
        tr=Path(__file__).with_name('traveler.py')
        key='early'+result
        failed=folder.parent/key
        def invoke(*args,ok=True):
            p=subprocess.run([sys.executable,str(tr),*args],capture_output=True,text=True)
            assert (p.returncode==0)==ok,p.stderr
        invoke(failed,'--start',run['lot'],run['serial'],key)
        with (failed/'record.csv').open() as f:early=list(csv.DictReader(f))
        early[2].update(result=result,measured='continuity open' if result=='FAIL' else '',scope='I03')
        write_record(failed/'record.csv',early)
        draft=json.loads((failed/'draft.json').read_text())
        draft.update(operator='test',instrument_record='instruments',utc_date=run['utc_date'])
        for k in ('instruments','assembly'):
            (failed/k).write_text('synthetic '+k)
            draft['artifacts'][k].update(file=k)
        (failed/'draft.json').write_text(json.dumps(draft))
        invoke(failed,'--partial',result,'I03',ok=False)
        invoke(failed,'--partial',result,'I03','--reason','continuity')
        invoke(failed,'--partial',result,'I03','--reason','overwrite',ok=False)
        first=inspect(failed)
        assert first['status']==result and 'I05' in first['unperformed'] and not first['automatic_release']
        invoke(folder.parent/(key+'2'),'--start',run['lot'],run['serial'],key+'2','--retest-of',key)
        bind(key,digest(failed/'run.json'))
        cli(True,'MANUAL REVIEW REQUIRED')
        (failed/'assembly').write_text('modified')
        cli(False,'partial evidence')
        reject(lambda:inspect(failed))
    print('PASS sealed I03 FAIL and BLOCKED, unperformed scope, immutable retests and evidence tamper detection')
    bind('old',digest(prior/'run.json'))
    (prior/'record.csv').write_text('altered')
    reject(lambda:traveler(here,run,station))
    bind('TEST','a'*64)
    cli(False,'retest cycle')
    bind(None,None)
    print('PASS pinned record, failed and missing rows, lot, serial, boot, split, retest, self-reference and altered parent')
    run['display_sku']='27848'
    reject(review)
    run['display_sku']='28141'
    run['backup_part']='RB1'
    reject(review)
    run['backup_part']=template['backup_part']
    (folder/'leakage').write_text('changed')
    reject(review)
print('PASS scratch manifest, no automatic approval, rejected wrong hardware and altered evidence')

leads=quote.read(quote.here/'leads.csv')
quote.verify_leads(leads)
for change in [dict(listing_manufacturer='Vishay'),dict(listing_mpn='TNPW0805200KBYEN'),
               dict(public_quantity='217'),dict(evidence_url='https://example.org/other')]:
    reject(lambda:quote.verify_leads([dict(a,**change) if a['ref']=='R513 R523' else a for a in leads]))
print('PASS TE identity, incorrect manufacturer, MPN, quantity and URL rejected')
